"""Health and status endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_db_session, require_api_auth
from app.api.schemas import HealthDetailsResponse, HealthResponse
from app.core.config import Settings
from app.execution.live_disabled import live_order_routing_enabled

router = APIRouter(prefix="/api/v1/health", tags=["health"])


@router.get("", response_model=HealthResponse)
def health_check() -> HealthResponse:
    return HealthResponse(
        status="ok",
        live_trading_enabled=live_order_routing_enabled(),
    )


@router.get(
    "/details",
    response_model=HealthDetailsResponse,
    dependencies=[Depends(require_api_auth)],
)
def health_details(
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> HealthDetailsResponse:
    session.execute(text("SELECT 1"))
    dialect = session.bind.dialect.name if session.bind is not None else "unknown"
    return HealthDetailsResponse(
        status="ok",
        live_trading_enabled=live_order_routing_enabled(),
        database_dialect=dialect,
        auth_configured=settings.is_auth_configured(),
        rate_limit_per_minute=settings.rate_limit_per_minute,
    )
