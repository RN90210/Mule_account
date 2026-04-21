"""
Feature Engineering for Mule Account Detection (GNN)
=====================================================
Computes node-level, edge-level, temporal, and graph structural features
from financial transaction data for use in a heterogeneous GNN (R-GCN / HGT / TGN).

Expected columns:
    Timestamp, From Bank, Account, To Bank, Account.1,
    Amount Received, Receiving Currency, Amount Paid, Payment Currency,
    Payment Format, Is Laundering, Bank Name, Bank ID,
    Account Number, Entity ID, Entity Name
"""

import pandas as pd
import numpy as np
from collections import defaultdict
import warnings
warnings.filterwarnings("ignore")

# ─────────────────────────────────────────────────────────────
# CONFIG
# ─────────────────────────────────────────────────────────────
CHUNK_SIZE      = 500_000
ODD_HOUR_START  = 0       # midnight
ODD_HOUR_END    = 6       # 6 AM  (inclusive start, exclusive end)
STRUCTURING_THR = 10_000  # common reporting threshold (USD equivalent)
STRUCTURING_PCT = 0.10    # "just below" window — flag if within 10% below threshold
BURST_WINDOW    = "1H"    # window for velocity / burst detection
SHORT_CYCLE_MAX = 4       # max cycle length to flag


# ─────────────────────────────────────────────────────────────
# STEP 1 — LOAD & PARSE
# ─────────────────────────────────────────────────────────────

def load_data(filepath: str, chunksize: int = CHUNK_SIZE) -> pd.DataFrame:
    """Load CSV in chunks and concatenate. Parses timestamps."""
    chunks = []
    for i, chunk in enumerate(pd.read_csv(filepath, chunksize=chunksize)):
        chunk["Timestamp"] = pd.to_datetime(chunk["Timestamp"])
        chunks.append(chunk)
        print(f"  Loaded chunk {i+1} — rows so far: {sum(len(c) for c in chunks):,}")
    df = pd.concat(chunks, ignore_index=True)
    print(f"\nTotal rows loaded: {len(df):,}")
    return df


# ─────────────────────────────────────────────────────────────
# STEP 2 — GRAPH TOPOLOGY FEATURES  (node-level)
# ─────────────────────────────────────────────────────────────

def compute_graph_topology(df: pd.DataFrame) -> pd.DataFrame:
    """
    For every account compute:
        - out_degree       : number of unique accounts this account sends to
        - in_degree        : number of unique accounts that send to this account
        - degree_ratio     : out / (in + 1e-6)  — near 1.0 = pass-through mule
        - out_degree_txns  : total outgoing transaction count
        - in_degree_txns   : total incoming transaction count
        - txn_ratio        : out_txns / (in_txns + 1e-6)
    """
    print("Computing graph topology features...")

    # unique neighbour counts
    out_neighbours = df.groupby("Account")["Account.1"].nunique().rename("out_degree")
    in_neighbours  = df.groupby("Account.1")["Account"].nunique().rename("in_degree")

    # raw transaction counts
    out_txns = df.groupby("Account")["Account.1"].count().rename("out_degree_txns")
    in_txns  = df.groupby("Account.1")["Account"].count().rename("in_degree_txns")

    topo = (
        pd.concat([out_neighbours, in_neighbours, out_txns, in_txns], axis=1)
          .fillna(0)
    )
    topo["degree_ratio"] = topo["out_degree"] / (topo["in_degree"] + 1e-6)
    topo["txn_ratio"]    = topo["out_degree_txns"] / (topo["in_degree_txns"] + 1e-6)

    print(f"  → topology features shape: {topo.shape}")
    return topo


# ─────────────────────────────────────────────────────────────
# STEP 3 — AMOUNT / FLOW FEATURES  (node-level)
# ─────────────────────────────────────────────────────────────

