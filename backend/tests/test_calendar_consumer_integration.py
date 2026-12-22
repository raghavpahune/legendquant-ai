"""Comprehensive Phase 4G-2 Step 3A integration tests for exchange calendar consumers."""

from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import select, text

from app.database.session import create_schema, make_engine, make_session_factory, session_scope
from app.execution.costs import CostSchedule
from app.execution.live_disabled import live_order_routing_enabled
from app.market_data.bars import Bar
from app.market_data.calendar import (
    CalendarCoverageError,
    CalendarMode,
    CoverageStatus,
    MARKET_TZ,
    RegistryNoActiveVersionError,
    RegistryUnavailableError,
    SessionType,
    SessionWindowType,
    SessionWindowUnverifiedError,
    SyntheticCalendarIsolationError,
    SyntheticSampleCalendarAdapter,
    UnverifiedCalendarHorizonError,
    VerificationStatus,
    is_indian_session_time,
    missing_exchange_sessions,
)
from app.market_data.providers import HistoricalFetchRequest, MockMarketDataProvider, ProviderRegistry
from app.market_data.sample import load_sample_bars
from app.models.tables import (
    DailyRiskSession,
    Execution,
    JournalEntry,
    MarketDataIngestionLog,
    Order,
    ResearchRun,
    RiskDecision,
)
from app.research import MultiStockScanFilters, scan_market_universe
from app.services import (
    OverrideWindowInput,
    SessionOverrideInput,
    create_calendar_version,
    create_paper_account,
    ensure_daily_risk_session,
    ensure_sample_strategy,
    evaluate_entry_risk_for_account,
    execute_and_persist_backtest,
    execute_and_persist_comparison,
    execute_and_persist_scan,
    execute_and_persist_walk_forward,
    execute_paper_order,
    generate_signals_for_instrument,
    get_data_coverage,
    get_or_create_demo_account,
    get_or_create_instrument,
    ingest_bars,
    ingest_from_provider,
    invalidate_calendar_cache,
    is_kolkata_trading_day,
    load_versioned_exchange_calendar,
    record_risk_decision,
    resolve_exchange_calendar,
    resolve_research_run_calendar,
    run_paper_trading_workflow,
    scan_instruments,
    submit_paper_order,
)
from calendar_test_helpers import TEST_FIXTURE_SHA256, TEST_VERIFIED_AT, seed_test_verified_calendar

REPO_ROOT = Path(__file__).resolve().parents[2]


