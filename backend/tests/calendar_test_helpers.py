"""Explicit test-only exchange calendar registry fixtures for isolated pytest runs.

IMPORTANT:
- These helpers are STRICTLY for automated test fixtures.
- They mark synthetic/test coverage as `verified_by="pytest_fixture"` using synthetic
  SHA-256 digests (`test://pytest/...`) and MUST NEVER be imported or called by runtime
  production code or seeded as authentic NSE/BSE circular evidence.
"""

from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import date, datetime, time, timedelta, timezone
from uuid import uuid4

from sqlalchemy.engine import Engine
from sqlalchemy.orm import sessionmaker

from app.database.session import make_session_factory
from app.market_data.bars import Bar
from app.market_data.calendar import (
    CANONICAL_MARKET_TIMEZONE,
    CalendarMode,
    CalendarSnapshot,
    CalendarVersionIdentity,
    CoverageStatus,
    ExchangeCoverageMetadata,
    ExchangeSessionOverride,
    KNOWN_NSE_BSE_HOLIDAYS,
    MARKET_TZ,
    SessionType,
    SessionWindow,
    SessionWindowType,
    VerificationStatus,
    VersionedExchangeCalendar,
)
from app.services.calendar_registry import (
    CoverageRecordInput,
    OverrideWindowInput,
    SessionOverrideInput,
    create_calendar_version,
)

TEST_FIXTURE_SHA256 = "f" * 64
TEST_VERIFIED_AT = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)


def seed_test_verified_calendar(
    engine_or_factory: Engine | sessionmaker,
    *,
    exchanges: tuple[str, ...] = ("NSE", "BSE"),
    years: Iterable[int] = (2024, 2025, 2026),
    holidays: Iterable[date] | None = None,
    extra_overrides: Sequence[SessionOverrideInput] = (),
    version_tag: str | None = None,
    activate: bool = True,
):
    """Persist an explicit test-only complete calendar version covering `exchanges` and `years`."""
    factory = (
        engine_or_factory
        if isinstance(engine_or_factory, sessionmaker)
        else make_session_factory(engine_or_factory)
    )
    year_list = sorted({int(y) for y in years})
    holiday_set = set(KNOWN_NSE_BSE_HOLIDAYS if holidays is None else holidays)

    coverage_records = [
        CoverageRecordInput(
            exchange=exch,
            year=yr,
            coverage_status=CoverageStatus.COMPLETE,
            coverage_start_date=date(yr, 1, 1),
            coverage_end_date=date(yr, 12, 31),
            annual_circular_id=f"PYTEST-FIXTURE-{exch}-{yr}",
            annual_source_url=f"test://pytest-calendar/{exch}/{yr}",
            annual_source_sha256=TEST_FIXTURE_SHA256,
            verified_by="pytest_fixture",
            verified_at=TEST_VERIFIED_AT,
            notes="Test-only verified calendar fixture (never production circular evidence)",
        )
        for exch in exchanges
        for yr in year_list
    ]

    override_map: dict[tuple[str, date], SessionOverrideInput] = {}
    year_set = set(year_list)
    for exch in exchanges:
        for h_date in sorted(holiday_set):
            if h_date.year in year_set:
                override_map[(exch, h_date)] = SessionOverrideInput(
                    exchange=exch,
                    session_date=h_date,
                    session_type=SessionType.CLOSED_HOLIDAY,
                    is_open=False,
                    verification_status=VerificationStatus.VERIFIED,
                    circular_id=f"PYTEST-HOL-{exch}-{h_date.isoformat()}",
                    source_url=f"test://pytest-calendar/{exch}/{h_date.isoformat()}",
                    source_sha256=TEST_FIXTURE_SHA256,
                    evidence_notes="Test-only holiday fixture",
                    verified_by="pytest_fixture",
                    verified_at=TEST_VERIFIED_AT,
                )
    for extra in extra_overrides:
        override_map[(extra.exchange.strip().upper(), extra.session_date)] = extra

    tag = version_tag or f"pytest-verified-{uuid4().hex[:10]}"
    return create_calendar_version(
        factory,
        version_tag=tag,
        coverage_records=coverage_records,
        overrides=list(override_map.values()),
        activate=activate,
        created_by="pytest_fixture",
        notes="Isolated test-only verified calendar fixture",
        source_summary="test_only_fixture",
    )


