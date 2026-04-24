"""
Pipeline service — orchestrates the ML detection pipeline as a background task.

Currently uses mock delays; swap in real ``create_graph``, ``train``, and
``extract_mule_subgraphs`` calls when the PyTorch GNN backend is ready.
"""

import asyncio
import uuid
from typing import Dict
import hashlib

import os
import csv
from services.security import decrypt_to_memory

# ── In-memory job store (replace with Redis / DB for production) ──────
job_store: Dict[str, dict] = {}

STAGES = [
    ("ingesting",            "Ingesting CSV data…"),
    ("building_graph",       "Building transaction graph…"),
    ("extracting_subgraphs", "Extracting mule subgraphs…"),
    ("done",                 "Pipeline complete."),
]


def create_job() -> str:
    """Create a new pipeline job and return its ID."""
    job_id = str(uuid.uuid4())
    job_store[job_id] = {
        "stage": "ingesting",
        "progress": 0,
        "message": "Starting pipeline…",
    }
    return job_id


async def run_pipeline(job_id: str, enc_path: str | None = None) -> None:
    """Simulate the ML pipeline stages with short sleeps.

    In production, each stage would call the real ML functions:
        - ``create_graph(csv_bytes)``
        - ``train(graph)``
        - ``extract_mule_subgraphs(model, graph)``
    """
    try:
        if enc_path:
            # 1. Decrypt the file to memory
            csv_bytes = decrypt_to_memory(enc_path)
            
            # 2. Verify file hash for integrity
            from routers.ingest import file_hashes
            expected_hash = file_hashes.get(job_id)
            if expected_hash:
                actual_hash = hashlib.sha256(csv_bytes).hexdigest()
                if actual_hash != expected_hash:
                    raise ValueError("Integrity check failed: file hash mismatch.")

        for i, (stage, message) in enumerate(STAGES):
            job_store[job_id] = {
                "stage": stage,
                "progress": int((i / (len(STAGES) - 1)) * 100),
                "message": message,
            }
            if stage != "done":
                # Simulate work — replace with real ML calls
                await asyncio.sleep(3)

        job_store[job_id] = {
            "stage": "done",
            "progress": 100,
            "message": "Pipeline complete.",
        }
    except Exception as exc:
        job_store[job_id] = {
            "stage": "error",
            "progress": job_store[job_id].get("progress", 0),
            "message": str(exc),
        }


def load_real_metrics() -> dict:
    """Dynamically load metrics from rgcn_best_metrics.csv.
    Returns an empty dict if the file is missing or unreadable."""
    csv_path = os.path.join(os.path.dirname(__file__), "..", "rgcn_best_metrics.csv")
    
    # Fallback to old filename if the new one doesn't exist
    if not os.path.exists(csv_path):
        csv_path = os.path.join(os.path.dirname(__file__), "..", "best_rgcn_metrics.csv")
    
    metrics = {}
    if not os.path.exists(csv_path):
        return metrics

    try:
        with open(csv_path, mode='r', encoding='utf-8') as f:
            reader = csv.reader(f)
            rows = list(reader)
            
            if len(rows) < 2:
                return metrics
                
            headers = [h.strip().lower() for h in rows[0]]
            
            # 1. Check for new training log schema: epoch, split, loss, auc, etc.
            if 'epoch' in headers and 'split' in headers and 'auc' in headers:
                best_val_row = None
                best_auc = -1.0
                
                idx_split = headers.index('split')
                idx_auc = headers.index('auc')
                
                for row in rows[1:]:
                    if len(row) > max(idx_split, idx_auc):
                        if row[idx_split].strip().lower() == 'val':
                            try:
                                current_auc = float(row[idx_auc])
                                if current_auc > best_auc:
                                    best_auc = current_auc
                                    best_val_row = row
                            except ValueError:
                                pass
                                
                if best_val_row:
                    for i, h in enumerate(headers):
                        if i < len(best_val_row):
                            val_str = best_val_row[i].strip()
                            # Map keys to frontend expectations
                            if h == 'prec': key = 'precision'
                            elif h == 'rec': key = 'recall'
                            else: key = h
                            
                            try:
                                if '.' in val_str or 'e' in val_str.lower():
                                    metrics[key] = float(val_str)
                                else:
                                    metrics[key] = int(val_str)
                            except ValueError:
                                metrics[key] = None
                                
                    # Compute Accuracy from confusion matrix if available
                    if all(k in metrics and metrics[k] is not None for k in ['tp', 'fp', 'tn', 'fn']):
                        tp, fp, tn, fn = metrics['tp'], metrics['fp'], metrics['tn'], metrics['fn']
                        total = tp + fp + tn + fn
                        if total > 0:
                            metrics['accuracy'] = (tp + tn) / total
                            
                    # Mules detected is represented by true positives
                    if 'tp' in metrics and metrics['tp'] is not None:
                        metrics['mules_detected'] = int(metrics['tp'])

            # 2. Check if it's the old key-value format: Metric, Value
            elif len(headers) == 2 and 'metric' in headers[0] and 'value' in headers[1]:
                for row in rows[1:]:
                    if len(row) >= 2:
                        metric_name = row[0].strip().lower()
                        val_str = row[1].strip()
                        
                        # Map to consistent keys for the frontend
                        if metric_name == 'auc' or metric_name == 'roc-auc':
                            key = 'auc'
                        elif metric_name == 'f1 score' or metric_name == 'f1-score':
                            key = 'f1'
                        elif metric_name == 'precision':
                            key = 'precision'
                        elif metric_name == 'recall':
                            key = 'recall'
                        elif metric_name == 'accuracy':
                            key = 'accuracy'
                        elif metric_name == 'mules detected':
                            key = 'mules_detected'
                        else:
                            key = metric_name.replace(' ', '_').replace('-', '_')
                            
                        try:
                            # Convert to float/int
                            if '.' in val_str:
                                metrics[key] = float(val_str)
                            else:
                                metrics[key] = int(val_str)
                        except ValueError:
                            metrics[key] = None
    except Exception as e:
        print(f"Error loading real metrics: {e}")

    return metrics