def _upgrade_db(tmp_path: Path, name: str = "alembic_step3a.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    return url, engine, make_session_factory(engine)


def _daily_bar(
    symbol: str,
    exchange: str,
    d: date,
    close: Decimal = Decimal("1000.00"),
    *,
    source: str = "historical_csv",
    volume: int = 50_000,
) -> Bar:
    ts = datetime(d.year, d.month, d.day, 9, 15, tzinfo=MARKET_TZ)
    return Bar(
        symbol=symbol,
        exchange=exchange,
        timeframe="1d",
        bar_time=ts.isoformat(),
        open=close - Decimal("2.00"),
        high=close + Decimal("5.00"),
        low=max(Decimal("1.00"), close - Decimal("5.00")),
        close=close,
        volume=volume,
        source=source,
        quality_status="ok",
    )


def _open_trading_bars(
    symbol: str,
    exchange: str,
    dates: list[date],
    *,
    start_price: Decimal = Decimal("100.00"),
    source: str = "historical_csv",
) -> list[Bar]:
    return [
        _daily_bar(
            symbol,
            exchange,
            d,
            start_price + Decimal(idx),
            source=source,
            volume=10_000 + (idx * 2500 if idx == len(dates) - 1 else 0),
        )
        for idx, d in enumerate(dates)
    ]


def test_alembic_v1_unverified_nse_and_partial_bse_fail_closed_across_all_consumers(
    tmp_path: Path,
) -> None:
    """Registry v1 (NSE=unverified, BSE=partial, 0 complete years) must fail closed everywhere."""
    _url, engine, factory = _upgrade_db(tmp_path, "v1_fail_closed.db")
    try:
        # Prepare a real mock bar series without writing through ingest_bars
        nse_bar = _daily_bar("RELIANCE", "NSE", date(2024, 1, 20), Decimal("2500.00"), source="mock")
        bse_bar = _daily_bar("BOM500325", "BSE", date(2024, 1, 20), Decimal("2500.00"), source="mock")
        provider = MockMarketDataProvider()
        provider.register_series(symbol="RELIANCE", exchange="NSE", timeframe="1d", bars=[nse_bar])
        provider.register_series(symbol="BOM500325", exchange="BSE", timeframe="1d", bars=[bse_bar])
        registry = ProviderRegistry([provider])

        with session_scope(factory) as session:
            acct, _lim = create_paper_account(
                session, name="v1_fail_desk", initial_cash=Decimal("1000000.00")
            )
            assert (
                session.scalar(
                    select(DailyRiskSession).where(DailyRiskSession.account_id == acct.id)
                )
                is None
            )

            # 1. is_kolkata_trading_day rejects NSE & BSE
            with pytest.raises(CalendarCoverageError, match="unverified"):
                is_kolkata_trading_day(date(2024, 2, 5), session=session, exchange="NSE")
            with pytest.raises(CalendarCoverageError, match="partial"):
                is_kolkata_trading_day(date(2024, 1, 20), session=session, exchange="BSE")
            with pytest.raises(CalendarCoverageError):
                is_indian_session_time("2024-02-05T10:00:00+05:30", exchange="NSE", timeframe="5m")
            with pytest.raises(CalendarCoverageError):
                missing_exchange_sessions(["2024-02-05T09:15:00+05:30"], exchange="BSE")

            # 2. daily_risk fails closed & writes NO DailyRiskSession row
            with pytest.raises(CalendarCoverageError):
                ensure_daily_risk_session(
                    session,
                    account_id=acct.id,
                    exchange="NSE",
                    as_of=datetime(2024, 2, 5, 10, 0, tzinfo=MARKET_TZ),
                )
            with pytest.raises(CalendarCoverageError):
                ensure_daily_risk_session(
                    session,
                    account_id=acct.id,
                    exchange="BSE",
                    as_of=datetime(2024, 2, 5, 10, 0, tzinfo=MARKET_TZ),
                )
            assert session.scalars(select(DailyRiskSession)).all() == []

            # 3. ingestion & provider ingestion fail closed on both NSE (unverified) and BSE (partial)
            with pytest.raises(CalendarCoverageError):
                ingest_bars(session, [nse_bar], provenance="historical_import")
            with pytest.raises(CalendarCoverageError):
                ingest_bars(session, [bse_bar], provenance="historical_import")
            with pytest.raises(CalendarCoverageError):
                ingest_from_provider(
                    session,
                    registry=registry,
                    provider_name="mock",
                    request=HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE"),
                )
            with pytest.raises(CalendarCoverageError):
                ingest_from_provider(
                    session,
                    registry=registry,
                    provider_name="mock",
                    request=HistoricalFetchRequest(symbol="BOM500325", exchange="BSE"),
                )

            # Seed pre-0007 style instrument + candle directly to test downstream consumers on v1
            nse_inst = get_or_create_instrument(
                session, symbol="RELIANCE", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            bse_inst = get_or_create_instrument(
                session, symbol="BOM500325", exchange="BSE", is_sample=False, provenance="historical_import"
            )
            # Bypass ingest_bars intentionally ONLY to simulate legacy pre-0007 stored candles on v1 DB
            from app.models.tables import Candle

            session.add(
                Candle(
                    instrument_id=nse_inst.id,
                    timeframe="1d",
                    bar_time=datetime(2024, 2, 5, 3, 45, tzinfo=timezone.utc),
                    open=Decimal("2500"),
                    high=Decimal("2510"),
                    low=Decimal("2490"),
                    close=Decimal("2505"),
                    volume=10_000,
                    source="historical_csv",
                    quality_status="ok",
                )
            )
            session.add(
                Candle(
                    instrument_id=bse_inst.id,
                    timeframe="1d",
                    bar_time=datetime(2024, 2, 5, 3, 45, tzinfo=timezone.utc),
                    open=Decimal("2500"),
                    high=Decimal("2510"),
                    low=Decimal("2490"),
                    close=Decimal("2505"),
                    volume=10_000,
                    source="historical_csv",
                    quality_status="ok",
                )
            )
            session.flush()

            # 4. Data coverage, scanners, signals, research, risk, orders MUST propagate CalendarCoverageError
            with pytest.raises(CalendarCoverageError):
                get_data_coverage(session)
            with pytest.raises(CalendarCoverageError):
                scan_market_universe(session, filters=MultiStockScanFilters(exchanges=("NSE",)))
            with pytest.raises(CalendarCoverageError):
                scan_instruments(session, timeframe="1d")
            with pytest.raises(CalendarCoverageError):
                generate_signals_for_instrument(session, instrument_id=nse_inst.id)
            with pytest.raises(CalendarCoverageError):
                execute_and_persist_scan(session, filters=MultiStockScanFilters(exchanges=("BSE",)))
            with pytest.raises(CalendarCoverageError):
                execute_and_persist_backtest(
                    session, strategy_code="sample_sma_volume", instrument_ids=[nse_inst.id]
                )
            with pytest.raises(CalendarCoverageError):
                evaluate_entry_risk_for_account(
                    session,
                    account_id=acct.id,
                    instrument_id=nse_inst.id,
                    as_of=datetime(2024, 2, 5, 10, 0, tzinfo=MARKET_TZ),
                )
            with pytest.raises(CalendarCoverageError):
                submit_paper_order(
                    session,
                    account_id=acct.id,
                    instrument_id=bse_inst.id,
                    side="sell",
                    order_type="market",
                    requested_quantity=1,
                    submitted_at=datetime(2024, 2, 5, 10, 0, tzinfo=MARKET_TZ),
                )
            assert session.scalars(select(Order)).all() == []
            assert session.scalars(select(RiskDecision)).all() == []
            assert session.scalars(select(ResearchRun)).all() == []
    finally:
        engine.dispose()


def test_unverified_window_and_future_horizon_and_db_unavailable_fail_closed(
    tmp_path: Path,
) -> None:
    """Verify unverified intraday windows, >horizon 2027 dates, and DB registry outages fail closed."""
    url = f"sqlite:///{(tmp_path / 'fail_edges.db').as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    factory = make_session_factory(engine)

    try:
        # 1. Fresh DB with no seeded active registry fails closed on real NSE
        with session_scope(factory) as session:
            acct, _ = create_paper_account(session, name="empty_db_acct", initial_cash=Decimal("1000000"))
            with pytest.raises(RegistryNoActiveVersionError):
                ensure_daily_risk_session(
                    session,
                    account_id=acct.id,
                    exchange="NSE",
                    as_of=datetime(2026, 2, 2, 10, 0, tzinfo=MARKET_TZ),
                )

        # Seed complete test coverage for 2024 and 2026 only (leave 2027 unverified beyond horizon)
        seed_test_verified_calendar(engine, years=(2024, 2026))

        # 2. Out-of-horizon 2027 date raises UnverifiedCalendarHorizonError across consumers
        with session_scope(factory) as session:
            acct = session.scalar(select(DailyRiskSession))
            assert acct is None  # Nothing created yet
            user, _ = create_paper_account(session, name="horizon_acct", initial_cash=Decimal("1000000"))
            future_dt = datetime(2027, 1, 4, 10, 0, tzinfo=MARKET_TZ)  # Monday in 2027!
            with pytest.raises(UnverifiedCalendarHorizonError):
                ensure_daily_risk_session(session, account_id=user.id, exchange="NSE", as_of=future_dt)
            with pytest.raises(UnverifiedCalendarHorizonError):
                ingest_bars(
                    session,
                    [_daily_bar("FUTURE", "NSE", date(2027, 1, 4), Decimal("500.00"))],
                )

        # 3. Override with UNVERIFIED_WINDOW in an otherwise partial/complete domain fails intraday
        with session_scope(factory) as session:
            snap = resolve_exchange_calendar(session, exchange="NSE")
            # Build in-memory VersionedExchangeCalendar containing an UNVERIFIED_WINDOW override on 2025-10-21
            from app.market_data.calendar import (
                CalendarSnapshot,
                CalendarVersionIdentity,
                ExchangeCoverageMetadata,
                ExchangeSessionOverride,
                VersionedExchangeCalendar,
            )

            cov_2025_partial = ExchangeCoverageMetadata(
                exchange="BSE",
                year=2025,
                coverage_status=CoverageStatus.PARTIAL,
                notes="Partial 2025 with unverified Diwali timing",
            )
            unver_diwali = ExchangeSessionOverride(
                override_id="bse-2025-10-21-unver",
                exchange="BSE",
                session_date=date(2025, 10, 21),
                session_type=SessionType.UNVERIFIED_WINDOW,
                is_open=True,
                verification_status=VerificationStatus.UNVERIFIED,
                notes="Pending official BSE Muhurat window circular",
            )
            mem_cal = VersionedExchangeCalendar(
                snapshots={
                    99: CalendarSnapshot(
                        version=CalendarVersionIdentity(
                            version_seq=99,
                            version_tag="test-unverified-window-v99",
                            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
                            manifest_sha256=TEST_FIXTURE_SHA256,
                        ),
                        coverage_by_exchange={"BSE": (cov_2025_partial,)},
                        overrides={("BSE", date(2025, 10, 21)): unver_diwali},
                    )
                },
                active_version_seq=99,
            )
            intraday_diwali = Bar(
                symbol="SENSEX",
                exchange="BSE",
                timeframe="5m",
                bar_time="2025-10-21T18:15:00+05:30",
                open=Decimal("70000"),
                high=Decimal("70100"),
                low=Decimal("69900"),
                close=Decimal("70050"),
                volume=5000,
                source="historical_csv",
                quality_status="ok",
            )
            with pytest.raises(SessionWindowUnverifiedError):
                ingest_bars(
                    session,
                    [intraday_diwali],
                    calendar_version_seq=99,
                    calendar_port=mem_cal,
                )

            bse_inst = get_or_create_instrument(
                session, symbol="UNVERBSE", exchange="BSE", is_sample=False, provenance="historical_import"
            )
            with pytest.raises(SessionWindowUnverifiedError):
                submit_paper_order(
                    session,
                    account_id=user.id,
                    instrument_id=bse_inst.id,
                    side="sell",
                    order_type="market",
                    requested_quantity=1,
                    timeframe="5m",
                    submitted_at="2025-10-21T18:15:00+05:30",
                    calendar_version_seq=99,
                    calendar_port=mem_cal,
                )

        # 4. Dropped/corrupted registry state raises RegistryUnavailableError when DB fails
        invalidate_calendar_cache()
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE calendar_registry_state"))
        with session_scope(factory) as session:
            with pytest.raises(RegistryUnavailableError):
                resolve_exchange_calendar(session, exchange="NSE")
    finally:
        invalidate_calendar_cache()
        engine.dispose()


def test_exchange_separation_split_windows_and_provenance_end_to_end(tmp_path: Path) -> None:
    """Verify NSE/BSE separate holiday schedules, Saturday PR/DR windows, paper order gating & provenance."""
    url = f"sqlite:///{(tmp_path / 'nse_bse_split.db').as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    factory = make_session_factory(engine)

    # Seed verified test calendar where:
    # - NSE has 2024-03-02 verified open Saturday special session with PR (09:15-10:00) & DR (11:30-12:30)
    # - BSE ALSO closed on 2024-01-26, while NSE closed on 2024-04-02 (illustrative exchange difference!) and BSE open on 2024-04-02
    sat_special = SessionOverrideInput(
        exchange="NSE",
        session_date=date(2024, 3, 2),
        session_type=SessionType.SPECIAL_WEEKEND,
        is_open=True,
        verification_status=VerificationStatus.VERIFIED,
        windows=(
            OverrideWindowInput(
                window_seq=1,
                window_type=SessionWindowType.NORMAL,
                open_time_ist=time(9, 15),
                close_time_ist=time(10, 0),
                session_site="PR",
            ),
            OverrideWindowInput(
                window_seq=2,
                window_type=SessionWindowType.NORMAL,
                open_time_ist=time(11, 30),
                close_time_ist=time(12, 30),
                session_site="DR",
            ),
        ),
        circular_id="PYTEST-PRDR-2024-03-02",
        source_url="test://pytest/prdr",
        source_sha256=TEST_FIXTURE_SHA256,
        verified_by="pytest_fixture",
        verified_at=TEST_VERIFIED_AT,
    )
    nse_only_closed = SessionOverrideInput(
        exchange="NSE",
        session_date=date(2024, 4, 2),
        session_type=SessionType.CLOSED_HOLIDAY,
        is_open=False,
        verification_status=VerificationStatus.VERIFIED,
        circular_id="PYTEST-NSE-ONLY-CLOSED",
        source_url="test://pytest/nse-closed",
        source_sha256=TEST_FIXTURE_SHA256,
        verified_by="pytest_fixture",
        verified_at=TEST_VERIFIED_AT,
    )
    ver = seed_test_verified_calendar(
        engine,
        years=(2024,),
        extra_overrides=[sat_special, nse_only_closed],
        version_tag="test-sep-v2",
    )

    try:
        with session_scope(factory) as session:
            # Exchange separation: 2024-04-02 closed on NSE, open on BSE!
            assert is_kolkata_trading_day(date(2024, 4, 2), session=session, exchange="NSE") is False
            assert is_kolkata_trading_day(date(2024, 4, 2), session=session, exchange="BSE") is True
            assert is_kolkata_trading_day(date(2024, 3, 2), session=session, exchange="NSE") is True
            assert is_kolkata_trading_day(date(2024, 3, 2), session=session, exchange="BSE") is False

            # Split PR/DR intraday window acceptance vs break rejection
            pr_bar = Bar(
                symbol="TCS",
                exchange="NSE",
                timeframe="5m",
                bar_time="2024-03-02T09:30:00+05:30",
                open=Decimal("4000"),
                high=Decimal("4010"),
                low=Decimal("3995"),
                close=Decimal("4005"),
                volume=10_000,
                source="kite_connect",
                quality_status="ok",
            )
            dr_bar = Bar(
                symbol="TCS",
                exchange="NSE",
                timeframe="5m",
                bar_time="2024-03-02T11:45:00+05:30",
                open=Decimal("4005"),
                high=Decimal("4015"),
                low=Decimal("4000"),
                close=Decimal("4010"),
                volume=12_000,
                source="kite_connect",
                quality_status="ok",
            )
            break_bar = Bar(
                symbol="TCS",
                exchange="NSE",
                timeframe="5m",
                bar_time="2024-03-02T10:30:00+05:30",
                open=Decimal("4005"),
                high=Decimal("4006"),
                low=Decimal("4004"),
                close=Decimal("4005"),
                volume=100,
                source="kite_connect",
                quality_status="ok",
            )
            provider = MockMarketDataProvider()
            provider.register_series(symbol="TCS", exchange="NSE", timeframe="5m", bars=[pr_bar, dr_bar])
            summary = ingest_from_provider(
                session,
                registry=ProviderRegistry([provider]),
                provider_name="mock",
                request=HistoricalFetchRequest(symbol="TCS", exchange="NSE", timeframe="5m"),
            )
            assert summary.candles_inserted == 2
            log_row = session.get(MarketDataIngestionLog, summary.log_id)
            assert log_row is not None
            assert log_row.calendar_version_seq == ver.version_seq
            assert log_row.calendar_version_tag == ver.version_tag
            assert log_row.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value

            # Mid-session transition gap (10:30 IST between PR and DR) rejected fail-closed!
            with pytest.raises(ValueError, match="out_of_session_intraday"):
                ingest_bars(session, [break_bar], provenance="broker_feed")

            # Daily risk session on verified Saturday special session marks is_trading_day=1 + provenance!
            tcs_inst = summary.instrument
            ingest_bars(
                session,
                [_daily_bar("TCS", "NSE", date(2024, 3, 2), Decimal("4005.00"))],
                instrument=tcs_inst,
                provenance="historical_import",
                allow_real_provenance_coexistence=True,
            )
            acct, _ = create_paper_account(
                session,
                name="sep_desk",
                initial_cash=Decimal("1000000.00"),
            )
            drs_sat = ensure_daily_risk_session(
                session,
                account_id=acct.id,
                exchange="NSE",
                as_of=datetime(2024, 3, 2, 9, 30, tzinfo=MARKET_TZ),
            )
            assert drs_sat.is_trading_day == 1
            assert drs_sat.calendar_version_seq == ver.version_seq
            assert drs_sat.calendar_version_tag == ver.version_tag
            assert drs_sat.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value

            # Paper order submission & execution gated by verified sessions/windows + provenance!
            dec_row, approval = evaluate_entry_risk_for_account(
                session,
                account_id=acct.id,
                instrument_id=tcs_inst.id,
                signal_close=Decimal("4005.00"),
                as_of=datetime(2024, 3, 2, 9, 30, tzinfo=MARKET_TZ),
            )
            assert approval.approved is True
            assert dec_row.calendar_version_seq == ver.version_seq
            assert dec_row.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value

            # Closed NSE holiday/day (2024-04-02) rejects order submission!
            with pytest.raises(ValueError, match="closed"):
                submit_paper_order(
                    session,
                    account_id=acct.id,
                    instrument_id=tcs_inst.id,
                    side="buy",
                    order_type="market",
                    requested_quantity=1,
                    risk_decision_id=dec_row.id,
                    timeframe="1d",
                    submitted_at=datetime(2024, 4, 2, 10, 0, tzinfo=MARKET_TZ),
                )
            # Mid-session gap rejects intraday paper order submission!
            with pytest.raises(ValueError, match="outside verified NSE session windows"):
                submit_paper_order(
                    session,
                    account_id=acct.id,
                    instrument_id=tcs_inst.id,
                    side="buy",
                    order_type="market",
                    requested_quantity=1,
                    risk_decision_id=dec_row.id,
                    timeframe="5m",
                    submitted_at=datetime(2024, 3, 2, 10, 30, tzinfo=MARKET_TZ),
                )

            # Valid DR intraday window allows submit + execute + close + full provenance!
            buy_ord = submit_paper_order(
                session,
                account_id=acct.id,
                instrument_id=tcs_inst.id,
                side="buy",
                order_type="market",
                requested_quantity=1,
                risk_decision_id=dec_row.id,
                timeframe="5m",
                submitted_at=datetime(2024, 3, 2, 11, 40, tzinfo=MARKET_TZ),
                idempotency_key="sep-buy-1",
            )
            assert buy_ord.calendar_version_seq == ver.version_seq
            assert buy_ord.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value

            execute_paper_order(
                session,
                order_id=buy_ord.id,
                fill_price=Decimal("4005.00"),
                fill_time=datetime(2024, 3, 2, 11, 45, tzinfo=MARKET_TZ),
                costs=CostSchedule(code="ZERO", slippage_bps=Decimal("0"), fee_bps=Decimal("0"), note="test zero costs"),
            )
            buy_exec = session.scalar(select(Execution).where(Execution.order_id == buy_ord.id))
            assert buy_exec is not None
            assert buy_exec.calendar_version_seq == ver.version_seq
            assert buy_exec.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value

            sell_ord = submit_paper_order(
                session,
                account_id=acct.id,
                instrument_id=tcs_inst.id,
                side="sell",
                order_type="market",
                requested_quantity=1,
                timeframe="5m",
                submitted_at=datetime(2024, 3, 2, 12, 0, tzinfo=MARKET_TZ),
                idempotency_key="sep-sell-1",
            )
            execute_paper_order(
                session,
                order_id=sell_ord.id,
                fill_price=Decimal("4020.00"),
                fill_time=datetime(2024, 3, 2, 12, 10, tzinfo=MARKET_TZ),
                costs=CostSchedule(code="ZERO", slippage_bps=Decimal("0"), fee_bps=Decimal("0"), note="test zero costs"),
            )
            jrn = session.scalar(select(JournalEntry).where(JournalEntry.exit_order_id == sell_ord.id))
            assert jrn is not None
            assert jrn.calendar_version_seq == ver.version_seq
            assert jrn.calendar_version_tag == ver.version_tag
            assert jrn.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value
            assert live_order_routing_enabled() is False
    finally:
        engine.dispose()


def test_historical_version_pinning_reproducibility_and_mid_op_isolation(tmp_path: Path) -> None:
    """Historical research runs must pin their recorded calendar version even after newer versions activate."""
    url = f"sqlite:///{(tmp_path / 'hist_pin.db').as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    factory = make_session_factory(engine)

    # v1: 2024-02-05..2024-03-01 weekdays open, 2024-02-15 open trading day
    v1 = seed_test_verified_calendar(engine, years=(2024,), holidays=(), version_tag="cal-v1-open-feb15")

    dates = [
        date(2024, 1, 1) + timedelta(days=i)
        for i in range(85)
        if (date(2024, 1, 1) + timedelta(days=i)).weekday() < 5
    ]
    bars = _open_trading_bars("INFY", "NSE", dates, start_price=Decimal("1500.00"))
    bench_bars = _open_trading_bars("NIFTY50", "NSE", dates, start_price=Decimal("21000.00"))

    with session_scope(factory) as session:
        inst, _ = ingest_bars(session, bars, provenance="historical_import")
        b_inst, _ = ingest_bars(session, bench_bars, provenance="historical_import")
        inst_id, b_id = inst.id, b_inst.id

        scan_res, scan_run_id = execute_and_persist_scan(
            session,
            filters=MultiStockScanFilters(exchanges=("NSE",)),
            benchmark_instrument_id=b_id,
        )
        assert scan_res.calendar_version_seq == v1.version_seq
        assert scan_res.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value

        bt_res, bt_run_id = execute_and_persist_backtest(
            session,
            strategy_code="sample_sma_volume",
            instrument_ids=[inst_id],
            benchmark_instrument_id=b_id,
        )
        wf_res, wf_run_id = execute_and_persist_walk_forward(
            session,
            strategy_code="sample_sma_volume",
            instrument_ids=[inst_id],
            benchmark_instrument_id=b_id,
            n_splits=2,
        )
        cmp_res, cmp_run_id = execute_and_persist_comparison(
            session,
            strategy_codes=["sample_sma_volume", "quant_momentum"],
            instrument_ids=[inst_id],
            benchmark_instrument_id=b_id,
        )

        for rid in (scan_run_id, bt_run_id, wf_run_id, cmp_run_id):
            assert rid is not None
            run_row = session.get(ResearchRun, rid)
            assert run_row is not None
            assert run_row.calendar_version_seq == v1.version_seq
            assert run_row.calendar_version_tag == v1.version_tag
            assert run_row.calendar_mode == CalendarMode.VERIFIED_REGISTRY.value

    # Activate v2 where 2024-02-15 becomes a CLOSED holiday (replaces active calendar!).
    v2 = seed_test_verified_calendar(
        engine,
        years=(2024,),
        holidays=(date(2024, 2, 15),),
        version_tag="cal-v2-closed-feb15",
        activate=True,
    )
    assert v2.version_seq > v1.version_seq

    try:
        with session_scope(factory) as session:
            # Active calendar now rejects the candle series on 2024-02-15!
            with pytest.raises(ValueError, match="non_trading_session:2024-02-15"):
                execute_and_persist_backtest(
                    session,
                    strategy_code="sample_sma_volume",
                    instrument_ids=[inst_id],
                )

            # Historical ResearchRun STILL resolves its recorded v1 version cleanly, NEVER v2!
            hist_cal = resolve_research_run_calendar(session, bt_run_id)
            assert hist_cal.version_seq == v1.version_seq
            assert hist_cal.version_tag == v1.version_tag

            bt_replay, replay_id = execute_and_persist_backtest(
                session,
                strategy_code="sample_sma_volume",
                instrument_ids=[inst_id],
                benchmark_instrument_id=b_id,
                calendar_version_seq=v1.version_seq,
            )
            assert bt_replay.ending_equity == bt_res.ending_equity
            assert bt_replay.metrics.total_return_pct == bt_res.metrics.total_return_pct
            replay_row = session.get(ResearchRun, replay_id)
            assert replay_row is not None and replay_row.calendar_version_seq == v1.version_seq

            # Pre-0007 ResearchRun fails closed instead of silently substituting active v2
            legacy_row = ResearchRun(
                run_type="backtest",
                strategy_code="sample_sma_volume",
                strategy_category="Baseline",
                calendar_mode=CalendarMode.LEGACY_PRE_0007.value,
            )
            session.add(legacy_row)
            session.flush()
            with pytest.raises(CalendarCoverageError, match="legacy_pre_0007"):
                resolve_research_run_calendar(session, legacy_row.id)
    finally:
        engine.dispose()


def test_mid_operation_version_pinning_never_switches(tmp_path: Path) -> None:
    """Active calendar switch mid-workflow must not mutate a pinned scan or order->execute flow."""
    url = f"sqlite:///{(tmp_path / 'midop_pin.db').as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    factory = make_session_factory(engine)

    v1 = seed_test_verified_calendar(engine, years=(2024,), holidays=(), version_tag="midop-v1")
    v2 = seed_test_verified_calendar(
        engine,
        years=(2024,),
        holidays=(date(2024, 2, 15),),
        version_tag="midop-v2",
        activate=False,
    )
    from app.services import activate_calendar_version

    dates = [
        date(2024, 2, 5) + timedelta(days=i)
        for i in range(25)
        if (date(2024, 2, 5) + timedelta(days=i)).weekday() < 5
    ]
    bars = _open_trading_bars("HDFC", "NSE", dates, start_price=Decimal("1600.00"))

    with session_scope(factory) as session:
        inst, _ = ingest_bars(session, bars, provenance="historical_import", calendar_version_seq=v1.version_seq)
        inst_id = inst.id
        acct, _ = create_paper_account(session, name="midop_desk", initial_cash=Decimal("1000000.00"))
        acct_id = acct.id

        dec_row, _ = evaluate_entry_risk_for_account(
            session,
            account_id=acct.id,
            instrument_id=inst_id,
            signal_close=Decimal("1605.00"),
            as_of=datetime(2024, 2, 14, 10, 0, tzinfo=MARKET_TZ),
        )
        buy_ord = submit_paper_order(
            session,
            account_id=acct.id,
            instrument_id=inst_id,
            side="buy",
            order_type="market",
            requested_quantity=1,
            risk_decision_id=dec_row.id,
            submitted_at=datetime(2024, 2, 14, 10, 5, tzinfo=MARKET_TZ),
            idempotency_key="midop-buy-1",
        )
        assert buy_ord.calendar_version_seq == v1.version_seq
        buy_id = buy_ord.id

    # Flip active registry to v2 (closing 2024-02-15!) BEFORE executing pending v1 order
    activate_calendar_version(
        factory,
        target_version_seq=v2.version_seq,
        reason="Switch active version before order fill",
    )

    try:
        with session_scope(factory) as session:
            # Execute on 2024-02-15: order stays pinned to v1 (where 2024-02-15 was open!) rather than silently switching to v2!
            filled = execute_paper_order(
                session,
                order_id=buy_id,
                fill_price=Decimal("1605.00"),
                fill_time=datetime(2024, 2, 15, 10, 0, tzinfo=MARKET_TZ),
                costs=CostSchedule(code="ZERO", slippage_bps=Decimal("0"), fee_bps=Decimal("0"), note="test"),
            )
            ex_row = session.scalar(select(Execution).where(Execution.order_id == filled.id))
            assert ex_row is not None
            assert ex_row.calendar_version_seq == v1.version_seq
            assert ex_row.calendar_version_tag == v1.version_tag

            # Within a single scan explicitly pinned to v1, active v2 does not interfere midway
            original_validate = __import__("app.services.market_data", fromlist=["validate_series_calendar"]).validate_series_calendar
            calls = 0

            def _wrapped_validate(*args, **kwargs):
                nonlocal calls
                calls += 1
                res = original_validate(*args, **kwargs)
                assert res[0].version_seq == v1.version_seq
                return res

            with patch("app.services.market_data.validate_series_calendar", side_effect=_wrapped_validate):
                scan_res = scan_market_universe(
                    session,
                    filters=MultiStockScanFilters(exchanges=("NSE",)),
                    benchmark_instrument_id=inst_id,
                    calendar_version_seq=v1.version_seq,
                )
            assert calls >= 2
            assert scan_res.calendar_version_seq == v1.version_seq
            assert scan_res.matched_instruments == 1
    finally:
        engine.dispose()


def test_sample_workflows_work_on_v1_seed_and_enforce_strict_isolation(
    tmp_path: Path, sample_csv_path: Path
) -> None:
    """Synthetic SAMPLE workflows remain deterministic under v1 seed and cannot leak into NSE/BSE."""
    _url, engine, factory = _upgrade_db(tmp_path, "sample_isolated_v1.db")
    sample_bars = load_sample_bars(sample_csv_path)

    try:
        # Run complete paper simulation workflow on SAMPLE despite NSE=unverified & BSE=partial!
        summary = run_paper_trading_workflow(factory, sample_bars)
        assert summary.journal_entries_created == 1

        with session_scope(factory) as session:
            # Verify persisted SAMPLE provenance (never claims verified_registry!)
            for model_cls in (DailyRiskSession, RiskDecision, Order, Execution, JournalEntry):
                rows = list(session.scalars(select(model_cls)).all())
                assert len(rows) >= 1
                for row in rows:
                    assert row.calendar_mode == CalendarMode.SYNTHETIC_SAMPLE.value
                    assert row.calendar_version_seq is None

            demo, _ = get_or_create_demo_account(session)
            cov = get_data_coverage(session)
            assert len(cov) == 1 and cov[0].exchange == "SAMPLE"

            scan_res, s_id = execute_and_persist_scan(
                session,
                filters=MultiStockScanFilters(provenance_mode="synthetic_sample", include_sample=True),
            )
            assert scan_res.matched_instruments == 1
            assert scan_res.calendar_mode == CalendarMode.SYNTHETIC_SAMPLE.value
            bt_sample, bt_id = execute_and_persist_backtest(
                session, strategy_code="sample_sma_volume", include_sample=True
            )
            assert bt_sample.bars_evaluated == 26
            assert session.get(ResearchRun, bt_id).calendar_mode == CalendarMode.SYNTHETIC_SAMPLE.value

            # Strict isolation guards: SAMPLE adapter NEVER validates NSE/BSE, real seq NEVER applied to SAMPLE
            sample_cal = SyntheticSampleCalendarAdapter()
            with pytest.raises(SyntheticCalendarIsolationError):
                resolve_exchange_calendar(session, exchange="NSE", calendar_port=sample_cal)
            with pytest.raises(SyntheticCalendarIsolationError):
                resolve_exchange_calendar(session, exchange="SAMPLE", calendar_version_seq=1)
            with pytest.raises(SyntheticCalendarIsolationError):
                is_kolkata_trading_day(
                    date(2024, 1, 22), exchange="NSE", calendar_port=sample_cal
                )
            with pytest.raises(SyntheticCalendarIsolationError):
                ensure_daily_risk_session(
                    session,
                    account_id=demo.id,
                    exchange="NSE",
                    calendar_port=sample_cal,
                )
            with pytest.raises(SyntheticCalendarIsolationError):
                scan_market_universe(
                    session,
                    filters=MultiStockScanFilters(provenance_mode="synthetic_sample", include_sample=True),
                    calendar_version_seq=1,
                )
    finally:
        engine.dispose()


def test_indicator_calendar_causality_and_numerical_equivalence(tmp_path: Path) -> None:
    """Calendar-aware indicator filtering and benchmark alignment must preserve causality & parity."""
    from app.strategies.indicators import (
        align_benchmark_date_indices,
        filter_bars_by_session_calendar,
        mansfield_relative_strength_series,
    )

    url = f"sqlite:///{(tmp_path / 'ind_causal.db').as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    factory = make_session_factory(engine)
    seed_test_verified_calendar(
        engine,
        years=(2024,),
        holidays=(date(2024, 1, 26),),
        version_tag="ind-cal-v1",
    )

    all_weekdays = [
        date(2024, 1, 1) + timedelta(days=i)
        for i in range(45)
        if (date(2024, 1, 1) + timedelta(days=i)).weekday() < 5
    ]
    open_only = [d for d in all_weekdays if d != date(2024, 1, 26)]
    asset_open = _open_trading_bars("INFY", "NSE", open_only, start_price=Decimal("1000"))
    bench_open = _open_trading_bars("NIFTY50", "NSE", open_only, start_price=Decimal("20000"))

    try:
        with session_scope(factory) as session:
            cal = load_versioned_exchange_calendar(session)

            # 1. Exact numeric index equivalence on verified open bars
            base_idx = align_benchmark_date_indices(asset_open, bench_open)
            cal_idx = align_benchmark_date_indices(
                asset_open, bench_open, calendar_port=cal, asset_exchange="NSE", benchmark_exchange="NSE"
            )
            assert base_idx == cal_idx

            # 2. Closed holiday benchmark bar skipped causally (carries forward prior open index)
            bench_with_hol = _open_trading_bars("NIFTY50", "NSE", all_weekdays, start_price=Decimal("20000"))
            filtered_bench = filter_bars_by_session_calendar(bench_with_hol, calendar_port=cal)
            assert all(
                datetime.fromisoformat(b.bar_time).astimezone(MARKET_TZ).date() != date(2024, 1, 26)
                for b in filtered_bench
            )

            # 3. Anti-lookahead proof: future unverified 2027 bar AFTER prefix cutoff must not leak back
            cutoff = 12
            future_unverified_bar = _daily_bar("NIFTY50", "NSE", date(2027, 1, 4), Decimal("25000"))
            assert align_benchmark_date_indices(
                asset_open[:cutoff],
                bench_open[:cutoff] + [future_unverified_bar],
                calendar_port=cal,
            ) == base_idx[:cutoff]

            # Mansfield RS matches numerical output identically before and after calendar filter
            assert mansfield_relative_strength_series(asset_open, bench_open, period=10) == (
                mansfield_relative_strength_series(asset_open, filtered_bench, period=10)
            )
    finally:
        engine.dispose()
