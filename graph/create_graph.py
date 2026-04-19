import pandas as pd
import torch
import numpy as np
from torch_geometric.data import HeteroData
from sklearn.preprocessing import LabelEncoder, StandardScaler

def create_graph(file_path, sample_size=None):
    # ---------------- LOAD ----------------
    df = pd.read_csv(file_path, nrows=sample_size)

    # ---------------- ENCODE CATEGORICAL ----------------
    currency_encoder = LabelEncoder()
    format_encoder = LabelEncoder()

    df["Payment Currency Enc"] = currency_encoder.fit_transform(df["Payment Currency"])
    df["Payment Format Enc"] = format_encoder.fit_transform(df["Payment Format"])

    # ---------------- NODE MAPPINGS ----------------
    account_nodes = pd.concat([df["Account"], df["Account.1"]]).unique()
    bank_nodes = pd.concat([df["From Bank"], df["To Bank"]]).unique()
    entity_nodes = df["Entity ID"].unique()

    acc_map = {v: i for i, v in enumerate(account_nodes)}
    bank_map = {v: i for i, v in enumerate(bank_nodes)}
    entity_map = {v: i for i, v in enumerate(entity_nodes)}

    # ---------------- BUILD HETERO GRAPH ----------------
    data = HeteroData()

    # -------- ACCOUNT NODE FEATURES --------
    acc_df = df.groupby("Account").agg({
        "Amount Paid": ["sum", "mean"],
        "Account.1": "count"
    })

    acc_df.columns = ["total_sent", "avg_sent", "num_tx"]

    recv_df = df.groupby("Account.1").agg({
        "Amount Received": ["sum", "mean"],
    }).copy()
    recv_df.columns = ["total_recv", "avg_recv"]
    recv_df.index.name = "Account"
    acc_df = acc_df.join(recv_df, how="left").fillna(0)

    acc_df = acc_df.reindex(account_nodes, fill_value=0)

    acc_values = StandardScaler().fit_transform(acc_df.values)
    data["account"].x = torch.from_numpy(acc_values).float()

    # -------- BANK NODE FEATURES --------
    bank_df = df.groupby("From Bank").agg({
        "Amount Paid": "sum"
    })

    bank_df.columns = ["total_volume"]
    bank_df = bank_df.reindex(bank_nodes, fill_value=0)

    bank_values = StandardScaler().fit_transform(bank_df.values)
    data["bank"].x = torch.from_numpy(bank_values).float()

    # -------- ENTITY NODE FEATURES --------
    entity_df = df.groupby("Entity ID").size().rename("count")
    entity_df = entity_df.reindex(entity_nodes, fill_value=0)

    entity_values = StandardScaler().fit_transform(entity_df.values.reshape(-1,1))
    data["entity"].x = torch.from_numpy(entity_values).float()

    # ---------------- EDGES ----------------

    # 🔵 TRANSACTION EDGES
    src = df["Account"].map(acc_map).values
    dst = df["Account.1"].map(acc_map).values

    edge_index = np.vstack((src, dst))
    data["account", "transfers", "account"].edge_index = torch.from_numpy(edge_index).long()

    edge_attr = df[["Amount Paid", "Payment Currency Enc", "Payment Format Enc"]].values
    data["account", "transfers", "account"].edge_attr = torch.from_numpy(edge_attr).float()

    # 🟢 ACCOUNT → BANK
    src = df["Account"].map(acc_map).values
    dst = df["From Bank"].map(bank_map).values

    edge_index = np.vstack((src, dst))
    data["account", "uses_bank", "bank"].edge_index = torch.from_numpy(edge_index).long()

    # 🟢 ACCOUNT → ENTITY
    src = df["Account"].map(acc_map).values
    dst = df["Entity ID"].map(entity_map).values

    edge_index = np.vstack((src, dst))
    data["account", "belongs_to", "entity"].edge_index = torch.from_numpy(edge_index).long()

    # ---------------- LABELS ----------------
    labels = np.zeros(len(account_nodes))

    laundering_src = df[df["Is Laundering"] == 1]["Account"].unique()
    laundering_dst = df[df["Is Laundering"] == 1]["Account.1"].unique()
    for acc in np.concatenate([laundering_src, laundering_dst]):
        if acc in acc_map:
            labels[acc_map[acc]] = 1

    data["account"].y = torch.from_numpy(labels).long()

    return data, acc_map


if __name__ == "__main__":
    graph, _ = create_graph("/Users/samarth/Desktop/AML/Mule_account/data/joined_data.csv")
    print(graph)