def build_test_calendar_port(
    *,
    exchanges: tuple[str, ...] = ("NSE", "BSE"),
    years: Iterable[int] = (2024, 2025, 2026),
    holidays: Iterable[date] | None = None,
    extra_overrides: Sequence[ExchangeSessionOverride] = (),
    version_seq: int = 900,
    version_tag: str = "pytest-inmemory-verified-v1",
) -> VersionedExchangeCalendar:
    """Create an in-memory test-only VersionedExchangeCalendar without touching a DB."""
    year_list = sorted({int(y) for y in years})
    holiday_set = set(KNOWN_NSE_BSE_HOLIDAYS if holidays is None else holidays)

    cov_by_exch = {
        exch: tuple(
            ExchangeCoverageMetadata(
                exchange=exch,
                year=yr,
                coverage_status=CoverageStatus.COMPLETE,
                coverage_start_date=date(yr, 1, 1),
                coverage_end_date=date(yr, 12, 31),
                annual_circular_id=f"PYTEST-INMEM-{exch}-{yr}",
                annual_source_url=f"test://pytest-inmem/{exch}/{yr}",
                annual_source_sha256=TEST_FIXTURE_SHA256,
                verified_by="pytest_fixture",
                verified_at=TEST_VERIFIED_AT,
                notes="In-memory test-only verified calendar fixture",
            )
            for yr in year_list
        )
        for exch in exchanges
    }

    overrides: dict[tuple[str, date], ExchangeSessionOverride] = {}
    year_set = set(year_list)
    for exch in exchanges:
        for h_date in sorted(holiday_set):
            if h_date.year in year_set:
                overrides[(exch, h_date)] = ExchangeSessionOverride(
                    override_id=f"test-hol-{exch}-{h_date.isoformat()}",
                    exchange=exch,
                    session_date=h_date,
                    session_type=SessionType.CLOSED_HOLIDAY,
                    is_open=False,
                    verification_status=VerificationStatus.VERIFIED,
                    circular_id=f"PYTEST-HOL-{exch}-{h_date.isoformat()}",
                    source_url=f"test://pytest-inmem/{exch}/{h_date.isoformat()}",
                    source_sha256=TEST_FIXTURE_SHA256,
                    notes="In-memory test holiday fixture",
                )
    for extra in extra_overrides:
        overrides[(extra.exchange, extra.session_date)] = extra

    snap = CalendarSnapshot(
        version=CalendarVersionIdentity(
            version_seq=version_seq,
            version_tag=version_tag,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            manifest_sha256=TEST_FIXTURE_SHA256,
        ),
        coverage_by_exchange=cov_by_exch,
        overrides=overrides,
    )
    return VersionedExchangeCalendar(snapshots={version_seq: snap}, active_version_seq=version_seq)


def as_sample_weekday_bars(
    bars: Sequence[Bar],
    *,
    start_day: date = date(2024, 1, 1),
    symbol: str | None = None,
) -> list[Bar]:
    """Re-map synthetic generated bars onto valid Mon-Fri dates under isolated `SAMPLE` provenance."""
    out: list[Bar] = []
    cur = start_day
    for bar in bars:
        while cur.weekday() >= 5:
            cur += timedelta(days=1)
        ts = datetime(cur.year, cur.month, cur.day, 9, 15, tzinfo=MARKET_TZ)
        out.append(
            replace(
                bar,
                symbol=symbol or bar.symbol,
                exchange="SAMPLE",
                source="sample_file",
                bar_time=ts.isoformat(),
            )
        )
        cur += timedelta(days=1)
    return out
