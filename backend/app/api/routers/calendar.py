"""Read-only Exchange Calendar Registry API endpoints (no write/publish/activation routes)."""

from fastapi import APIRouter, Depends, Path, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db_session, require_api_auth
from app.api.schemas import (
    CalendarCoverageRecordResponse,
    CalendarExchangeCoverageSummaryResponse,
    CalendarSessionOverrideResponse,
    CalendarSessionWindowResponse,
    CalendarStatusResponse,
    CalendarVersionDetailResponse,
    CalendarVersionSummaryResponse,
)
from app.execution.live_disabled import live_order_routing_enabled
from app.market_data.calendar import (
    CANONICAL_MARKET_TIMEZONE,
    CalendarMode,
    CalendarSnapshot,
    CoverageStatus,
    RegistryNoActiveVersionError,
    SyntheticCalendarIsolationError,
    VersionedExchangeCalendar,
    normalize_exchange_code,
)
from app.services import (
    get_active_calendar_version,
    get_calendar_registry_state,
    get_calendar_version,
    list_calendar_versions,
    load_calendar_snapshot,
)

router = APIRouter(
    prefix="/api/v1/calendar",
    tags=["calendar"],
    dependencies=[Depends(require_api_auth)],
)


def _validate_real_exchange_param(exchange: str | None) -> str | None:
    if exchange is None:
        return None
    exch = normalize_exchange_code(exchange)
    if exch == "SAMPLE":
        raise SyntheticCalendarIsolationError(
            "Synthetic SAMPLE calendar is isolated from the real-exchange calendar registry.",
            exchange="SAMPLE",
            calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
        )
    return exch


def _build_exchange_summaries(
    snapshot: CalendarSnapshot,
    *,
    exchange_filter: str | None = None,
) -> list[CalendarExchangeCoverageSummaryResponse]:
    seq = snapshot.version.version_seq
    cal = VersionedExchangeCalendar(snapshots={seq: snapshot}, active_version_seq=seq)
    exchanges = (
        [exchange_filter]
        if exchange_filter is not None
        else sorted({"NSE", "BSE"} | set(snapshot.coverage_by_exchange.keys()))
    )
    out: list[CalendarExchangeCoverageSummaryResponse] = []
    for exch in exchanges:
        summary = cal.get_coverage_summary(exch)
        yearly = summary.yearly_coverage
        complete_years = [c.year for c in yearly if c.coverage_status == CoverageStatus.COMPLETE]
        partial_years = [c.year for c in yearly if c.coverage_status == CoverageStatus.PARTIAL]
        unverified_years = [
            c.year for c in yearly if c.coverage_status == CoverageStatus.UNVERIFIED
        ]
        if not yearly:
            overall_status = CoverageStatus.UNVERIFIED.value
        elif len(complete_years) == len(yearly):
            overall_status = CoverageStatus.COMPLETE.value
        elif len(unverified_years) == len(yearly):
            overall_status = CoverageStatus.UNVERIFIED.value
        else:
            overall_status = CoverageStatus.PARTIAL.value

        out.append(
            CalendarExchangeCoverageSummaryResponse(
                exchange=exch,
                overall_status=overall_status,
                max_verified_year=summary.max_verified_year,
                max_partial_year=summary.max_partial_year,
                verified_start_date=summary.coverage_start_date,
                verified_end_date=summary.coverage_end_date,
                complete_years=complete_years,
                partial_years=partial_years,
                unverified_years=unverified_years,
                years=[
                    CalendarCoverageRecordResponse(
                        exchange=c.exchange,
                        year=c.year,
                        coverage_status=c.coverage_status.value,
                        coverage_start_date=c.coverage_start_date,
                        coverage_end_date=c.coverage_end_date,
                        annual_circular_id=c.annual_circular_id,
                        annual_source_url=c.annual_source_url,
                        annual_source_sha256=c.annual_source_sha256,
                        verified_by=c.verified_by,
                        verified_at=c.verified_at,
                        notes=c.notes,
                    )
                    for c in yearly
                ],
            )
        )
    return out


def _serialize_overrides(
    snapshot: CalendarSnapshot,
    *,
    exchange_filter: str | None = None,
) -> list[CalendarSessionOverrideResponse]:
    items = [
        ovr
        for ovr in snapshot.overrides.values()
        if exchange_filter is None or ovr.exchange == exchange_filter
    ]
    items.sort(key=lambda o: (o.exchange, o.session_date))
    return [
        CalendarSessionOverrideResponse(
            exchange=ovr.exchange,
            session_date=ovr.session_date,
            session_type=ovr.session_type.value,
            is_open=ovr.is_open,
            verification_status=ovr.verification_status.value,
            circular_id=ovr.circular_id,
            source_url=ovr.source_url,
            source_publication_date=ovr.source_publication_date,
            source_sha256=ovr.source_sha256,
            notes=ovr.notes,
            windows=[
                CalendarSessionWindowResponse(
                    window_seq=w.window_seq,
                    window_type=w.window_type.value,
                    open_time_ist=w.open_time_ist.strftime("%H:%M:%S"),
                    close_time_ist=w.close_time_ist.strftime("%H:%M:%S"),
                    session_site=w.session_site,
                    notes=w.notes,
                )
                for w in ovr.windows
            ],
        )
        for ovr in items
    ]


