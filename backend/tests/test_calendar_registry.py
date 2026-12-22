"""Tests for persistent exchange calendar registry, migration 0007, immutability, concurrency, and caching."""

from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import delete, inspect, text, update
from sqlalchemy.exc import DatabaseError, IntegrityError

from app.database.calendar_triggers import (
    IMMUTABLE_CALENDAR_TABLES,
    drop_calendar_immutability_triggers,
    install_calendar_immutability_triggers,
)
from app.database.session import create_schema, make_engine, make_session_factory, session_scope
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    CoverageStatus,
    RegistryNoActiveVersionError,
    RegistryUnavailableError,
    SessionType,
    SessionWindowType,
    SessionWindowUnverifiedError,
    SyntheticCalendarIsolationError,
    SyntheticSampleCalendarAdapter,
    VerificationStatus,
    create_fail_closed_unverified_calendar,
    is_indian_session_time,
    missing_exchange_sessions,
)
from app.models.tables import (
    Account,
    CalendarRegistryAuditLog,
    CalendarRegistryState,
    CalendarRegistryVersion,
    CalendarSessionOverride,
    CalendarSessionWindow,
    CalendarVersionOverride,
    DailyRiskSession,
    ExchangeCalendarCoverage,
    Execution,
    Instrument,
    JournalEntry,
    MarketDataIngestionLog,
    Order,
    Position,
    ResearchRun,
    RiskDecision,
)
from app.services.calendar_registry import (
    CalendarSnapshotCache,
    CoverageRecordInput,
    OverrideWindowInput,
    SessionOverrideInput,
    activate_calendar_version,
    compute_calendar_manifest_sha256,
    create_calendar_version,
    db_identity_key,
    get_active_calendar_version,
    get_calendar_coverage,
    get_calendar_version,
    invalidate_calendar_cache,
    list_calendar_audit_logs,
    list_calendar_versions,
    load_calendar_snapshot,
    load_versioned_exchange_calendar,
    publish_calendar_correction_version,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def _make_migrated_factory(tmp_path: Path, name: str = "registry.db"):
    db_path = tmp_path / name
    db_url = f"sqlite:///{db_path.as_posix()}"
    command.upgrade(_alembic_config(db_url), "head")
    engine = make_engine(db_url)
    return engine, make_session_factory(engine), db_url


def _complete_cov(exchange: str, year: int, circular_id: str) -> CoverageRecordInput:
    return CoverageRecordInput(
        exchange=exchange,
        year=year,
        coverage_status=CoverageStatus.COMPLETE,
        coverage_start_date=date(year, 1, 1),
        coverage_end_date=date(year, 12, 31),
        annual_circular_id=circular_id,
        annual_source_url=f"https://example.invalid/{exchange.lower()}/{circular_id}",
        annual_source_sha256="a" * 64,
        verified_by="operator_test",
        verified_at=datetime(2026, 12, 20, 8, 0, tzinfo=timezone.utc),
    )


def test_migration_0007_upgrade_downgrade_and_populated_legacy_preservation(tmp_path: Path) -> None:
    db_path = tmp_path / "mig_0007.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    cfg = _alembic_config(db_url)

    # Start from 0006 with existing populated records across all 7 provenance tables.
    command.upgrade(cfg, "0006_phase4g1b_daily_risk_sessions")
    engine_v6 = make_engine(db_url)
    factory_v6 = make_session_factory(engine_v6)
    with session_scope(factory_v6) as session:
        inst = Instrument(
            id="inst-leg",
            symbol="LQDEMO",
            exchange="SAMPLE",
            name="Demo",
            currency="INR",
            is_sample=1,
            provenance="synthetic_sample",
        )
        acct = Account(
            id="acct-leg",
            name="legacy_paper_0006",
            account_type="user_paper",
            currency="INR",
            initial_cash=Decimal("100000.00"),
            cash=Decimal("90000.00"),
            peak_equity=Decimal("100000.00"),
            is_paper=1,
        )
        session.add_all([inst, acct])
        session.flush()

        session.execute(
            text(
                "INSERT INTO market_data_ingestion_logs "
                "(id, provider, instrument_id, symbol, exchange, timeframe, provenance, status, bars_fetched, bars_inserted, bars_skipped_duplicate, missing_sessions_count, invalid_bars_count, error_message, created_at) "
                "VALUES ('mdl-1', 'mock', 'inst-leg', 'LQDEMO', 'SAMPLE', '1d', 'synthetic_sample', 'success', 10, 10, 0, 0, 0, '', '2026-12-19 04:00:00')"
            )
        )
        session.execute(
            text(
                "INSERT INTO risk_decisions (id, account_id, signal_id, verdict, reason, quantity, potential_loss, created_at) "
                "VALUES ('rdec-1', 'acct-leg', NULL, 'approved', 'ok', 10, 200.00, '2026-12-19 04:00:00')"
            )
        )
        session.execute(
            text(
                "INSERT INTO orders (id, account_id, instrument_id, signal_id, risk_decision_id, strategy_code, timeframe, side, order_type, requested_quantity, filled_quantity, status, reason, submitted_at) "
                "VALUES ('ord-1', 'acct-leg', 'inst-leg', NULL, 'rdec-1', 'sample_sma_volume', '1d', 'buy', 'market', 10, 10, 'filled', 'test', '2026-12-19 04:00:00')"
            )
        )
        session.execute(
            text(
                "INSERT INTO executions (id, order_id, quantity, price, fees, slippage, filled_at) "
                "VALUES ('exec-1', 'ord-1', 10, 100.0000, 5.00, 1.00, '2026-12-19 04:00:00')"
            )
        )
        session.execute(
            text(
                "INSERT INTO positions (id, account_id, instrument_id, strategy_code, entry_order_id, side, quantity, average_price, stop_price, status, opened_at, realized_pnl) "
                "VALUES ('pos-1', 'acct-leg', 'inst-leg', 'sample_sma_volume', 'ord-1', 'long', 10, 100.0000, 95.0000, 'open', '2026-12-19 04:00:00', 0.00)"
            )
        )
        session.execute(
            text(
                "INSERT INTO journal_entries (id, account_id, position_id, entry_order_id, exit_order_id, strategy_code, symbol, exchange, signal_time, entry_time, entry_price, exit_time, exit_price, quantity, stop_price, fees, slippage, gross_pnl, net_pnl, exit_reason, explanation, fee_schedule, data_source, created_at) "
                "VALUES ('jrn-1', 'acct-leg', 'pos-1', 'ord-1', NULL, 'sample_sma_volume', 'LQDEMO', 'SAMPLE', '2026-12-19 03:45:00', '2026-12-19 04:00:00', 100.0000, '2026-12-19 05:00:00', 105.0000, 10, 95.0000, 10.00, 2.00, 50.00, 38.00, 'manual', 'note', 'DEMO_V1', 'sample_file', '2026-12-19 05:00:00')"
            )
        )
        session.execute(
            text(
                "INSERT INTO research_runs (id, run_type, strategy_code, strategy_category, universe_mode, timeframe, created_at) "
                "VALUES ('rr-1', 'backtest', 'minervini', 'Trend', 'real_only', '1d', '2026-12-19 04:00:00')"
            )
        )
        session.execute(
            text(
                "INSERT INTO daily_risk_sessions (id, account_id, session_date, session_start_equity, session_start_cash, current_equity, peak_equity_snapshot, daily_loss_limit, initialized_at, last_calculated_at) "
                "VALUES ('drs-1', 'acct-leg', '2026-12-18', 100000.00, 90000.00, 100000.00, 100000.00, 2000.00, '2026-12-18 03:45:00', '2026-12-18 09:00:00')"
            )
        )
    engine_v6.dispose()

    # Upgrade 0006 -> 0007 head cleanly preserving all existing data as legacy_pre_0007.
    command.upgrade(cfg, "head")
    engine_v7 = make_engine(db_url)
    insp = inspect(engine_v7)
    tables = set(insp.get_table_names())
    assert {
        "calendar_registry_versions",
        "calendar_registry_state",
        "exchange_session_overrides",
        "exchange_session_windows",
        "calendar_version_overrides",
        "exchange_calendar_coverage",
        "calendar_registry_audit_logs",
    }.issubset(tables)

    factory_v7 = make_session_factory(engine_v7)
    with session_scope(factory_v7) as session:
        for model, pk in (
            (MarketDataIngestionLog, "mdl-1"),
            (RiskDecision, "rdec-1"),
            (Order, "ord-1"),
            (Execution, "exec-1"),
            (JournalEntry, "jrn-1"),
            (ResearchRun, "rr-1"),
            (DailyRiskSession, "drs-1"),
        ):
            row = session.get(model, pk)
            assert row is not None
            assert row.calendar_mode == "legacy_pre_0007"
            assert row.calendar_version_seq is None
            assert row.calendar_version_tag is None

    # verified_registry mode requires non-null version_seq and version_tag at DB CHECK level.
    with pytest.raises(IntegrityError):
        with session_scope(factory_v7) as bad_session:
            bad_session.add(
                ResearchRun(
                    id="rr-bad-prov",
                    run_type="backtest",
                    calendar_mode="verified_registry",
                    calendar_version_seq=None,
                    calendar_version_tag=None,
                )
            )
            bad_session.flush()
    engine_v7.dispose()

    # Downgrade back to 0006 removes calendar tables & triggers cleanly without destroying legacy records.
    command.downgrade(cfg, "0006_phase4g1b_daily_risk_sessions")
    engine_back = make_engine(db_url)
    with engine_back.connect() as conn:
        trig_names = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='trigger'")
        ).scalars().all()
        assert not [t for t in trig_names if t.startswith("trg_")]
        assert conn.execute(text("SELECT COUNT(*) FROM orders")).scalar_one() == 1
        assert conn.execute(text("SELECT COUNT(*) FROM daily_risk_sessions")).scalar_one() == 1
    engine_back.dispose()


