"""Market-data ingestion, candle query, and scanner endpoints."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_app_settings, get_db_session, require_api_auth
from app.api.schemas import (
    CandleResponse,
    InstrumentResponse,
    InstrumentScanResponse,
    MarketScanRequest,
    SampleIngestResponse,
)
from app.core.config import Settings
from app.market_data.sample import load_sample_bars
from app.models.tables import Candle, Instrument
from app.services import ingest_bars, scan_instruments

router = APIRouter(
    prefix="/api/v1/market-data",
    tags=["market-data"],
    dependencies=[Depends(require_api_auth)],
)


@router.post("/ingest-sample", response_model=SampleIngestResponse)
def ingest_sample_data(
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> SampleIngestResponse:
    bars = load_sample_bars(settings.resolved_sample_csv())
    instrument, created = ingest_bars(session, bars)
    total = len(
        session.scalars(
            select(Candle.id).where(Candle.instrument_id == instrument.id)
        ).all()
    )
    return SampleIngestResponse(
        instrument=InstrumentResponse.model_validate(instrument),
        candles_ingested=len(created),
        total_candles=total,
    )


@router.get("/candles", response_model=list[CandleResponse])
def list_candles(
    instrument_id: str | None = Query(default=None),
    timeframe: str = Query(default="1d"),
    limit: int = Query(default=200, ge=1, le=2000),
    session: Session = Depends(get_db_session),
) -> list[CandleResponse]:
    stmt = (
        select(Candle)
        .where(Candle.timeframe == timeframe)
        .order_by(Candle.bar_time.asc())
        .limit(limit)
    )
    if instrument_id is not None:
        if session.get(Instrument, instrument_id) is None:
            raise LookupError(f"Instrument not found: {instrument_id}")
        stmt = stmt.where(Candle.instrument_id == instrument_id)
    rows = list(session.scalars(stmt).all())
    return [CandleResponse.model_validate(row) for row in rows]


@router.post("/scan", response_model=list[InstrumentScanResponse])
def scan_market_instruments(
    payload: MarketScanRequest | None = None,
    session: Session = Depends(get_db_session),
) -> list[InstrumentScanResponse]:
    req = payload or MarketScanRequest()
    items = scan_instruments(session, timeframe=req.timeframe)
    return [InstrumentScanResponse(**item.__dict__) for item in items]
