"""
Metrics router — return model evaluation results.
"""

from fastapi import APIRouter

from models.schemas import APIResponse
from services.pipeline import load_real_metrics

router = APIRouter()


@router.get("/metrics", response_model=APIResponse)
async def get_metrics():
    """Return the latest model evaluation metrics."""
    metrics = load_real_metrics()
    return APIResponse(success=True, data=metrics)
