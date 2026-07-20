"""Compat route for budget/spend status endpoint."""

from fastapi import APIRouter

router = APIRouter(tags=["budget"])


@router.get("/api/budget/status")
async def budget_status():
    from ...legacy_app import get_budget_status as _handler
    return await _handler()