def test_v1_initial_seed_honesty_and_manifest_integrity(tmp_path: Path) -> None:
    engine, factory, _url = _make_migrated_factory(tmp_path)
    try:
        cache = CalendarSnapshotCache()
        with session_scope(factory) as session:
            active_ver = get_active_calendar_version(session)
            assert active_ver.version_seq == 1
            assert active_ver.version_tag == "cal-v1-initial-unverified-seed"

            # NSE is unverified, BSE is partial, ZERO years certified complete.
            nse_cov = get_calendar_coverage(session, exchange="NSE")
            bse_cov = get_calendar_coverage(session, exchange="BSE")
            assert len(nse_cov) == 3
            assert all(c.coverage_status == "unverified" for c in nse_cov)
            assert len(bse_cov) == 4
            assert all(c.coverage_status == "partial" for c in bse_cov)

            snap = load_calendar_snapshot(session, cache=cache, verify_manifest=True)
            assert snap.version.manifest_sha256 == active_ver.manifest_sha256
            assert snap.overrides[("BSE", date(2025, 10, 21))].windows[2].open_time_ist == time(13, 45)
            assert snap.overrides[("BSE", date(2025, 10, 21))].windows[2].close_time_ist == time(14, 45)
            assert snap.overrides[("BSE", date(2024, 5, 18))].is_open is True
            assert len(
                [w for w in snap.overrides[("BSE", date(2024, 5, 18))].windows if w.window_type == SessionWindowType.NORMAL]
            ) == 2

            cal = load_versioned_exchange_calendar(session, cache=cache)
            assert cal.get_coverage_summary("NSE").max_verified_year is None
            assert cal.get_coverage_summary("BSE").max_verified_year is None

            # Real exchanges NEVER silently fall back to Mon-Fri on v1 unverified/partial seed.
            with pytest.raises(CalendarCoverageError) as nse_err:
                cal.is_trading_day("NSE", date(2026, 3, 2))
            assert nse_err.value.coverage_status == "unverified"
            with pytest.raises(CalendarCoverageError) as bse_err:
                cal.is_trading_day("BSE", date(2026, 3, 2))
            assert bse_err.value.coverage_status == "partial"

            # Explicit unverified Muhurat window raises SessionWindowUnverifiedError under strict lookup.
            muh_2026 = cal.resolve_session("BSE", date(2026, 11, 8), require_verified_windows=False)
            assert muh_2026.session_type == SessionType.UNVERIFIED_WINDOW
            with pytest.raises(SessionWindowUnverifiedError):
                cal.resolve_session("BSE", date(2026, 11, 8), require_verified_windows=True)

            # Synthetic adapter remains isolated & unaffected.
            assert SyntheticSampleCalendarAdapter().is_trading_day("SAMPLE", date(2024, 1, 22)) is True
    finally:
        engine.dispose()