def compute_amount_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Per account:
        - total_received, total_paid
        - avg / std received & paid
        - amount_flow_ratio   : total_paid / (total_received + 1e-6)
          (near 1.0 → pass-through)
        - recv_std / paid_std  : low std = structured / uniform amounts
        - structuring_flag_count : txns with amount in (threshold*(1-pct), threshold)
        - currency_switch_count  : outgoing currency ≠ incoming currency
        - unique_recv_currencies, unique_pay_currencies
    """
    print("Computing amount / flow features...")

    # ── sent side (Account is sender) ──────────────────────────────────────
    sent = df.groupby("Account").agg(
        total_paid          = ("Amount Paid",    "sum"),
        avg_paid            = ("Amount Paid",    "mean"),
        std_paid            = ("Amount Paid",    "std"),
        unique_pay_curr     = ("Payment Currency","nunique"),
    ).fillna(0)

    # ── received side (Account.1 is receiver) ─────────────────────────────
    recv = df.groupby("Account.1").agg(
        total_received      = ("Amount Received","sum"),
        avg_received        = ("Amount Received","mean"),
        std_received        = ("Amount Received","std"),
        unique_recv_curr    = ("Receiving Currency","nunique"),
    ).fillna(0)

    amt = pd.concat([sent, recv], axis=1).fillna(0)
    amt["amount_flow_ratio"] = amt["total_paid"] / (amt["total_received"] + 1e-6)

    # ── structuring / smurfing detection ──────────────────────────────────
    lo = STRUCTURING_THR * (1 - STRUCTURING_PCT)
    hi = STRUCTURING_THR
    struct_sent = (
        df[df["Amount Paid"].between(lo, hi)]
          .groupby("Account")["Amount Paid"]
          .count()
          .rename("structuring_flag_count_sent")
    )
    struct_recv = (
        df[df["Amount Received"].between(lo, hi)]
          .groupby("Account.1")["Amount Received"]
          .count()
          .rename("structuring_flag_count_recv")
    )
    amt = amt.join(struct_sent, how="left").join(struct_recv, how="left").fillna(0)
    amt["structuring_score"] = amt["structuring_flag_count_sent"] + amt["structuring_flag_count_recv"]

    # ── currency switching ─────────────────────────────────────────────────
    # flag rows where payment currency ≠ receiving currency
    df["currency_switched"] = (df["Payment Currency"] != df["Receiving Currency"]).astype(int)
    cc_sent = df.groupby("Account")["currency_switched"].sum().rename("currency_switches_sent")
    cc_recv = df.groupby("Account.1")["currency_switched"].sum().rename("currency_switches_recv")
    amt = amt.join(cc_sent, how="left").join(cc_recv, how="left").fillna(0)
    amt["total_currency_switches"] = amt["currency_switches_sent"] + amt["currency_switches_recv"]

    print(f"  → amount features shape: {amt.shape}")
    return amt


# ─────────────────────────────────────────────────────────────
# STEP 4 — TEMPORAL FEATURES  (node-level)
# ─────────────────────────────────────────────────────────────

def compute_temporal_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Per account:
        - odd_hour_ratio_sent/recv  : fraction of txns in ODD_HOUR window
        - weekend_ratio_sent/recv   : fraction on Sat/Sun
        - account_age_days          : last_seen - first_seen
        - avg_forward_lag_seconds   : mean time between receiving and next send
          (proxy for how fast a mule re-routes funds)
        - burst_max                 : max txns in any BURST_WINDOW
        - burst_ratio               : burst_max / total_txns
    """
    print("Computing temporal features...")

    df = df.copy()
    df["hour"]       = df["Timestamp"].dt.hour
    df["is_odd"]     = df["hour"].between(ODD_HOUR_START, ODD_HOUR_END - 1).astype(int)
    df["is_weekend"] = df["Timestamp"].dt.dayofweek.isin([5, 6]).astype(int)

    # ── odd-hour & weekend ratios ──────────────────────────────────────────
    def ratio_agg(group_col, flag_col, rename):
        return (
            df.groupby(group_col)[flag_col]
              .agg(["sum", "count"])
              .assign(**{rename: lambda x: x["sum"] / (x["count"] + 1e-6)})
              [rename]
        )

    odd_sent  = ratio_agg("Account",   "is_odd",     "odd_hour_ratio_sent")
    odd_recv  = ratio_agg("Account.1", "is_odd",     "odd_hour_ratio_recv")
    wknd_sent = ratio_agg("Account",   "is_weekend", "weekend_ratio_sent")
    wknd_recv = ratio_agg("Account.1", "is_weekend", "weekend_ratio_recv")

    # ── account age ───────────────────────────────────────────────────────
    first_last = df.groupby("Account")["Timestamp"].agg(["min", "max"])
    first_last_recv = df.groupby("Account.1")["Timestamp"].agg(["min", "max"])

    age_days_sent = ((first_last["max"] - first_last["min"])
                     .dt.total_seconds() / 86400).rename("account_age_days_sent")
    age_days_recv = ((first_last_recv["max"] - first_last_recv["min"])
                     .dt.total_seconds() / 86400).rename("account_age_days_recv")

    # ── forward lag (receive → send) ──────────────────────────────────────
    # For each account, sort by timestamp and compute delta between
    # consecutive receive → send events
    df_sorted = df.sort_values("Timestamp")

    recv_times = (df_sorted.groupby("Account.1")["Timestamp"]
                            .apply(list)
                            .rename("recv_times"))
    send_times = (df_sorted.groupby("Account")["Timestamp"]
                            .apply(list)
                            .rename("send_times"))

    lag_df = pd.concat([recv_times, send_times], axis=1).dropna()

    def compute_avg_lag(row):
        recvs = sorted(row["recv_times"])
        sends = sorted(row["send_times"])
        lags = []
        si = 0
        for r in recvs:
            while si < len(sends) and sends[si] < r:
                si += 1
            if si < len(sends):
                lags.append((sends[si] - r).total_seconds())
        return np.mean(lags) if lags else np.nan

    avg_lag = lag_df.apply(compute_avg_lag, axis=1).rename("avg_forward_lag_seconds")

    # ── burst detection ───────────────────────────────────────────────────
    # max number of transactions by any account in a rolling BURST_WINDOW
    df_sent_ts = df.set_index("Timestamp").groupby("Account").resample(BURST_WINDOW)["Amount Paid"].count()
    burst_max  = df_sent_ts.groupby(level=0).max().rename("burst_max_txns")
    total_txns = df.groupby("Account")["Amount Paid"].count().rename("total_txns_sent")

    burst_ratio = (burst_max / (total_txns + 1e-6)).rename("burst_ratio")

    temp = pd.concat([
        odd_sent, odd_recv, wknd_sent, wknd_recv,
        age_days_sent, age_days_recv, avg_lag,
        burst_max, burst_ratio
    ], axis=1).fillna(0)

    print(f"  → temporal features shape: {temp.shape}")
    return temp


