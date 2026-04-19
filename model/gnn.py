import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import SAGEConv, to_hetero


class MuleGNN(nn.Module):
    def __init__(self, hidden_dim=64, num_layers=2, dropout=0.3):
        super().__init__()
        self.convs = nn.ModuleList([
            SAGEConv((-1, -1), hidden_dim) for _ in range(num_layers)
        ])
        # nn.Dropout module instead of F.dropout — survives to_hetero tracing
        self.drop = nn.Dropout(p=dropout)

    def forward(self, x, edge_index):
        for i, conv in enumerate(self.convs):
            x = conv(x, edge_index)
            if i < len(self.convs) - 1:
                x = F.relu(x)
                x = self.drop(x)
        return x


class MuleDetector(nn.Module):
    def __init__(self, metadata, hidden_dim=64, num_layers=2, dropout=0.3):
        super().__init__()

        # Lazy linear — infers input dim automatically from actual feature shapes
        self.input_proj = nn.ModuleDict({
            'account': nn.LazyLinear(hidden_dim),
            'bank':    nn.LazyLinear(hidden_dim),
            'entity':  nn.LazyLinear(hidden_dim),
        })

        backbone = MuleGNN(hidden_dim, num_layers, dropout)
        self.gnn = to_hetero(backbone, metadata=metadata, aggr='mean')

        self.classifier = nn.Sequential(
            nn.Linear(hidden_dim, hidden_dim // 2),
            nn.ReLU(),
            nn.Dropout(dropout),
            nn.Linear(hidden_dim // 2, 1)
        )

    def forward(self, x_dict, edge_index_dict):
        h = {ntype: F.relu(self.input_proj[ntype](x))
             for ntype, x in x_dict.items()}
        h = self.gnn(h, edge_index_dict)
        return self.classifier(h['account']).squeeze(-1)