def test_immutability_at_orm_core_and_raw_sql_levels(tmp_path: Path) -> None:
    engine, factory, _url = _make_migrated_factory(tmp_path)
    try:
        # 1. ORM mutation / deletion rejected before flush.
        with pytest.raises(CalendarDomainError, match="ORM UPDATE forbidden"):
            with session_scope(factory) as session:
                ver = get_active_calendar_version(session)
                ver.notes = "tamper"
                session.flush()

        with pytest.raises(CalendarDomainError, match="ORM DELETE forbidden"):
            with session_scope(factory) as session:
                state = session.get(CalendarRegistryState, 1)
                assert state is not None
                session.delete(state)
                session.flush()

        # 2. Core UPDATE and DELETE rejected by SQLite triggers across all 6 immutable tables.
        with session_scope(factory) as session:
            mutation_checks = (
                (update(CalendarRegistryVersion).where(CalendarRegistryVersion.version_seq == 1).values(notes="tamper"), "UPDATE forbidden"),
                (delete(CalendarRegistryVersion), "DELETE forbidden"),
                (update(ExchangeCalendarCoverage).values(notes="tamper"), "UPDATE forbidden"),
                (delete(ExchangeCalendarCoverage), "DELETE forbidden"),
                (update(CalendarSessionOverride).values(evidence_notes="tamper"), "UPDATE forbidden"),
                (delete(CalendarSessionOverride), "DELETE forbidden"),
                (update(CalendarSessionWindow).values(close_time_ist="15:30:00"), "UPDATE forbidden"),
                (delete(CalendarSessionWindow), "DELETE forbidden"),
                (update(CalendarVersionOverride).values(change_reason="tamper"), "UPDATE forbidden"),
                (delete(CalendarVersionOverride), "DELETE forbidden"),
                (update(CalendarRegistryAuditLog).values(actor="tamper"), "UPDATE forbidden"),
                (delete(CalendarRegistryAuditLog), "DELETE forbidden"),
                (delete(CalendarRegistryState), "DELETE forbidden"),
            )
            for stmt, expected_msg in mutation_checks:
                with pytest.raises(DatabaseError, match=expected_msg):
                    session.execute(stmt)
            session.rollback()

        # 3. Manifest tampering detection rejects snapshot load fail-closed.
        with engine.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS trg_calendar_registry_versions_no_update"))
            conn.execute(
                text(
                    "UPDATE calendar_registry_versions SET manifest_sha256 = :bad WHERE version_seq = 1"
                ),
                {"bad": "0" * 64},
            )
        with session_scope(factory) as session:
            with pytest.raises(CalendarDomainError, match="manifest SHA-256 mismatch"):
                load_calendar_snapshot(session, cache=None, verify_manifest=True)
    finally:
        engine.dispose()