# ─────────────────────────────────────────────────────────────
# STEP 5 — CROSS-BANK & PAYMENT FORMAT FEATURES
# ─────────────────────────────────────────────────────────────

def compute_network_diversity_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Per account:
        - unique_banks_sent      : distinct destination banks
        - unique_banks_recv      : distinct source banks
        - total_unique_banks     : union of above
        - unique_formats_used    : distinct payment formats
        - top_format             : most used payment format (encoded)
        - bitcoin_usage_flag     : ever used Bitcoin
    """
    print("Computing network diversity features...")

    banks_sent  = df.groupby("Account")["To Bank"].nunique().rename("unique_banks_sent")
    banks_recv  = df.groupby("Account.1")["From Bank"].nunique().rename("unique_banks_recv")

    fmt_div     = df.groupby("Account")["Payment Format"].nunique().rename("unique_formats_used")
    btc_flag    = (
        df[df["Payment Format"] == "Bitcoin"]
          .groupby("Account")["Payment Format"]
          .count()
          .gt(0)
          .astype(int)
          .rename("bitcoin_usage_flag")
    )

    net = pd.concat([banks_sent, banks_recv, fmt_div, btc_flag], axis=1).fillna(0)
    net["total_unique_banks"] = net["unique_banks_sent"] + net["unique_banks_recv"]

    print(f"  → network diversity features shape: {net.shape}")
    return net


# ─────────────────────────────────────────────────────────────
# STEP 6 — ENTITY-LEVEL FEATURES
# ─────────────────────────────────────────────────────────────

def compute_entity_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Per account:
        - entity_type_encoded    : Sole Prop / Partnership / Corp / Country → int
        - entity_txn_count       : total txns for that entity
        - entity_avg_amount_paid : avg transaction size for entity
        - entity_type_risk       : mean Is_Laundering rate per entity type
          (computed from training data — acts as a prior)
    """
    print("Computing entity-level features...")

    def encode_entity(name: str) -> int:
        if pd.isna(name):
            return -1
        name = str(name).lower()
        if "sole proprietorship" in name: return 0
        if "partnership"         in name: return 1
        if "corporation"         in name: return 2
        if "country"             in name: return 3
        return 4  # other

    df = df.copy()
    df["entity_type_encoded"] = df["Entity Name"].apply(encode_entity)

    # per-account entity features  (account maps 1:1 with entity in this dataset)
    entity_feats = df.groupby("Account").agg(
        entity_type_encoded  = ("entity_type_encoded", "first"),
        entity_txn_count     = ("Amount Paid",         "count"),
        entity_avg_paid      = ("Amount Paid",         "mean"),
        entity_std_paid      = ("Amount Paid",         "std"),
    ).fillna(0)

    # entity-type risk prior  (mean laundering rate per entity type)
    type_risk = (
        df.groupby("entity_type_encoded")["Is Laundering"]
          .mean()
          .rename("entity_type_risk_prior")
    )
    entity_feats = entity_feats.join(
        type_risk.rename_axis("entity_type_encoded"),
        on="entity_type_encoded"
    )

    print(f"  → entity features shape: {entity_feats.shape}")
    return entity_feats


