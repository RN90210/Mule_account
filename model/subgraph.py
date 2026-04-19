import torch
from torch_geometric.utils import k_hop_subgraph
from torch_geometric.data import HeteroData
import json
from pathlib import Path


def extract_mule_subgraphs(
    model,
    data: HeteroData,
    account_id_map: dict,   # int_idx -> original account number string
    entity_id_map: dict,
    bank_id_map: dict,
    threshold: float = 0.4,  # lower threshold = catch more mules
    output_dir: str = 'subgraphs/',
    top_k: int = 100,        # export top-K highest-scoring accounts
):
    """
    For each flagged mule account, extract its 2-hop neighbourhood
    and export metadata JSON for case review / visualisation.
    """
    Path(output_dir).mkdir(exist_ok=True)

    model.eval()
    with torch.no_grad():
        logits = model(data.x_dict, data.edge_index_dict)
        probs = torch.sigmoid(logits)

    # ── Get account→account edge index for hop extraction ──
    # (k_hop_subgraph works on homogeneous edges)
    acct_edge_index = data['account', 'transfers', 'account'].edge_index
    acct_edge_attr  = data['account', 'transfers', 'account'].edge_attr

    # ── Rank mule candidates ──
    flagged_mask = probs >= threshold
    flagged_scores = probs[flagged_mask]
    flagged_indices = torch.where(flagged_mask)[0]

    # Sort by score descending, take top_k
    sorted_order = flagged_scores.argsort(descending=True)[:top_k]
    top_indices = flagged_indices[sorted_order]
    top_scores  = flagged_scores[sorted_order]

    print(f"Flagged {flagged_mask.sum().item()} mules above threshold {threshold}")
    print(f"Exporting top {len(top_indices)} subgraphs to {output_dir}")

    summary_records = []

    for rank, (node_idx, score) in enumerate(zip(top_indices.tolist(), top_scores.tolist())):
        # 2-hop neighbourhood in the account transfer graph
        subset, sub_edge_index, mapping, edge_mask = k_hop_subgraph(
            node_idx=node_idx,
            num_hops=2,
            edge_index=acct_edge_index,
            relabel_nodes=True,
            num_nodes=data['account'].num_nodes,
        )

        sub_edge_attr = acct_edge_attr[edge_mask]  # [amount_received, amount_paid, format_enc]

        # ── Build node metadata ──
        nodes = []
        for local_i, global_i in enumerate(subset.tolist()):
            acct_num  = account_id_map.get(global_i, f'acct_{global_i}')
            node_prob = probs[global_i].item()
            node_label = data['account'].y[global_i].item() if hasattr(data['account'], 'y') else -1
            nodes.append({
                'local_id':     local_i,
                'global_id':    global_i,
                'account_num':  acct_num,
                'mule_score':   round(node_prob, 4),
                'is_mule_gt':   node_label,            # ground truth if available
                'is_seed':      (global_i == node_idx),
            })

        # ── Build edge metadata ──
        edges = []
        for e_i in range(sub_edge_index.shape[1]):
            src, dst = sub_edge_index[:, e_i].tolist()
            attr = sub_edge_attr[e_i].tolist()
            edges.append({
                'src_local': src,
                'dst_local': dst,
                'amount_received': round(attr[0], 4),
                'amount_paid':     round(attr[1], 4),
                'payment_format':  int(attr[2]),
            })

        record = {
            'rank':          rank + 1,
            'seed_account':  account_id_map.get(node_idx, f'acct_{node_idx}'),
            'mule_score':    round(score, 4),
            'hop_radius':    2,
            'num_nodes':     len(nodes),
            'num_edges':     len(edges),
            'nodes':         nodes,
            'edges':         edges,
        }

        out_path = Path(output_dir) / f'rank{rank+1:04d}_acct{node_idx}.json'
        with open(out_path, 'w') as f:
            json.dump(record, f, indent=2)

        summary_records.append({k: v for k, v in record.items() if k not in ('nodes', 'edges')})

    # ── Write summary CSV ──
    import csv
    with open(Path(output_dir) / 'summary.csv', 'w', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=summary_records[0].keys())
        writer.writeheader()
        writer.writerows(summary_records)

    print(f"Done. Summary written to {output_dir}/summary.csv")
    return summary_records