def test_version_creation_correction_rollback_and_manifest_mismatch(tmp_path: Path) -> None:
    engine, factory, _url = _make_migrated_factory(tmp_path)
    try:
        cache = CalendarSnapshotCache()
        # Creating v2 with complete NSE 2024 coverage and an NSE election holiday override.
        v2 = create_calendar_version(
            factory,
            version_tag="cal-v2-nse-2024",
            coverage_records=[_complete_cov("NSE", 2024, "NSE-2024-CERT")],
            overrides=[
                SessionOverrideInput(
                    exchange="NSE",
                    session_date=date(2024, 5, 20),
                    session_type=SessionType.CLOSED_HOLIDAY,
                    is_open=False,
                    verification_status=VerificationStatus.VERIFIED,
                    circular_id="NSE/CMTR/61518",
                    verified_by="operator_test",
                    verified_at=datetime(2026, 12, 20, 8, 5, tzinfo=timezone.utc),
                )
            ],
            expected_active_version_seq=1,
            created_by="qa_operator",
            notes="Promote attested NSE 2024 fixture",
            cache=cache,
        )
        assert v2.version_seq == 2

        # Duplicate version_tag fails with CalendarConcurrencyError cleanly.
        with pytest.raises(CalendarConcurrencyError):
            create_calendar_version(
                factory,
                version_tag="cal-v2-nse-2024",
                coverage_records=[_complete_cov("NSE", 2024, "NSE-2024-CERT")],
                cache=cache,
            )

        # Publish v3 superseding 2024-05-20 and extending complete BSE 2024; v2 stays intact!
        v3 = publish_calendar_correction_version(
            factory,
            version_tag="cal-v3-bse-2024-fix",
            base_version_seq=2,
            coverage_updates=[_complete_cov("BSE", 2024, "20231212-40-CERT")],
            override_replacements=[
                SessionOverrideInput(
                    exchange="NSE",
                    session_date=date(2024, 5, 20),
                    session_type=SessionType.NORMAL,
                    is_open=True,
                    verification_status=VerificationStatus.VERIFIED,
                    windows=(
                        OverrideWindowInput(1, SessionWindowType.NORMAL, "09:15", "15:30"),
                    ),
                    circular_id="NSE-CORR",
                    change_reason="Test supersession check",
                )
            ],
            expected_active_version_seq=2,
            created_by="qa_operator",
            cache=cache,
        )
        assert v3.version_seq == 3

        with session_scope(factory) as session:
            # v2 still has closed 2024-05-20; v3 has open 2024-05-20; rollback preserves both!
            cal_v2 = load_versioned_exchange_calendar(session, version_seq=2, cache=cache)
            cal_v3 = load_versioned_exchange_calendar(session, cache=cache)
            assert cal_v2.is_trading_day("NSE", date(2024, 5, 20)) is False
            assert cal_v3.is_trading_day("NSE", date(2024, 5, 20)) is True
            assert cal_v3.get_coverage_summary("NSE").max_verified_year == 2024
            assert cal_v3.get_coverage_summary("BSE").max_verified_year == 2024

            link_v3 = session.scalar(
                text(
                    "SELECT supersedes_override_id FROM calendar_version_overrides "
                    "WHERE version_seq = 3 AND exchange = 'NSE' AND session_date = '2024-05-20'"
                )
            )
            assert link_v3 is not None

        # Audited rollback from v3 -> v2 does NOT rewrite v3; active pointer moves cleanly.
        state = activate_calendar_version(
            factory,
            target_version_seq=2,
            expected_active_version_seq=3,
            activated_by="release_manager",
            reason="Rollback correction test",
            is_rollback=True,
            cache=cache,
        )
        assert state.active_version_seq == 2

        with session_scope(factory) as session:
            assert get_active_calendar_version(session).version_seq == 2
            assert len(list_calendar_versions(session)) == 3
            cal_active = load_versioned_exchange_calendar(session, cache=cache)
            assert cal_active.get_version_identity().version_seq == 2
            assert cal_active.is_trading_day("NSE", date(2024, 5, 20)) is False
            audits = list_calendar_audit_logs(session)
            assert audits[0].action == "version_rollback"

        # Manifest validation rejects forged manifest expectation before writing.
        with pytest.raises(ValueError, match="Manifest SHA-256 mismatch"):
            create_calendar_version(
                factory,
                version_tag="bad-hash",
                coverage_records=[_complete_cov("NSE", 2025, "NSE-2025")],
                expected_manifest_sha256="f" * 64,
                cache=cache,
            )
    finally:
        engine.dispose()