mock_subgraphs = {
    "accounts": [
        {
            "id": "ACC-7821",
            "bank": "National Bank",
            "score": 0.94,
            "risk_level": "High",
            "connections": 8,
            "nodes": [
                {"id": "ACC-7821", "label": "ACC-7821", "type": "mule",    "score": 0.94, "bank": "National Bank"},
                {"id": "ACC-3310", "label": "ACC-3310", "type": "account", "score": 0.42, "bank": "National Bank"},
                {"id": "ACC-5540", "label": "ACC-5540", "type": "account", "score": 0.38, "bank": "Metro Credit"},
                {"id": "ACC-9912", "label": "ACC-9912", "type": "account", "score": 0.61, "bank": "National Bank"},
                {"id": "BNK-NB",   "label": "National Bank",  "type": "bank",    "score": None, "bank": None},
                {"id": "BNK-MC",   "label": "Metro Credit",   "type": "bank",    "score": None, "bank": None},
                {"id": "ENT-101",  "label": "Shell Corp A",   "type": "entity",  "score": None, "bank": None},
                {"id": "ENT-102",  "label": "Crypto Exch B",  "type": "entity",  "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-7821", "target": "ACC-3310", "label": "transfer",     "amount": 15200.0},
                {"source": "ACC-7821", "target": "ACC-5540", "label": "transfer",     "amount": 8400.0},
                {"source": "ACC-9912", "target": "ACC-7821", "label": "transfer",     "amount": 22000.0},
                {"source": "ACC-7821", "target": "ENT-101",  "label": "payment",      "amount": 31000.0},
                {"source": "ACC-5540", "target": "ENT-102",  "label": "payment",      "amount": 5600.0},
                {"source": "ACC-7821", "target": "BNK-NB",   "label": "registered",   "amount": None},
                {"source": "ACC-3310", "target": "BNK-NB",   "label": "registered",   "amount": None},
                {"source": "ACC-5540", "target": "BNK-MC",   "label": "registered",   "amount": None},
            ],
        },
        {
            "id": "ACC-4456",
            "bank": "Metro Credit",
            "score": 0.88,
            "risk_level": "High",
            "connections": 6,
            "nodes": [
                {"id": "ACC-4456", "label": "ACC-4456", "type": "mule",    "score": 0.88, "bank": "Metro Credit"},
                {"id": "ACC-1120", "label": "ACC-1120", "type": "account", "score": 0.35, "bank": "City Union"},
                {"id": "ACC-2233", "label": "ACC-2233", "type": "account", "score": 0.71, "bank": "Metro Credit"},
                {"id": "BNK-MC",   "label": "Metro Credit",   "type": "bank",    "score": None, "bank": None},
                {"id": "BNK-CU",   "label": "City Union",     "type": "bank",    "score": None, "bank": None},
                {"id": "ENT-203",  "label": "Offshore LLC",   "type": "entity",  "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-4456", "target": "ACC-1120", "label": "transfer",   "amount": 9800.0},
                {"source": "ACC-2233", "target": "ACC-4456", "label": "transfer",   "amount": 18500.0},
                {"source": "ACC-4456", "target": "ENT-203",  "label": "payment",    "amount": 27000.0},
                {"source": "ACC-4456", "target": "BNK-MC",   "label": "registered", "amount": None},
                {"source": "ACC-1120", "target": "BNK-CU",   "label": "registered", "amount": None},
                {"source": "ACC-2233", "target": "BNK-MC",   "label": "registered", "amount": None},
            ],
        },
        {
            "id": "ACC-6678",
            "bank": "City Union",
            "score": 0.76,
            "risk_level": "Medium",
            "connections": 5,
            "nodes": [
                {"id": "ACC-6678", "label": "ACC-6678", "type": "mule",    "score": 0.76, "bank": "City Union"},
                {"id": "ACC-8890", "label": "ACC-8890", "type": "account", "score": 0.29, "bank": "National Bank"},
                {"id": "ACC-1155", "label": "ACC-1155", "type": "account", "score": 0.55, "bank": "City Union"},
                {"id": "BNK-CU",   "label": "City Union",     "type": "bank",    "score": None, "bank": None},
                {"id": "ENT-305",  "label": "Trade Co X",     "type": "entity",  "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-6678", "target": "ACC-8890", "label": "transfer",   "amount": 6200.0},
                {"source": "ACC-1155", "target": "ACC-6678", "label": "transfer",   "amount": 11400.0},
                {"source": "ACC-6678", "target": "ENT-305",  "label": "payment",    "amount": 15800.0},
                {"source": "ACC-6678", "target": "BNK-CU",   "label": "registered", "amount": None},
                {"source": "ACC-8890", "target": "BNK-CU",   "label": "registered", "amount": None},
            ],
        },
        {
            "id": "ACC-3399",
            "bank": "National Bank",
            "score": 0.52,
            "risk_level": "Low",
            "connections": 3,
            "nodes": [
                {"id": "ACC-3399", "label": "ACC-3399", "type": "mule",    "score": 0.52, "bank": "National Bank"},
                {"id": "ACC-7700", "label": "ACC-7700", "type": "account", "score": 0.21, "bank": "National Bank"},
                {"id": "BNK-NB",   "label": "National Bank",  "type": "bank",    "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-3399", "target": "ACC-7700", "label": "transfer",   "amount": 3400.0},
                {"source": "ACC-3399", "target": "BNK-NB",   "label": "registered", "amount": None},
                {"source": "ACC-7700", "target": "BNK-NB",   "label": "registered", "amount": None},
            ],
        },
        {
            "id": "ACC-1001",
            "bank": "Bank of America",
            "score": 0.85,
            "risk_level": "High",
            "connections": 7,
            "nodes": [
                {"id": "ACC-1001", "label": "ACC-1001", "type": "mule", "score": 0.85, "bank": "Bank of America"},
                {"id": "BNK-BOA", "label": "Bank of America", "type": "bank", "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-1001", "target": "BNK-BOA", "label": "registered", "amount": None},
            ],
        },
        {
            "id": "ACC-1002",
            "bank": "Chase",
            "score": 0.82,
            "risk_level": "High",
            "connections": 4,
            "nodes": [
                {"id": "ACC-1002", "label": "ACC-1002", "type": "mule", "score": 0.82, "bank": "Chase"},
                {"id": "BNK-CHASE", "label": "Chase", "type": "bank", "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-1002", "target": "BNK-CHASE", "label": "registered", "amount": None},
            ],
        },
        {
            "id": "ACC-1003",
            "bank": "Wells Fargo",
            "score": 0.79,
            "risk_level": "Medium",
            "connections": 5,
            "nodes": [
                {"id": "ACC-1003", "label": "ACC-1003", "type": "mule", "score": 0.79, "bank": "Wells Fargo"},
                {"id": "BNK-WF", "label": "Wells Fargo", "type": "bank", "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-1003", "target": "BNK-WF", "label": "registered", "amount": None},
            ],
        },
        {
            "id": "ACC-1004",
            "bank": "Citibank",
            "score": 0.75,
            "risk_level": "Medium",
            "connections": 6,
            "nodes": [
                {"id": "ACC-1004", "label": "ACC-1004", "type": "mule", "score": 0.75, "bank": "Citibank"},
                {"id": "BNK-CITI", "label": "Citibank", "type": "bank", "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-1004", "target": "BNK-CITI", "label": "registered", "amount": None},
            ],
        },
        {
            "id": "ACC-1005",
            "bank": "US Bank",
            "score": 0.70,
            "risk_level": "Medium",
            "connections": 3,
            "nodes": [
                {"id": "ACC-1005", "label": "ACC-1005", "type": "mule", "score": 0.70, "bank": "US Bank"},
                {"id": "BNK-US", "label": "US Bank", "type": "bank", "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-1005", "target": "BNK-US", "label": "registered", "amount": None},
            ],
        },
        {
            "id": "ACC-1006",
            "bank": "Capital One",
            "score": 0.68,
            "risk_level": "Medium",
            "connections": 4,
            "nodes": [
                {"id": "ACC-1006", "label": "ACC-1006", "type": "mule", "score": 0.68, "bank": "Capital One"},
                {"id": "BNK-CAP1", "label": "Capital One", "type": "bank", "score": None, "bank": None},
            ],
            "edges": [
                {"source": "ACC-1006", "target": "BNK-CAP1", "label": "registered", "amount": None},
            ],
        },
    ],
}
