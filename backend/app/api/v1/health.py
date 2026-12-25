"""Health check: tells callers whether the API and its database are working."""

from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Response, status
from pydantic import BaseModel

from app.infrastructure.database import is_database_available

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["healthy", "unhealthy"]
    database: Literal["up", "down"]


@router.get(
    "/health",
    responses={status.HTTP_503_SERVICE_UNAVAILABLE: {"model": HealthResponse}},
)
def get_health(
    response: Response,
    database_available: Annotated[bool, Depends(is_database_available)],
) -> HealthResponse:
    if database_available:
        return HealthResponse(status="healthy", database="up")

    response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return HealthResponse(status="unhealthy", database="down")
