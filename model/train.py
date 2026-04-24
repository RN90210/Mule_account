import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.data import DataLoader as PyGDataLoader
from torch_geometric.data import HeteroData
from sklearn.metrics import classification_report, roc_auc_score
import numpy as np

from model.gnn import MuleDetector


# ── Focal Loss (handles extreme imbalance better than weighted BCE) ──────────
class FocalLoss(nn.Module):
    def __init__(self, gamma=2.0, pos_weight=None):
        super().__init__()
        self.gamma = gamma
        self.pos_weight = pos_weight  # tensor scalar

    def forward(self, logits, targets):
        bce = F.binary_cross_entropy_with_logits(
            logits, targets.float(),
            pos_weight=self.pos_weight,
            reduction='none'
        )
        pt = torch.exp(-bce)
        focal = ((1 - pt) ** self.gamma) * bce
        return focal.mean()


# ── Device selection (MPS → CPU fallback) ───────────────────────────────────
def get_device():
    if torch.backends.mps.is_available():
        return torch.device('mps')
    return torch.device('cpu')


# ── Build account-level labels from is_mule column ──────────────────────────
def build_account_labels(data: HeteroData, mule_mask: torch.Tensor) -> torch.Tensor:
    """
    mule_mask: bool tensor of shape [num_accounts], 
               True where account is_mule == 1
    Attach to data.account.y before calling train().
    """
    return mule_mask.long()


def train(data: HeteroData, config: dict):
    device = get_device()
    print(f"Training on: {device}")

    data = data.to(device)

    labels = data['account'].y
    n_pos = labels.sum().item()
    n_neg = (labels == 0).sum().item()
    pos_weight = torch.tensor([n_neg / max(n_pos, 1)], device=device)
    print(f"Class ratio  neg:pos = {n_neg}:{n_pos}  (~{int(n_neg/max(n_pos,1))}:1)")

    loader = [data]

    model = MuleDetector(
        metadata=data.metadata(),
        hidden_dim=config.get('hidden_dim', 64),
        num_layers=config.get('num_layers', 2),
        dropout=config.get('dropout', 0.3),
    ).to(device)

    optimizer = torch.optim.Adam(
        model.parameters(),
        lr=config.get('lr', 1e-3),
        weight_decay=1e-5
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode='max', patience=3, factor=0.5
    )
    criterion = FocalLoss(gamma=2.0, pos_weight=pos_weight)

    best_auc = 0.0
    for epoch in range(1, config.get('epochs', 30) + 1):
        model.train()
        total_loss = 0.0

        for batch in loader:
            optimizer.zero_grad()
            logits = model(batch.x_dict, batch.edge_index_dict)
            loss = criterion(logits, batch['account'].y.float())
            loss.backward()
            torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
            optimizer.step()
            total_loss += loss.item()

        avg_loss = total_loss / len(loader)
        print(f"Epoch {epoch:03d} | Loss {avg_loss:.4f}")

        if epoch % 5 == 0:
            auc, report = evaluate(model, data, device)
            scheduler.step(auc)
            print(f"Epoch {epoch:03d} | Loss {avg_loss:.4f} | AUC {auc:.4f}")
            print(report)
            if auc > best_auc:
                best_auc = auc
                torch.save(model.state_dict(), 'best_mule_detector.pt')
                print(f"  Saved best model (AUC={best_auc:.4f})")

    return model


# ── Full-graph evaluation (CPU for stability on MPS) ────────────────────────
@torch.no_grad()
def evaluate(model, data, device, threshold=0.5):
    model.eval()
    # Run inference on CPU to avoid MPS OOM on full graph
    cpu_data = data.to('cpu')
    cpu_model = model.to('cpu')

    logits = cpu_model(cpu_data.x_dict, cpu_data.edge_index_dict)
    probs = torch.sigmoid(logits).numpy()
    labels = cpu_data['account'].y.numpy()

    auc = roc_auc_score(labels, probs)
    preds = (probs >= threshold).astype(int)
    report = classification_report(labels, preds, target_names=['clean', 'mule'], digits=4)

    model.to(device)
    return auc, report