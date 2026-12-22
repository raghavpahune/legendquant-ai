"""Market-data ingestion, candle query, and scanner endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import (
    get_app_settings,
    get_db_session,
    get_provider_registry,
    get_session_factory,
    require_api_auth,
)
from app.api.schemas import (
    CandleResponse,
    HistoricalIngestRequest,
    HistoricalIngestResponse,
    IngestionLogResponse,
    InstrumentCoverageResponse,
    InstrumentMappingResponse,
    InstrumentResponse,
    InstrumentScanResponse,
    MarketScanRequest,
    ProviderCapabilityResponse,
    ProviderStatusResponse,
    SampleIngestResponse,
)
from app.core.config import Settings
from app.core.logging import redact_text
from app.market_data.calendar import normalize_exchange_symbol
from app.market_data.providers import HistoricalFetchRequest, ProviderRegistry
from app.market_data.quality import parse_timestamp
from app.market_data.sample import load_sample_bars
from app.models.tables import Candle, Instrument
from app.services import (
    get_data_coverage,
    ingest_bars,
    ingest_from_provider,
    list_ingestion_logs,
    resolve_adjusted_bars,
    scan_instruments,
    summarize_provider_logs,
)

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
    resolved: bool = Query(default=False),
    adjustment_mode: Literal["unadjusted", "split_bonus", "split_bonus_dividend"] = Query(
        default="unadjusted"
    ),
    session: Session = Depends(get_db_session),
) -> list[CandleResponse]:
    if resolved:
        if instrument_id is None:
            raise ValueError("instrument_id is required when resolved=true")
        inst = session.get(Instrument, instrument_id)
        if inst is None:
            raise LookupError(f"Instrument not found: {instrument_id}")
        _res, adj = resolve_adjusted_bars(
            session,
            instrument=inst,
            timeframe=timeframe,
            adjustment_mode=adjustment_mode,
        )
        bars_out = adj.adjusted_bars[:limit]
        return [
            CandleResponse(
                id=f"resolved:{inst.id}:{b.bar_time}",
                instrument_id=inst.id,
                timeframe=b.timeframe,
                bar_time=parse_timestamp(b.bar_time),
                open=b.open,
                high=b.high,
                low=b.low,
                close=b.close,
                volume=b.volume,
                source=b.source,
                quality_status=b.quality_status,
                is_adjusted=b.is_adjusted,
                adjustment_mode=b.adjustment_mode,
            )
            for b in bars_out
        ]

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


@router.get("/providers", response_model=list[ProviderStatusResponse])
def list_market_data_providers(
    registry: ProviderRegistry = Depends(get_provider_registry),
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> list[ProviderStatusResponse]:
    reports = registry.health_report()
    log_summaries = summarize_provider_logs(session)
    secrets = list(settings.sensitive_secrets())
    if settings.api_token:
        secrets.append(settings.api_token)
    results: list[ProviderStatusResponse] = []
    for item in reports:
        summary = log_summaries.get(item.provider)
        results.append(
            ProviderStatusResponse(
                provider=item.provider,
                configured=item.configured,
                healthy=item.healthy,
                status=item.status,
                latency_ms=item.latency_ms,
                message=redact_text(item.message, secrets),
                checked_at=item.checked_at,
                capabilities=ProviderCapabilityResponse(
                    name=item.capabilities.name,
                    display_name=item.capabilities.display_name,
                    exchanges=list(item.capabilities.exchanges),
                    supports_daily=item.capabilities.supports_daily,
                    supports_intraday=item.capabilities.supports_intraday,
                    supported_timeframes=list(item.capabilities.supported_timeframes),
                    supports_corporate_actions=item.capabilities.supports_corporate_actions,
                    pricing_summary=item.capabilities.pricing_summary,
                    rate_limit_summary=item.capabilities.rate_limit_summary,
                    historical_coverage_summary=item.capabilities.historical_coverage_summary,
                    requires_credentials=item.capabilities.requires_credentials,
                    license_notes=item.capabilities.license_notes,
                ),
                last_status=summary.last_status if summary else None,
                last_success_at=summary.last_success_at if summary else None,
                last_error_at=summary.last_error_at if summary else None,
                last_error_message=(
                    redact_text(summary.last_error_message, secrets)
                    if summary and summary.last_error_message
                    else None
                ),
                recent_success_count=summary.recent_success_count if summary else 0,
                recent_failure_count=summary.recent_failure_count if summary else 0,
            )
        )
    return results


@router.get("/coverage", response_model=list[InstrumentCoverageResponse])
def get_market_data_coverage(
    calendar_version_seq: int | None = Query(default=None, ge=1),
    session: Session = Depends(get_db_session),
) -> list[InstrumentCoverageResponse]:
    items = get_data_coverage(session, calendar_version_seq=calendar_version_seq)
    return [InstrumentCoverageResponse(**item.__dict__) for item in items]


@router.post("/ingest-historical", response_model=HistoricalIngestResponse)
def ingest_historical_market_data(
    payload: HistoricalIngestRequest,
    session: Session = Depends(get_db_session),
    session_factory: sessionmaker[Session] = Depends(get_session_factory),
    registry: ProviderRegistry = Depends(get_provider_registry),
) -> HistoricalIngestResponse:
    clean_sym, clean_exch = normalize_exchange_symbol(payload.symbol, payload.exchange)
    fetch_req = HistoricalFetchRequest(
        symbol=clean_sym,
        exchange=clean_exch,
        timeframe=payload.timeframe,
        start_date=payload.start_date,
        end_date=payload.end_date,
        provider_symbol=payload.provider_symbol,
        provider_token=payload.provider_token,
        csv_path=payload.csv_path,
        corporate_actions_path=payload.corporate_actions_path,
        isin=payload.isin,
        sector=payload.sector,
    )
    summary = ingest_from_provider(
        session,
        registry=registry,
        provider_name=payload.provider,
        request=fetch_req,
        allow_missing_sessions=payload.allow_missing_sessions,
        prevent_duplicate_range=payload.prevent_duplicate_range,
        log_session_factory=session_factory,
    )
    return HistoricalIngestResponse(
        provider=summary.provider,
        provenance=summary.provenance,
        status=summary.status,
        instrument=InstrumentResponse.model_validate(summary.instrument),
        mapping=(
            InstrumentMappingResponse.model_validate(summary.mapping)
            if summary.mapping is not None
            else None
        ),
        candles_fetched=summary.candles_fetched,
        candles_inserted=summary.candles_inserted,
        candles_skipped_duplicate=summary.candles_skipped_duplicate,
        total_candles=summary.total_candles,
        corporate_actions_inserted=summary.corporate_actions_inserted,
        missing_sessions=summary.missing_sessions,
        warnings=summary.warnings,
        log_id=summary.log_id,
    )


@router.get("/ingestion-logs", response_model=list[IngestionLogResponse])
def get_market_data_ingestion_logs(
    provider: str | None = Query(default=None),
    symbol: str | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    session: Session = Depends(get_db_session),
    settings: Settings = Depends(get_app_settings),
) -> list[IngestionLogResponse]:
    rows = list_ingestion_logs(session, provider=provider, symbol=symbol, limit=limit)
    secrets = list(settings.sensitive_secrets())
    if settings.api_token:
        secrets.append(settings.api_token)
    out: list[IngestionLogResponse] = []
    for row in rows:
        item = IngestionLogResponse.model_validate(row)
        item.error_message = redact_text(item.error_message, secrets)
        out.append(item)
    return out


@router.post("/scan", response_model=list[InstrumentScanResponse])
def scan_market_instruments(
    payload: MarketScanRequest | None = None,
    session: Session = Depends(get_db_session),
) -> list[InstrumentScanResponse]:
    req = payload or MarketScanRequest()
    items = scan_instruments(session, timeframe=req.timeframe)
    return [InstrumentScanResponse(**item.__dict__) for item in items]
