"""Signal listing and generation endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import SignalGenerateRequest, SignalResponse
from app.models.tables import Signal
from app.services import generate_signals_for_instrument
from app.strategies.framework import FundamentalSnapshot

router = APIRouter(
    prefix="/api/v1/signals",
    tags=["signals"],
    dependencies=[Depends(require_api_auth)],
)


@router.get("", response_model=list[SignalResponse])
def list_signals(
    instrument_id: str | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    session: Session = Depends(get_db_session),
) -> list[SignalResponse]:
    stmt = select(Signal).order_by(Signal.bar_time.desc()).limit(limit)
    if instrument_id is not None:
        stmt = stmt.where(Signal.instrument_id == instrument_id)
    rows = list(session.scalars(stmt).all())
    return [SignalResponse.model_validate(row) for row in rows]


@router.post("/generate", response_model=list[SignalResponse])
def generate_signals(
    payload: SignalGenerateRequest,
    session: Session = Depends(get_db_session),
) -> list[SignalResponse]:
    fund = (
        FundamentalSnapshot(**payload.fundamentals.model_dump())
        if payload.fundamentals is not None
        else None
    )
    rows = generate_signals_for_instrument(
        session,
        instrument_id=payload.instrument_id,
        strategy_code=payload.strategy_code,
        timeframe=payload.timeframe,
        benchmark_instrument_id=payload.benchmark_instrument_id,
        fundamentals=fund,
        require_relative_strength=payload.require_relative_strength,
        require_fundamental_data=payload.require_fundamental_data,
        require_market_direction=payload.require_market_direction,
        enable_vcp_filter=payload.enable_vcp_filter,
        enable_breakout_filter=payload.enable_breakout_filter,
    )
    return [SignalResponse.model_validate(row) for row in rows]