# ─────────────────────────────────────────────────────────────
# STEP 7 — EDGE-LEVEL FEATURES
# ─────────────────────────────────────────────────────────────

def compute_edge_features(df: pd.DataFrame) -> pd.DataFrame:
    """
    Per directed edge (Account → Account.1):
        - edge_weight          : total amount transferred on this edge
        - edge_txn_count       : number of transactions on this edge
        - edge_avg_amount      : mean per transaction
        - edge_recency_days    : days since last transaction on edge
        - edge_is_repeated     : 1 if txn_count > 1 (repeated pair)
        - edge_currency_switch : fraction of txns that switched currency
    """
    print("Computing edge-level features...")

    ref_time = df["Timestamp"].max()

    edges = df.groupby(["Account", "Account.1"]).agg(
        edge_weight         = ("Amount Paid",        "sum"),
        edge_txn_count      = ("Amount Paid",        "count"),
        edge_avg_amount     = ("Amount Paid",        "mean"),
        edge_last_timestamp = ("Timestamp",          "max"),
        edge_currency_switch_sum = ("currency_switched", "sum"),
    ).reset_index()

    edges["edge_recency_days"]    = (ref_time - edges["edge_last_timestamp"]).dt.total_seconds() / 86400
    edges["edge_is_repeated"]     = (edges["edge_txn_count"] > 1).astype(int)
    edges["edge_currency_switch"] = edges["edge_currency_switch_sum"] / (edges["edge_txn_count"] + 1e-6)

    edges = edges.drop(columns=["edge_last_timestamp", "edge_currency_switch_sum"])
    print(f"  → edge features shape: {edges.shape}")
    return edges


# ─────────────────────────────────────────────────────────────
# STEP 8 — CYCLE / STRUCTURAL FEATURES  (approximation)
# ─────────────────────────────────────────────────────────────

