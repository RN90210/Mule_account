import torch
from graph.create_graph import create_graph
from model.train import train
from model.subgraph import extract_mule_subgraphs

FILE_PATH = "/Users/samarth/Desktop/AML/Mule_account/data/joined_data.csv"
SAMPLE_SIZE = None

# ── Load graph + maps ─────────────────────────────────────────────────────────
data, acc_map = create_graph(FILE_PATH, sample_size=SAMPLE_SIZE)

# Reverse maps: index → original ID
account_id_map = {i: v for v, i in acc_map.items()}

# bank and entity reverse maps — replicate the same ordering create_graph uses
import pandas as pd
df = pd.read_csv(FILE_PATH, nrows=SAMPLE_SIZE)

bank_nodes = pd.concat([df["From Bank"], df["To Bank"]]).unique()
bank_id_map = {i: v for i, v in enumerate(bank_nodes)}

entity_nodes = df["Entity ID"].unique()
entity_id_map = {i: v for i, v in enumerate(entity_nodes)}

del df  # free memory before training

# ── Train ─────────────────────────────────────────────────────────────────────
config = {
    'hidden_dim':  64,
    'num_layers':  2,
    'dropout':     0.3,
    'lr':          1e-3,
    'epochs':      30,
    'batch_size':  512,
}

model = train(data, config)

# ── Load best checkpoint ──────────────────────────────────────────────────────
model.load_state_dict(torch.load('best_mule_detector.pt', map_location='cpu'))

# ── Extract 2-hop subgraphs for flagged mule accounts ────────────────────────
extract_mule_subgraphs(
    model=model,
    data=data,
    account_id_map=account_id_map,
    bank_id_map=bank_id_map,
    entity_id_map=entity_id_map,
    threshold=0.4,
    top_k=200,
)