def test_missing_active_version_db_unavailable_and_multiprocess_cache_safety(tmp_path: Path) -> None:
    # 1. Fresh create_schema has no seeded state -> raises RegistryNoActiveVersionError fail closed.
    empty_db = tmp_path / "empty_schema.db"
    empty_engine = make_engine(f"sqlite:///{empty_db.as_posix()}")
    create_schema(empty_engine)
    empty_factory = make_session_factory(empty_engine)
    with session_scope(empty_factory) as session:
        with pytest.raises(RegistryNoActiveVersionError):
            get_active_calendar_version(session)
        with pytest.raises(RegistryNoActiveVersionError):
            load_versioned_exchange_calendar(session)
    empty_engine.dispose()

    # 2. Simulate two separate worker processes (independent Engines + independent Caches) sharing one DB.
    shared_db = tmp_path / "shared_multi.db"
    shared_url = f"sqlite:///{shared_db.as_posix()}"
    command.upgrade(_alembic_config(shared_url), "head")

    eng_proc_a = make_engine(shared_url)
    eng_proc_b = make_engine(shared_url)
    fac_proc_a = make_session_factory(eng_proc_a)
    fac_proc_b = make_session_factory(eng_proc_b)
    cache_proc_a = CalendarSnapshotCache()
    cache_proc_b = CalendarSnapshotCache()

    try:
        # Both processes must derive identical db_identity_key for the same file DB.
        assert db_identity_key(eng_proc_a) == db_identity_key(eng_proc_b)

        with session_scope(fac_proc_b) as sess_b:
            cal_b1 = load_versioned_exchange_calendar(sess_b, cache=cache_proc_b)
            assert cal_b1.get_version_identity().version_seq == 1

        # Process A creates & activates v2.
        create_calendar_version(
            fac_proc_a,
            version_tag="cal-v2-proc-a",
            coverage_records=[_complete_cov("BSE", 2024, "20231212-40-PROC")],
            expected_active_version_seq=1,
            cache=cache_proc_a,
        )

        # Without manual invalidation of Process B's cache, Process B checks DB active version (TTL=0)
        # and immediately sees version_seq=2 cleanly!
        with session_scope(fac_proc_b) as sess_b:
            cal_b2 = load_versioned_exchange_calendar(sess_b, cache=cache_proc_b)
            assert cal_b2.get_version_identity().version_seq == 2
            assert cal_b2.is_trading_day("BSE", date(2024, 5, 21)) is True

        # Separate DB file gets distinct db_identity_key and cannot read Process B's cache entry.
        other_db = tmp_path / "other.db"
        other_engine = make_engine(f"sqlite:///{other_db.as_posix()}")
        assert db_identity_key(other_engine) != db_identity_key(eng_proc_b)
        other_engine.dispose()

        # Explicit cache invalidation clears cache cleanly.
        removed = invalidate_calendar_cache(bind_or_session=eng_proc_b, cache=cache_proc_b)
        assert removed == 2
        assert cache_proc_b.size() == 0

        # 3. Database unavailable error (dropped state table) raises RegistryUnavailableError instead of using stale cache.
        with eng_proc_b.begin() as conn:
            conn.execute(text("DROP TRIGGER IF EXISTS trg_calendar_registry_state_no_delete"))
            conn.execute(text("DROP TABLE calendar_registry_state"))
        with session_scope(fac_proc_b) as sess_b:
            with pytest.raises(RegistryUnavailableError):
                load_versioned_exchange_calendar(sess_b, cache=cache_proc_b)
    finally:
        eng_proc_a.dispose()
        eng_proc_b.dispose()


