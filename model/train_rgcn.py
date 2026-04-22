"""
train_hgt.py
═══════════════════════════════════════════════════════════════════
Heterogeneous Graph Transformer (HGT) — Mule Account Detection

Graph schema (from graph.pt / create_graph.py v3):
    Node types : ['account', 'bank', 'entity']
    in_channels: {'account': 31, 'bank': 15, 'entity': 9}
    Edge types :
        ('account', 'to',           'account')   E=1,015,736  attr=6
        ('account', 'sends_to',     'bank')      E=  954,488  attr=5
        ('entity',  'owns',         'account')   E=  497,003  attr=4
        ('account', 'rev_to',       'account')   E=1,015,736  attr=6   ← ToUndirected
        ('bank',    'rev_sends_to', 'account')   E=  954,488  attr=5   ← ToUndirected
        ('account', 'rev_owns',     'entity')    E=  497,003  attr=4   ← ToUndirected
    Accounts   : 515,080   pos=3,376 (0.655%)   neg=511,704
    pos_weight : 151.6

Architecture:
    • Per-type Linear input projection  (raw_feat → hidden)
    • num_layers × HGTConv  (type-aware multi-head attention)
    • Residual + LayerNorm + Dropout between every layer
    • 2-layer MLP head on account embeddings → 1 logit

Training:
    • NeighborLoader mini-batching  (mandatory at 515k nodes)
    • Focal Loss  (alpha=0.25, gamma=2.0, pos_weight=151.6)
    • Mixed-precision AMP  (CUDA only)
    • AdamW + cosine-LR with linear warmup
    • Early stopping on val F1

USAGE:
    python train_hgt.py
    python train_hgt.py --hidden 256 --heads 4 --layers 3
    python train_hgt.py --batch-size 1024 --fan-out 10 --num-workers 8

OUTPUTS:
    hgt_best.pt       — best checkpoint  (reload via load_checkpoint())
    hgt_metrics.csv   — per-epoch train + val metrics
"""

import argparse
import csv
import math
import os
import time

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch.cuda.amp import GradScaler, autocast
from torch_geometric.loader import NeighborLoader
from torch_geometric.nn import HGTConv, Linear
from sklearn.metrics import (
    average_precision_score, confusion_matrix,
    f1_score, precision_score, recall_score, roc_auc_score,
)


# ════════════════════════════════════════════════════════════════
# GRAPH CONSTANTS  — kept in sync with create_graph.py v3 output
# ════════════════════════════════════════════════════════════════

# graph_meta.pt:  {'account': 31, 'bank': 15, 'entity': 9}
IN_CHANNELS = {"account": 31, "bank": 15, "entity": 9}


# ════════════════════════════════════════════════════════════════
# FOCAL LOSS
# ════════════════════════════════════════════════════════════════

class FocalLoss(nn.Module):
    """
    Binary Focal Loss on raw logits.
    FL(p_t) = -α_t · (1-p_t)^γ · BCE(logit, label)

    pos_weight mirrors BCEWithLogitsLoss to additionally upweight
    the rare positive class (pos_weight=151.6 from graph_weights.pt).
    """
    def __init__(self, alpha: float = 0.25, gamma: float = 2.0,
                 pos_weight: float = 151.6):
        super().__init__()
        self.alpha      = alpha
        self.gamma      = gamma
        self.pos_weight = pos_weight

    def forward(self, logits: torch.Tensor, targets: torch.Tensor) -> torch.Tensor:
        pw  = logits.new_tensor([self.pos_weight])
        bce = F.binary_cross_entropy_with_logits(
            logits, targets, pos_weight=pw, reduction="none"
        )
        with torch.no_grad():
            probs   = torch.sigmoid(logits)
            p_t     = torch.where(targets == 1, probs, 1.0 - probs)
            alpha_t = torch.where(targets == 1,
                                   torch.full_like(targets, self.alpha),
                                   torch.full_like(targets, 1.0 - self.alpha))
        return (alpha_t * (1.0 - p_t).pow(self.gamma) * bce).mean()


# ════════════════════════════════════════════════════════════════
# HGT MODEL
# ════════════════════════════════════════════════════════════════

