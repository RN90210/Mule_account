"""
Subgraphs router — return flagged mule accounts with 2-hop neighbourhood data.
"""

from fastapi import APIRouter, Query
from typing import Optional

from models.schemas import APIResponse
from services.pipeline import mock_subgraphs

router = APIRouter()


@router.get("/subgraphs", response_model=APIResponse)
async def get_subgraphs(account_id: Optional[str] = Query(None)):
    """Return subgraph data for flagged mule accounts.

    If *account_id* is provided, filter to that single account.
    """
    accounts = mock_subgraphs["accounts"]

    if account_id:
        accounts = [a for a in accounts if a["id"] == account_id]
        if not accounts:
            return APIResponse(
                success=False,
                error=f"Account {account_id} not found",
            )

    return APIResponse(success=True, data={"accounts": accounts})