def test_concurrent_version_creation_and_activation_sqlite_begin_immediate(tmp_path: Path) -> None:
    engine, factory, db_url = _make_migrated_factory(tmp_path, "concurrent.db")
    try:
        # Prepare two independent thread-safe session factories on the same SQLite DB.
        eng1 = make_engine(db_url)
        eng2 = make_engine(db_url)
        fac1 = make_session_factory(eng1)
        fac2 = make_session_factory(eng2)

        def _worker_cas(fac, tag: str):
            return create_calendar_version(
                fac,
                version_tag=tag,
                coverage_records=[_complete_cov("BSE", 2024, f"CIR-{tag}")],
                expected_active_version_seq=1,
                cache=None,
            ).version_seq

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(_worker_cas, fac1, "cas-race-a")
            f2 = pool.submit(_worker_cas, fac2, "cas-race-b")
            results = []
            errors = []
            for fut in (f1, f2):
                try:
                    results.append(fut.result())
                except Exception as exc:
                    errors.append(exc)

        assert results == [2]
        assert len(errors) == 1
        assert isinstance(errors[0], CalendarConcurrencyError)

        # Without conflicting CAS expectations, BEGIN IMMEDIATE serializes monotonic version sequences 3 & 4 cleanly.
        def _worker_append(fac, tag: str):
            return create_calendar_version(
                fac,
                version_tag=tag,
                coverage_records=[_complete_cov("NSE", 2024, f"CIR-{tag}")],
                activate=False,
                cache=None,
            ).version_seq

        with ThreadPoolExecutor(max_workers=2) as pool:
            seqs = sorted(
                [
                    pool.submit(_worker_append, fac1, "serial-a").result(),
                    pool.submit(_worker_append, fac2, "serial-b").result(),
                ]
            )
        assert seqs == [3, 4]

        # Concurrent active-version switches using CAS expect active == 2 -> exactly one wins, one gets CalendarConcurrencyError.
        def _worker_activate(fac, target_seq: int):
            return activate_calendar_version(
                fac,
                target_version_seq=target_seq,
                expected_active_version_seq=2,
                cache=None,
            ).active_version_seq

        with ThreadPoolExecutor(max_workers=2) as pool:
            fa = pool.submit(_worker_activate, fac1, 3)
            fb = pool.submit(_worker_activate, fac2, 4)
            act_ok = []
            act_err = []
            for fut in (fa, fb):
                try:
                    act_ok.append(fut.result())
                except Exception as exc:
                    act_err.append(exc)
        assert len(act_ok) == 1 and act_ok[0] in {3, 4}
        assert len(act_err) == 1 and isinstance(act_err[0], CalendarConcurrencyError)

        eng1.dispose()
        eng2.dispose()
    finally:
        engine.dispose()