@router.get("/status", response_model=CalendarStatusResponse)
def get_calendar_status(
    exchange: str | None = Query(default=None, min_length=1, max_length=16),
    session: Session = Depends(get_db_session),
) -> CalendarStatusResponse:
    """Return active exchange calendar registry status, verified horizons, and coverage."""
    exch_filter = _validate_real_exchange_param(exchange)
    state = get_calendar_registry_state(session)
    if state is None:
        raise RegistryNoActiveVersionError(
            "No active calendar registry version is configured in calendar_registry_state.",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    ver = get_active_calendar_version(session)
    snapshot = load_calendar_snapshot(session, version_seq=ver.version_seq)
    exchanges = _build_exchange_summaries(snapshot, exchange_filter=exch_filter)
    overrides = _serialize_overrides(snapshot, exchange_filter=exch_filter)
    return CalendarStatusResponse(
        active_version_seq=ver.version_seq,
        active_version_tag=ver.version_tag,
        manifest_sha256=ver.manifest_sha256,
        activated_by=state.activated_by,
        activated_at=state.activated_at,
        activation_reason=state.activation_reason,
        timezone=CANONICAL_MARKET_TIMEZONE,
        calendar_mode=snapshot.version.calendar_mode.value,
        live_trading_enabled=live_order_routing_enabled(),
        override_count=len(overrides),
        exchanges=exchanges,
    )


@router.get("/versions", response_model=list[CalendarVersionSummaryResponse])
def list_registry_versions(
    limit: int = Query(default=50, ge=1, le=200),
    exchange: str | None = Query(default=None, min_length=1, max_length=16),
    session: Session = Depends(get_db_session),
) -> list[CalendarVersionSummaryResponse]:
    """List immutable persisted calendar registry versions ordered newest first."""
    exch_filter = _validate_real_exchange_param(exchange)
    state = get_calendar_registry_state(session)
    active_seq = state.active_version_seq if state is not None else None
    versions = list_calendar_versions(session, limit=limit)
    results: list[CalendarVersionSummaryResponse] = []
    for ver in versions:
        snapshot = load_calendar_snapshot(session, version_seq=ver.version_seq)
        results.append(
            CalendarVersionSummaryResponse(
                version_seq=ver.version_seq,
                version_tag=ver.version_tag,
                manifest_sha256=ver.manifest_sha256,
                parent_version_seq=ver.parent_version_seq,
                rollback_of_version_seq=ver.rollback_of_version_seq,
                is_active=(active_seq == ver.version_seq),
                created_by=ver.created_by,
                source_summary=ver.source_summary,
                notes=ver.notes,
                created_at=ver.created_at,
                exchanges=_build_exchange_summaries(snapshot, exchange_filter=exch_filter),
            )
        )
    return results


@router.get("/versions/{version_seq}", response_model=CalendarVersionDetailResponse)
def get_registry_version_detail(
    version_seq: int = Path(ge=1),
    exchange: str | None = Query(default=None, min_length=1, max_length=16),
    session: Session = Depends(get_db_session),
) -> CalendarVersionDetailResponse:
    """Return full read-only details, exchange coverage, and session overrides for one version."""
    exch_filter = _validate_real_exchange_param(exchange)
    ver = get_calendar_version(session, version_seq)
    state = get_calendar_registry_state(session)
    active_seq = state.active_version_seq if state is not None else None
    snapshot = load_calendar_snapshot(session, version_seq=ver.version_seq)
    exchanges = _build_exchange_summaries(snapshot, exchange_filter=exch_filter)
    overrides = _serialize_overrides(snapshot, exchange_filter=exch_filter)
    return CalendarVersionDetailResponse(
        version_seq=ver.version_seq,
        version_tag=ver.version_tag,
        manifest_sha256=ver.manifest_sha256,
        parent_version_seq=ver.parent_version_seq,
        rollback_of_version_seq=ver.rollback_of_version_seq,
        is_active=(active_seq == ver.version_seq),
        timezone=CANONICAL_MARKET_TIMEZONE,
        calendar_mode=snapshot.version.calendar_mode.value,
        live_trading_enabled=live_order_routing_enabled(),
        created_by=ver.created_by,
        source_summary=ver.source_summary,
        notes=ver.notes,
        created_at=ver.created_at,
        exchanges=exchanges,
        override_count=len(overrides),
        overrides=overrides,
    )