class HGTModel(nn.Module):
    """
    Heterogeneous Graph Transformer encoder + MLP head.

    Inputs to forward():
        x_dict          {node_type: Tensor[N, F]}
        edge_index_dict {edge_type: Tensor[2, E]}
    Output:
        Tensor[N_account]  — raw logits, one per account node in batch
    """

    def __init__(
        self,
        metadata,           # data.metadata() → (node_types, edge_types)
        in_channels: dict,  # {node_type: raw_feat_dim}
        hidden:      int   = 128,
        num_heads:   int   = 4,
        num_layers:  int   = 2,
        dropout:     float = 0.3,
    ):
        super().__init__()
        node_types, _ = metadata
        self.num_layers = num_layers
        self.dropout    = dropout

        # ── input projections (one Linear per node type) ──────
        self.input_proj = nn.ModuleDict({
            nt: Linear(in_channels[nt], hidden)
            for nt in node_types
            if nt in in_channels
        })

        # ── HGTConv layers ────────────────────────────────────
        self.convs = nn.ModuleList([
            HGTConv(
                in_channels  = hidden,
                out_channels = hidden,
                metadata     = metadata,
                heads        = num_heads,
                group        = "sum",
            )
            for _ in range(num_layers)
        ])

        # ── per-type LayerNorm per layer ──────────────────────
        self.norms = nn.ModuleList([
            nn.ModuleDict({nt: nn.LayerNorm(hidden) for nt in node_types})
            for _ in range(num_layers)
        ])

        # ── MLP classification head (account nodes only) ──────
        self.head = nn.Sequential(
            nn.Linear(hidden, hidden // 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(hidden // 2, 1),
        )

        self._reset_parameters()

    # ── weight init ───────────────────────────────────────────
    def _reset_parameters(self):
        for m in self.modules():
            if isinstance(m, nn.Linear):
                nn.init.xavier_uniform_(m.weight)
                if m.bias is not None:
                    nn.init.zeros_(m.bias)

    # ── forward ───────────────────────────────────────────────
    def forward(self, x_dict: dict, edge_index_dict: dict) -> torch.Tensor:
        # 1. project inputs
        h: dict = {}
        for nt, proj in self.input_proj.items():
            if nt in x_dict and x_dict[nt] is not None:
                h[nt] = F.gelu(proj(x_dict[nt]))

        # 2. HGT message passing
        for i, conv in enumerate(self.convs):
            h_new = conv(h, edge_index_dict)
            h_out = {}
            for nt, feat in h_new.items():
                if feat is None:
                    continue
                # residual add if shapes match
                res = h.get(nt)
                out = feat + res if (res is not None and res.shape == feat.shape) else feat
                out = self.norms[i][nt](out)
                out = F.dropout(out, p=self.dropout, training=self.training)
                h_out[nt] = out
            h = h_out

        # 3. classify account nodes
        return self.head(h["account"]).squeeze(-1)   # [N_account_in_batch]


# ════════════════════════════════════════════════════════════════
# METRICS
# ════════════════════════════════════════════════════════════════

def compute_metrics(logits: torch.Tensor, labels: torch.Tensor,
                    threshold: float = 0.5) -> dict:
    probs  = torch.sigmoid(logits).float().cpu().numpy()
    y_true = labels.cpu().numpy()
    y_pred = (probs >= threshold).astype(int)

    # guard against single-class batches
    if len(set(y_true)) < 2:
        return dict(auc=0.5, ap=0.0, f1=0.0, prec=0.0, rec=0.0,
                    tp=0, fp=0, tn=int((y_true == 0).sum()), fn=0)

    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    return dict(
        auc  = float(roc_auc_score(y_true, probs)),
        ap   = float(average_precision_score(y_true, probs)),
        f1   = float(f1_score(y_true, y_pred,   zero_division=0)),
        prec = float(precision_score(y_true, y_pred, zero_division=0)),
        rec  = float(recall_score(y_true, y_pred,    zero_division=0)),
        tp=int(tp), fp=int(fp), tn=int(tn), fn=int(fn),
    )


# ════════════════════════════════════════════════════════════════
# ONE EPOCH
# ════════════════════════════════════════════════════════════════

def run_epoch(model, loader, criterion, optimizer, scaler, device, train: bool):
    model.train(train)
    total_loss             = 0.0
    all_logits, all_labels = [], []
    n_batches              = 0

    ctx = torch.enable_grad() if train else torch.no_grad()
    with ctx:
        for batch in loader:
            batch = batch.to(device, non_blocking=True)

            # pull x_dict and edge_index_dict from mini-batch
            x_dict = {
                nt: batch[nt].x
                for nt in batch.node_types
                if hasattr(batch[nt], "x") and batch[nt].x is not None
            }
            ei_dict = {
                et: batch[et].edge_index
                for et in batch.edge_types
                if hasattr(batch[et], "edge_index")
                   and batch[et].edge_index.numel() > 0
            }

            y    = batch["account"].y   # [N_acc_in_batch]
            mask = y >= 0               # -1 means unlabelled padding node
            if mask.sum() == 0:
                continue

            with autocast(enabled=(scaler is not None)):
                logits = model(x_dict, ei_dict)        # [N_acc_in_batch]
                loss   = criterion(logits[mask], y[mask].float())

            if train:
                optimizer.zero_grad(set_to_none=True)
                if scaler is not None:
                    scaler.scale(loss).backward()
                    scaler.unscale_(optimizer)
                    nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                    scaler.step(optimizer)
                    scaler.update()
                else:
                    loss.backward()
                    nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                    optimizer.step()

            total_loss += loss.item()
            all_logits.append(logits[mask].detach().float().cpu())
            all_labels.append(y[mask].detach().cpu())
            n_batches  += 1

    if n_batches == 0:
        return 0.0, {}

    return (
        total_loss / n_batches,
        compute_metrics(torch.cat(all_logits), torch.cat(all_labels)),
    )


# ════════════════════════════════════════════════════════════════
# CHECKPOINT HELPERS
# ════════════════════════════════════════════════════════════════

def save_checkpoint(path, model, epoch, val_m, args, metadata):
    torch.save({
        "epoch":      epoch,
        "state_dict": model.state_dict(),
        "val_f1":  val_m.get("f1",  0.0),
        "val_auc": val_m.get("auc", 0.0),
        "val_ap":  val_m.get("ap",  0.0),
        "val_rec": val_m.get("rec", 0.0),
        "val_tp":  val_m.get("tp",  0),
        "val_fn":  val_m.get("fn",  0),
        "config": dict(
            hidden     = args.hidden,
            num_heads  = args.heads,
            num_layers = args.layers,
            dropout    = args.dropout,
        ),
        "metadata":    metadata,
        "in_channels": IN_CHANNELS,
    }, path)


def load_checkpoint(path, device="cpu"):
    """
    Reconstruct HGTModel from a saved checkpoint.

    Returns:
        ckpt  : raw dict  (contains 'val_f1', 'config', etc.)
        model : HGTModel  (weights loaded, moved to device, eval mode)

    Example:
        ckpt, model = load_checkpoint("hgt_best.pt", device="cuda")
        model.eval()
    """
    ckpt  = torch.load(path, map_location=device, weights_only=False)
    cfg   = ckpt["config"]
    model = HGTModel(
        metadata    = ckpt["metadata"],
        in_channels = ckpt["in_channels"],
        hidden      = cfg["hidden"],
        num_heads   = cfg["num_heads"],
        num_layers  = cfg["num_layers"],
        dropout     = cfg["dropout"],
    )
    model.load_state_dict(ckpt["state_dict"])
    model.to(device).eval()
    return ckpt, model


# ════════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════════

def main(args):
    t0 = time.time()

    # ── device setup ──────────────────────────────────────────
    if torch.cuda.is_available():
        device = torch.device("cuda")
        torch.backends.cudnn.benchmark        = True   # auto-tune convs
        torch.backends.cuda.matmul.allow_tf32 = True   # Ampere speedup
        torch.backends.cudnn.allow_tf32        = True
    elif torch.backends.mps.is_available():
        device = torch.device("mps")
    else:
        device = torch.device("cpu")

    print("=" * 64)
    print("  HGT — MULE ACCOUNT DETECTION")
    print("=" * 64)
    print(f"  Device   : {device}")
    if device.type == "cuda":
        props = torch.cuda.get_device_properties(0)
        print(f"  GPU      : {props.name}")
        print(f"  VRAM     : {props.total_memory / 1e9:.1f} GB")

    # ── load artefacts ────────────────────────────────────────
    print(f"\n  Loading  : {args.graph}")
    data    = torch.load(args.graph,
                         map_location="cpu", weights_only=False)
    weights = torch.load(args.graph.replace(".pt", "_weights.pt"),
                         weights_only=False)
    try:
        meta = torch.load(args.graph.replace(".pt", "_meta.pt"),
                          weights_only=False)
    except FileNotFoundError:
        meta = IN_CHANNELS      # fallback to known values

    print(f"  Accounts : {data['account'].num_nodes:,}  "
          f"(pos={int(data['account'].y.eq(1).sum()):,})")
    print(f"  pos_wt   : {weights['pos_weight']:.1f}")
    print(f"  metadata : {data.node_types}  |  "
          f"{len(data.edge_types)} edge types")

    # ── neighbour loaders ─────────────────────────────────────
    # Sample args.fan_out neighbours per hop per edge type
    num_neighbors = {et: [args.fan_out] * args.layers
                     for et in data.edge_types}

    def make_loader(mask, bs, shuffle):
        return NeighborLoader(
            data,
            num_neighbors      = num_neighbors,
            batch_size         = bs,
            input_nodes        = ("account", mask),
            shuffle            = shuffle,
            num_workers        = args.num_workers,
            pin_memory         = (device.type == "cuda"),
            persistent_workers = (args.num_workers > 0),
        )

    train_loader = make_loader(data["account"].train_mask, args.batch_size,     True)
    val_loader   = make_loader(data["account"].val_mask,   args.batch_size * 2, False)
    test_loader  = make_loader(data["account"].test_mask,  args.batch_size * 2, False)

    print(f"\n  Train batches : {len(train_loader):,}")
    print(f"  Val   batches : {len(val_loader):,}")

    # ── build model ───────────────────────────────────────────
    model = HGTModel(
        metadata    = data.metadata(),
        in_channels = meta,
        hidden      = args.hidden,
        num_heads   = args.heads,
        num_layers  = args.layers,
        dropout     = args.dropout,
    ).to(device)

    n_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"\n  Params   : {n_params:,}")
    print(f"  Hidden   : {args.hidden}  Heads: {args.heads}  Layers: {args.layers}")
    print(f"  Dropout  : {args.dropout}  LR: {args.lr}  WD: {args.wd}")

    # ── loss ──────────────────────────────────────────────────
    criterion = FocalLoss(
        alpha      = weights.get("focal_alpha", 0.25),
        gamma      = weights.get("focal_gamma", 2.0),
        pos_weight = weights["pos_weight"],
    )

    # ── optimiser + cosine-with-warmup LR ─────────────────────
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=args.lr, weight_decay=args.wd
    )
    steps_per_epoch = len(train_loader)
    warmup_steps    = steps_per_epoch * args.warmup_epochs
    total_steps     = steps_per_epoch * args.epochs

    def _lr_lambda(step: int) -> float:
        if step < warmup_steps:
            return max(step, 1) / max(warmup_steps, 1)
        prog = (step - warmup_steps) / max(total_steps - warmup_steps, 1)
        return 0.5 * (1.0 + math.cos(math.pi * prog))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, _lr_lambda)
    scaler    = GradScaler() if device.type == "cuda" else None

    # ── CSV logger ────────────────────────────────────────────
    csv_path = args.out.replace(".pt", "_metrics.csv")
    csv_fh   = open(csv_path, "w", newline="")
    writer   = csv.writer(csv_fh)
    writer.writerow(["epoch", "split", "loss",
                     "auc", "ap", "f1", "prec", "rec",
                     "tp", "fp", "tn", "fn", "lr", "time_s"])

    # ── training loop ─────────────────────────────────────────
    best_val_f1 = -1.0
    patience_ct = 0
    global_step = 0

    hdr = (f"  {'Ep':>4}  {'TrLoss':>8}  {'TrF1':>6}  "
           f"{'VaLoss':>8}  {'VaAUC':>7}  {'VaAP':>7}  "
           f"{'VaF1':>6}  {'VaRec':>6}  {'LR':>9}")
    print(f"\n{'─'*64}\n{hdr}\n{'─'*64}")

    for epoch in range(1, args.epochs + 1):
        t_ep = time.time()

        tr_loss, tr_m = run_epoch(model, train_loader, criterion,
                                   optimizer, scaler, device, train=True)
        # advance scheduler once per batch
        for _ in range(steps_per_epoch):
            scheduler.step()
            global_step += 1

        va_loss, va_m = run_epoch(model, val_loader, criterion,
                                   None, None, device, train=False)
        ep_s   = time.time() - t_ep
        lr_now = optimizer.param_groups[0]["lr"]

        # log CSV
        for sp, ls, m in [("train", tr_loss, tr_m), ("val", va_loss, va_m)]:
            writer.writerow([
                epoch, sp, f"{ls:.5f}",
                f"{m.get('auc',0):.4f}", f"{m.get('ap',0):.4f}",
                f"{m.get('f1',0):.4f}",  f"{m.get('prec',0):.4f}",
                f"{m.get('rec',0):.4f}",
                m.get("tp",0), m.get("fp",0), m.get("tn",0), m.get("fn",0),
                f"{lr_now:.3e}", f"{ep_s:.0f}",
            ])
        csv_fh.flush()

        # console
        print(
            f"  {epoch:>4}  {tr_loss:>8.4f}  {tr_m.get('f1',0):>6.4f}  "
            f"{va_loss:>8.4f}  {va_m.get('auc',0):>7.4f}  "
            f"{va_m.get('ap',0):>7.4f}  {va_m.get('f1',0):>6.4f}  "
            f"{va_m.get('rec',0):>6.4f}  {lr_now:>9.3e}"
        )

        # checkpoint + early stop on val F1
        vf1 = va_m.get("f1", 0.0)
        if vf1 > best_val_f1:
            best_val_f1 = vf1
            patience_ct = 0
            save_checkpoint(args.out, model, epoch, va_m, args, data.metadata())
            print(
                f"         ↑ saved  "
                f"F1={vf1:.4f}  AUC={va_m.get('auc',0):.4f}  "
                f"AP={va_m.get('ap',0):.4f}  "
                f"Rec={va_m.get('rec',0):.4f}  "
                f"TP={va_m.get('tp',0)}  FN={va_m.get('fn',0)}"
            )
        else:
            patience_ct += 1
            if patience_ct >= args.patience:
                print(f"\n  ⏹  Early stop at epoch {epoch} "
                      f"(no val-F1 gain for {args.patience} epochs)")
                break

    csv_fh.close()

    # ── test evaluation ───────────────────────────────────────
    print(f"\n{'─'*64}")
    print("  Reloading best checkpoint for held-out test ...")
    _, model = load_checkpoint(args.out, device=device)

    te_loss, te_m = run_epoch(model, test_loader, criterion,
                               None, None, device, train=False)

    print(f"\n  ┌─ TEST RESULTS {'─'*47}")
    print(f"  │  Loss       : {te_loss:.5f}")
    print(f"  │  AUC-ROC    : {te_m.get('auc', 0):.4f}")
    print(f"  │  Avg Prec   : {te_m.get('ap',  0):.4f}")
    print(f"  │  F1         : {te_m.get('f1',  0):.4f}")
    print(f"  │  Precision  : {te_m.get('prec',0):.4f}")
    print(f"  │  Recall     : {te_m.get('rec', 0):.4f}")
    print(f"  │  TP={te_m.get('tp',0):>4}  FP={te_m.get('fp',0):>5}  "
          f"TN={te_m.get('tn',0):>6}  FN={te_m.get('fn',0):>3}")
    print(f"  └{'─'*61}")
    print(f"\n  Total time : {(time.time()-t0)/60:.1f} min")
    print(f"  Checkpoint : {args.out}")
    print(f"  Metrics    : {csv_path}")


