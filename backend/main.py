"""
Mule Account Detection — FastAPI entry point.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from routers import ingest, metrics, subgraphs

app = FastAPI(
    title="Mule Account Detection API",
    description="API layer for the GNN-based mule account detection system.",
    version="1.0.0",
)

# ── CORS — allow the React dev server ─────────────────────────────────
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173", "http://localhost:5174", "http://127.0.0.1:5174"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────
app.include_router(ingest.router,     tags=["Ingest"])
app.include_router(metrics.router,    tags=["Metrics"])
app.include_router(subgraphs.router,  tags=["Subgraphs"])


@app.get("/", response_model=dict)
async def root():
    return {"message": "Mule Account Detection API is running.", "docs": "/docs"}
