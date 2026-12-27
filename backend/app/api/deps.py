"""Shared FastAPI dependencies (orchestrator factory and optional token auth)."""

from functools import lru_cache
from typing import Optional

from fastapi import Header, HTTPException, status

from app.config import get_settings
from app.orchestrator.workflow import OperationsWorkflowOrchestrator


@lru_cache
def get_orchestrator() -> OperationsWorkflowOrchestrator:
    return OperationsWorkflowOrchestrator(settings=get_settings())


def verify_operator_token(x_api_token: Optional[str] = Header(default=None)) -> None:
    """Enforce optional API_AUTH_TOKEN header on approval/mutation endpoints."""
    expected = get_settings().api_auth_token.strip()
    if expected and x_api_token != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-API-Token header for operator action.",
        )