def compute_cycle_features(df: pd.DataFrame, max_len: int = SHORT_CYCLE_MAX) -> pd.DataFrame:
    """
    Approximate short-cycle participation without full graph traversal.

    Strategy: 
        - Build adjacency sets (out-neighbours)
        - For each account A, check if any of A's out-neighbours
          eventually reach back to A within `max_len` hops
        - Flag: cycle_participant_flag, min_cycle_length

    NOTE: For 5M+ rows this is sampled on high-degree nodes to keep runtime sane.
          Set SAMPLE_TOP_N to None to run on all nodes (slow).
    """
    print("Computing cycle / structural features (approximate)...")

    SAMPLE_TOP_N = 50_000   # only check top-N accounts by degree for cycles

    out_adj = defaultdict(set)
    for _, row in df[["Account", "Account.1"]].drop_duplicates().iterrows():
        out_adj[row["Account"]].add(row["Account.1"])

    all_accounts = set(df["Account"]).union(set(df["Account.1"]))

    # limit to top nodes by combined degree for tractability
    degrees = df.groupby("Account")["Account.1"].nunique()
    top_accounts = set(degrees.nlargest(SAMPLE_TOP_N).index) if SAMPLE_TOP_N else all_accounts

    cycle_flags  = {}
    cycle_minlen = {}

    def bfs_cycle(start, max_depth):
        """BFS from `start`; returns shortest path length back to start, or None."""
        visited = {start: 0}
        queue   = [(start, 0)]
        while queue:
            node, depth = queue.pop(0)
            if depth >= max_depth:
                continue
            for nb in out_adj.get(node, []):
                if nb == start and depth >= 1:
                    return depth + 1
                if nb not in visited:
                    visited[nb] = depth + 1
                    queue.append((nb, depth + 1))
        return None

    for acc in top_accounts:
        cl = bfs_cycle(acc, max_len)
        cycle_flags[acc]  = 1 if cl is not None else 0
        cycle_minlen[acc] = cl if cl is not None else 0

    cycle_df = pd.DataFrame({
        "cycle_participant_flag": cycle_flags,
        "cycle_min_length"      : cycle_minlen,
    })
    print(f"  → cycle features shape: {cycle_df.shape}")
    return cycle_df


# ─────────────────────────────────────────────────────────────
# STEP 9 — PAGERANK (lightweight, no external library needed)
# ─────────────────────────────────────────────────────────────

def compute_pagerank(df: pd.DataFrame, iters: int = 20, d: float = 0.85) -> pd.Series:
    """
    Power-iteration PageRank on the transaction graph.
    Weighted by total Amount Paid on each directed edge.
    """
    print("Computing PageRank...")

    edge_weights = (
        df.groupby(["Account", "Account.1"])["Amount Paid"]
          .sum()
          .reset_index()
          .rename(columns={"Account": "src", "Account.1": "dst", "Amount Paid": "w"})
    )

    nodes = pd.Index(
        pd.concat([edge_weights["src"], edge_weights["dst"]]).unique()
    )
    n = len(nodes)
    node_idx = {v: i for i, v in enumerate(nodes)}

    # out-weight sums for normalisation
    out_sum = edge_weights.groupby("src")["w"].sum().reindex(nodes).fillna(1e-9)

    pr = np.ones(n) / n

    for _ in range(iters):
        new_pr = np.ones(n) * (1 - d) / n
        for _, row in edge_weights.iterrows():
            s, t, w = node_idx[row["src"]], node_idx[row["dst"]], row["w"]
            new_pr[t] += d * pr[s] * (w / out_sum[row["src"]])
        pr = new_pr

    pr_series = pd.Series(pr, index=nodes, name="pagerank")
    print(f"  → PageRank computed for {n:,} nodes")
    return pr_series


# ─────────────────────────────────────────────────────────────
# STEP 10 — ASSEMBLE FINAL NODE FEATURE MATRIX
# ─────────────────────────────────────────────────────────────

