"""
Health Router for Inference Service
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import APIRouter, status
from pydantic import BaseModel

from app.config import settings


class HealthResponse(BaseModel):
    status: str
    service: str
    timestamp: str
    details: dict[str, Any] = {}


router = APIRouter()


@router.get("/health", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def health_check() -> HealthResponse:
    """Liveness probe for Kubernetes."""
    return HealthResponse(
        status="healthy",
        service=settings.SERVICE_NAME,
        timestamp=datetime.now(timezone.utc).isoformat(),
        details={"version": "0.1.0"},
    )


@router.get("/ready", response_model=HealthResponse, status_code=status.HTTP_200_OK)
async def readiness_check() -> HealthResponse:
    """
    Readiness probe with dependency verification.
    
    TODO: Add MLflow and PostgreSQL connectivity checks.
    """
    return HealthResponse(
        status="healthy",
        service=settings.SERVICE_NAME,
        timestamp=datetime.now(timezone.utc).isoformat(),
        details={
            "model_loaded": False,
            "postgres_connected": False,
        },
    )