# ════════════════════════════════════════════════════════════════
# CLI
# ════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    p = argparse.ArgumentParser(description="HGT — Mule Account Detection")

    # paths
    p.add_argument("--graph",  default="graph.pt",    help="graph.pt from create_graph.py")
    p.add_argument("--out",    default="hgt_best.pt", help="checkpoint save path")

    # architecture
    p.add_argument("--hidden",   type=int,   default=128,  help="hidden dim (divisible by --heads)")
    p.add_argument("--heads",    type=int,   default=4,    help="HGT attention heads")
    p.add_argument("--layers",   type=int,   default=2,    help="HGTConv layers (also controls hop depth)")
    p.add_argument("--dropout",  type=float, default=0.3,  help="dropout probability")

    # training
    p.add_argument("--epochs",        type=int,   default=60,   help="maximum training epochs")
    p.add_argument("--lr",            type=float, default=3e-4, help="peak AdamW learning rate")
    p.add_argument("--wd",            type=float, default=1e-4, help="AdamW weight decay")
    p.add_argument("--warmup-epochs", type=int,   default=3,    help="linear LR warmup duration")
    p.add_argument("--patience",      type=int,   default=10,   help="early-stop patience (val F1)")

    # data loading
    p.add_argument("--batch-size",  type=int, default=512, help="seed nodes per NeighborLoader batch")
    p.add_argument("--fan-out",     type=int, default=15,  help="neighbours sampled per hop per edge type")
    p.add_argument("--num-workers", type=int, default=4,   help="DataLoader worker processes")

    main(p.parse_args())