def assemble_node_features(
    topo, amt, temp, net_div, entity, cycle, pagerank, df
) -> pd.DataFrame:
    """
    Join all node-level feature tables on account index.
    Also attach ground-truth label (Is Laundering) per account.
    An account is labelled 1 if ANY of its transactions is laundering.
    """
    print("\nAssembling final node feature matrix...")

    label = (
        df.groupby("Account")["Is Laundering"]
          .max()
          .rename("label")
    )

    node_feats = (
        topo
          .join(amt,        how="outer")
          .join(temp,       how="outer")
          .join(net_div,    how="outer")
          .join(entity,     how="outer")
          .join(cycle,      how="outer")
          .join(pagerank,   how="outer")
          .join(label,      how="left")
          .fillna(0)
    )

    print(f"Final node feature matrix: {node_feats.shape}")
    print(f"Columns: {list(node_feats.columns)}")
    print(f"\nLabel distribution:\n{node_feats['label'].value_counts()}")
    return node_feats


# ─────────────────────────────────────────────────────────────
# STEP 11 — NORMALISE & EXPORT
# ─────────────────────────────────────────────────────────────

def normalise_and_export(
    node_feats: pd.DataFrame,
    edge_feats: pd.DataFrame,
    out_node: str = "node_features.parquet",
    out_edge: str = "edge_features.parquet",
):
    """
    - Log-transforms skewed financial columns
    - Min-max normalises all feature columns
    - Exports node and edge feature tables to Parquet
    """
    print("\nNormalising and exporting...")

    SKIP_COLS = {"label", "entity_type_encoded",
                 "cycle_participant_flag", "bitcoin_usage_flag"}

    skewed_cols = [
        "total_paid", "total_received", "out_degree_txns", "in_degree_txns",
        "entity_txn_count", "burst_max_txns", "pagerank",
        "avg_forward_lag_seconds", "structuring_score",
    ]

    nf = node_feats.copy()
    for col in skewed_cols:
        if col in nf.columns:
            nf[col] = np.log1p(nf[col])

    feature_cols = [c for c in nf.columns if c not in SKIP_COLS]
    col_min = nf[feature_cols].min()
    col_max = nf[feature_cols].max()
    nf[feature_cols] = (nf[feature_cols] - col_min) / (col_max - col_min + 1e-9)

    nf.to_parquet(out_node)
    print(f"  → Node features saved: {out_node}  ({nf.shape})")

    # edge normalisation (amount columns only)
    ef = edge_feats.copy()
    for col in ["edge_weight", "edge_avg_amount", "edge_txn_count"]:
        if col in ef.columns:
            ef[col] = np.log1p(ef[col])
    ef.to_parquet(out_edge)
    print(f"  → Edge features saved: {out_edge}  ({ef.shape})")

    return nf, ef


# ─────────────────────────────────────────────────────────────
# MAIN PIPELINE
# ─────────────────────────────────────────────────────────────

def run_pipeline(filepath: str):
    print("=" * 60)
    print("MULE ACCOUNT DETECTION — FEATURE ENGINEERING PIPELINE")
    print("=" * 60)

    # 1. Load
    df = load_data(filepath)

    # Pre-compute currency_switched flag (used in multiple steps)
    df["currency_switched"] = (df["Payment Currency"] != df["Receiving Currency"]).astype(int)

    # 2. Node-level features
    topo    = compute_graph_topology(df)
    amt     = compute_amount_features(df)
    temp    = compute_temporal_features(df)
    net_div = compute_network_diversity_features(df)
    entity  = compute_entity_features(df)
    cycle   = compute_cycle_features(df)
    pr      = compute_pagerank(df)

    # 3. Edge-level features
    edge_feats = compute_edge_features(df)

    # 4. Assemble
    node_feats = assemble_node_features(
        topo, amt, temp, net_div, entity, cycle, pr, df
    )

    # 5. Normalise & save
    node_feats_norm, edge_feats_norm = normalise_and_export(node_feats, edge_feats)

    print("\n✅ Pipeline complete.")
    return node_feats_norm, edge_feats_norm, df


# ─────────────────────────────────────────────────────────────
# RUN
# ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import sys
    filepath = r'/Users/samarth/Desktop/AML/Mule_account/data/joined_data.csv'  # default path
    node_features, edge_features, raw_df = run_pipeline(filepath)