def test_postgresql_trigger_ddl_generation_contract() -> None:
    """Verify PostgreSQL trigger DDL helper emits valid PL/pgSQL + TRUNCATE guards (without live PG server)."""
    recorded_sql: list[str] = []

    class _FakeDialect:
        name = "postgresql"

    class _FakeEngine:
        dialect = _FakeDialect()

        def execute(self, stmt) -> None:
            recorded_sql.append(str(stmt))

        @contextmanager
        def begin(self):
            yield self

    install_calendar_immutability_triggers(_FakeEngine())  # type: ignore[arg-type]
    joined = "\n".join(recorded_sql)
    assert "CREATE OR REPLACE FUNCTION fn_reject_calendar_registry_mutation()" in joined
    for table in IMMUTABLE_CALENDAR_TABLES:
        assert f"BEFORE UPDATE OR DELETE ON {table}" in joined
        assert f"BEFORE TRUNCATE ON {table}" in joined
    assert "BEFORE DELETE ON calendar_registry_state" in joined

    recorded_sql.clear()
    drop_calendar_immutability_triggers(_FakeEngine())  # type: ignore[arg-type]
    dropped = "\n".join(recorded_sql)
    for table in IMMUTABLE_CALENDAR_TABLES:
        assert f"DROP TRIGGER IF EXISTS trg_{table}_immutable" in dropped
        assert f"DROP TRIGGER IF EXISTS trg_{table}_no_truncate" in dropped
    assert "DROP FUNCTION IF EXISTS fn_reject_calendar_registry_mutation()" in dropped


