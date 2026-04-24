from pydantic import BaseModel
from typing import Any, Optional


# ── Generic API response wrapper ──────────────────────────────────────
class APIResponse(BaseModel):
    success: bool
    data: Any = None
    error: Optional[str] = None


# ── Ingest ────────────────────────────────────────────────────────────
class IngestData(BaseModel):
    job_id: str
    status: str


# ── Pipeline Status ───────────────────────────────────────────────────
class StatusData(BaseModel):
    stage: str
    progress: int
    message: str


# ── Metrics ───────────────────────────────────────────────────────────
class MetricsData(BaseModel):
    auc: float
    f1: float
    precision: float
    recall: float
    mules_detected: int
    threshold: float
    roc_curve: Optional[dict] = None  # { fpr: [...], tpr: [...] }


# ── Subgraph ──────────────────────────────────────────────────────────
class GraphNode(BaseModel):
    id: str
    label: str
    type: str          # "mule" | "account" | "bank" | "entity"
    score: Optional[float] = None
    bank: Optional[str] = None


class GraphEdge(BaseModel):
    source: str
    target: str
    label: Optional[str] = None
    amount: Optional[float] = None


class SubgraphAccount(BaseModel):
    id: str
    bank: str
    score: float
    risk_level: str    # "High" | "Medium" | "Low"
    connections: int
    nodes: list[GraphNode]
    edges: list[GraphEdge]


class SubgraphsData(BaseModel):
    accounts: list[SubgraphAccount]