def test_v1_seeded_unverified_window_fail_closed_across_all_entry_points(tmp_path: Path) -> None:
    """Verify seeded v1 BSE 2024-11-01 and 2026-11-08 fail closed in a disposable migrated DB."""
    from app.market_data.bars import Bar
    from app.services.market_data import validate_series_calendar

    engine, factory, _ = _make_migrated_factory(tmp_path, "aud_maj_01_v1_seed.db")
    try:
        with session_scope(factory) as session:
            assert get_active_calendar_version(session).version_seq == 1
            cal1 = load_versioned_exchange_calendar(session)

            # Explicit inspection mode remains functional and preserves PARTIAL coverage.
            for dt in (date(2024, 11, 1), date(2026, 11, 8)):
                sess = cal1.resolve_session("BSE", dt, require_verified_windows=False)
                assert sess.session_type == SessionType.UNVERIFIED_WINDOW
                assert sess.coverage_status == CoverageStatus.PARTIAL
                assert sess.is_unverified_window is True

                range_insp = cal1.resolve_session_range(
                    "BSE", dt, dt, require_verified_windows=False
                )
                assert range_insp.coverage_status == CoverageStatus.PARTIAL
                assert "unverified_session_windows_in_range" in range_insp.warnings
                assert "incomplete_calendar_coverage:partial" in range_insp.warnings

                # Operational queries fail closed uniformly.
                for tf in ("1d", "1w", "5m"):
                    ts = f"{dt.isoformat()}T09:15:00+05:30" if tf in {"1d", "1w"} else f"{dt.isoformat()}T18:15:00+05:30"
                    with pytest.raises(SessionWindowUnverifiedError):
                        cal1.is_timestamp_in_session("BSE", ts, timeframe=tf)
                    with pytest.raises(SessionWindowUnverifiedError):
                        is_indian_session_time(ts, exchange="BSE", timeframe=tf, calendar=cal1)

                with pytest.raises(SessionWindowUnverifiedError):
                    cal1.resolve_session_range("BSE", dt, dt)
                with pytest.raises(SessionWindowUnverifiedError):
                    cal1.missing_trading_sessions("BSE", [], start_date=dt, end_date=dt)
                with pytest.raises(SessionWindowUnverifiedError):
                    missing_exchange_sessions(
                        [f"{dt.isoformat()}T09:15:00+05:30"],
                        exchange="BSE",
                        timeframe="1d",
                        calendar=cal1,
                    )
                with pytest.raises(SessionWindowUnverifiedError):
                    missing_exchange_sessions(
                        [f"{dt.isoformat()}T09:15:00+05:30", f"{dt.isoformat()}T15:00:00+05:30"],
                        exchange="BSE",
                        timeframe="1d",
                        calendar=cal1,
                    )

                bar = Bar(
                    symbol="SENSEX",
                    exchange="BSE",
                    timeframe="1d",
                    bar_time=f"{dt.isoformat()}T09:15:00+05:30",
                    open=Decimal("79000"),
                    high=Decimal("79500"),
                    low=Decimal("78900"),
                    close=Decimal("79200"),
                    volume=100,
                    source="csv",
                    quality_status="ok",
                )
                with pytest.raises(SessionWindowUnverifiedError):
                    validate_series_calendar(session, [bar], exchange="BSE", timeframe="1d")

            # Empty bar_times fails closed on seeded v1 (NSE unverified, BSE partial) and respects isolation
            sample_cal = SyntheticSampleCalendarAdapter()
            unseeded = create_fail_closed_unverified_calendar()
            for tf in ("1d", "5m"):
                with pytest.raises(CalendarCoverageError) as nse_empty_err:
                    missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=cal1)
                assert nse_empty_err.value.coverage_status == "unverified"
                with pytest.raises(CalendarCoverageError) as bse_empty_err:
                    missing_exchange_sessions([], exchange="BSE", timeframe=tf, calendar=cal1)
                assert bse_empty_err.value.coverage_status == "partial"
                with pytest.raises(RegistryNoActiveVersionError):
                    missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=unseeded)
                with pytest.raises(SyntheticCalendarIsolationError):
                    missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=sample_cal)
                with pytest.raises(SyntheticCalendarIsolationError):
                    missing_exchange_sessions([], exchange="SAMPLE", timeframe=tf, calendar=cal1)
                with pytest.raises(SyntheticCalendarIsolationError):
                    missing_exchange_sessions([], exchange="SAMPLE", timeframe=tf, calendar=unseeded)
                assert missing_exchange_sessions([], exchange="SAMPLE", timeframe=tf, calendar=sample_cal) == []
    finally:
        engine.dispose()
