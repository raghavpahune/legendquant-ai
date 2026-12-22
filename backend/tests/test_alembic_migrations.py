"""Automated Alembic migration tests for fresh and populated existing SQLite databases."""

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import inspect, text

from app.database.session import make_engine, make_session_factory
from app.models.tables import Account, Candle, Instrument, JournalEntry, Position

REPO_ROOT = Path(__file__).resolve().parents[2]


def _alembic_config(db_url: str) -> Config:
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    return cfg


def test_alembic_upgrade_and_downgrade_on_fresh_database(tmp_path: Path) -> None:
    db_path = tmp_path / "fresh_mig.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    cfg = _alembic_config(db_url)

    command.upgrade(cfg, "head")
    engine = make_engine(db_url)
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {
        "accounts",
        "audit_logs",
        "calendar_registry_audit_logs",
        "calendar_registry_state",
        "calendar_registry_versions",
        "calendar_version_overrides",
        "exchange_calendar_coverage",
        "exchange_session_overrides",
        "exchange_session_windows",
        "candles",
        "executions",
        "instruments",
        "instrument_symbol_mappings",
        "journal_entries",
        "market_data_ingestion_logs",
        "corporate_actions",
        "daily_risk_position_baselines",
        "daily_risk_sessions",
        "research_runs",
        "orders",
        "positions",
        "position_corporate_actions",
        "risk_decisions",
        "risk_limits",
        "signals",
        "strategy_definitions",
        "alembic_version",
    }.issubset(tables)

    inst_cols = {col["name"] for col in inspector.get_columns("instruments")}
    assert {"sector", "isin", "lot_size", "market_cap"}.issubset(inst_cols)
    acct_cols = {col["name"] for col in inspector.get_columns("accounts")}
    assert {"account_type", "peak_equity", "updated_at"}.issubset(acct_cols)
    order_cols = {col["name"] for col in inspector.get_columns("orders")}
    assert {
        "stop_price",
        "strategy_code",
        "timeframe",
        "signal_time",
        "idempotency_key",
        "calendar_version_seq",
        "calendar_version_tag",
        "calendar_mode",
    }.issubset(order_cols)
    pos_cols = {col["name"] for col in inspector.get_columns("positions")}
    assert {
        "original_quantity",
        "original_average_price",
        "original_stop_price",
        "original_target_price",
        "fractional_entitlement",
    }.issubset(pos_cols)
    engine.dispose()

    command.downgrade(cfg, "0006_phase4g1b_daily_risk_sessions")
    engine_v6 = make_engine(db_url)
    v6_insp = inspect(engine_v6)
    v6_tables = set(v6_insp.get_table_names())
    assert "calendar_registry_versions" not in v6_tables
    assert "exchange_session_overrides" not in v6_tables
    assert "calendar_version_seq" not in {c["name"] for c in v6_insp.get_columns("orders")}
    engine_v6.dispose()

    command.downgrade(cfg, "0005_phase4g1a_corporate_actions")
    engine_v5 = make_engine(db_url)
    v5_tables = set(inspect(engine_v5).get_table_names())
    assert "daily_risk_sessions" not in v5_tables
    assert "daily_risk_position_baselines" not in v5_tables
    engine_v5.dispose()

    command.downgrade(cfg, "0004_phase4f_research_engine")
    engine_v4 = make_engine(db_url)
    v4_insp = inspect(engine_v4)
    assert "position_corporate_actions" not in set(v4_insp.get_table_names())
    assert "fractional_entitlement" not in {col["name"] for col in v4_insp.get_columns("positions")}
    engine_v4.dispose()

    command.downgrade(cfg, "0003_phase4d_market_data_providers")
    engine_v3 = make_engine(db_url)
    v3_insp = inspect(engine_v3)
    assert "research_runs" not in set(v3_insp.get_table_names())
    assert "market_cap" not in {col["name"] for col in v3_insp.get_columns("instruments")}
    engine_v3.dispose()

    command.downgrade(cfg, "0002_phase2_financial_types_and_constraints")
    engine_v2 = make_engine(db_url)
    v2_tables = set(inspect(engine_v2).get_table_names())
    assert "instrument_symbol_mappings" not in v2_tables
    assert "corporate_actions" not in v2_tables
    assert "market_data_ingestion_logs" not in v2_tables
    engine_v2.dispose()

    command.downgrade(cfg, "0001_initial_schema")
    engine_v1 = make_engine(db_url)
    v1_acct_cols = {col["name"] for col in inspect(engine_v1).get_columns("accounts")}
    assert "peak_equity" not in v1_acct_cols
    engine_v1.dispose()

    command.downgrade(cfg, "base")
    engine_empty = make_engine(db_url)
    assert set(inspect(engine_empty).get_table_names()) == {"alembic_version"}
    engine_empty.dispose()

    command.upgrade(cfg, "head")


def test_alembic_upgrade_preserves_existing_0001_records_without_deletion(tmp_path: Path) -> None:
    db_path = tmp_path / "existing_0001.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    cfg = _alembic_config(db_url)

    # Start at Phase 1 schema (0001) and insert legacy string-encoded records
    command.upgrade(cfg, "0001_initial_schema")
    engine_v1 = make_engine(db_url)
    with engine_v1.begin() as conn:
        conn.execute(
            text(
                "INSERT INTO instruments (id, symbol, exchange, name, currency, is_sample, created_at) "
                "VALUES ('inst-1', 'LQDEMO', 'SAMPLE', 'LQ Demo', 'INR', 1, '2024-01-01 03:45:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO candles (id, instrument_id, timeframe, bar_time, open, high, low, close, volume, source, quality_status, ingested_at) "
                "VALUES ('cand-1', 'inst-1', '1d', '2024-01-22T09:15:00+05:30', '100', '110.50', '99.50', '110', 20000, 'sample_file', 'ok', '2024-01-22 04:00:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO accounts (id, name, currency, initial_cash, cash, is_paper, created_at) "
                "VALUES ('acct-1', 'legacy_paper', 'INR', '1000000', '989260.67', 1, '2024-01-01 03:45:00')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO positions (id, account_id, instrument_id, strategy_code, side, quantity, average_price, stop_price, status, opened_at, closed_at, realized_pnl) "
                "VALUES ('pos-1', 'acct-1', 'inst-1', 'sample_sma_volume', 'long', 0, '110.0550', '107.8539', 'closed', '2024-01-23T09:15:00+05:30', '2024-02-02T09:15:00+05:30', '-10739.33')"
            )
        )
        conn.execute(
            text(
                "INSERT INTO journal_entries (id, account_id, position_id, strategy_code, symbol, exchange, signal_time, entry_time, entry_price, exit_time, exit_price, quantity, stop_price, fees, slippage, gross_pnl, net_pnl, exit_reason, explanation, fee_schedule, model_version, data_source, created_at) "
                "VALUES ('jrn-1', 'acct-1', 'pos-1', 'sample_sma_volume', 'LQDEMO', 'SAMPLE', '2024-01-22T09:15:00+05:30', '2024-01-23T09:15:00+05:30', '110.0550', '2024-02-02T09:15:00+05:30', '107.8000', 4543, '107.8539', '494.86', '494.74', '-10244.47', '-10739.33', 'stop', 'legacy trade', 'DEMO_V1', NULL, 'sample_file', '2024-02-02 04:00:00')"
            )
        )
    engine_v1.dispose()

    # Upgrade existing database to 0002 -> all rows must survive with Numeric Decimal & UTC datetime!
    command.upgrade(cfg, "head")
    engine_v2 = make_engine(db_url)
    factory_v2 = make_session_factory(engine_v2)
    try:
        with factory_v2() as session:
            inst = session.get(Instrument, "inst-1")
            candle = session.get(Candle, "cand-1")
            acct = session.get(Account, "acct-1")
            pos = session.get(Position, "pos-1")
            journal = session.get(JournalEntry, "jrn-1")

            assert inst is not None and inst.provenance == "synthetic_sample"
            assert inst.lot_size == 1
            assert candle is not None
            assert candle.open == Decimal("100.0000")
            assert candle.close == Decimal("110.0000")
            assert candle.bar_time == datetime(2024, 1, 22, 3, 45, tzinfo=timezone.utc)

            assert acct is not None
            assert acct.cash == Decimal("989260.67")
            assert acct.peak_equity == Decimal("1000000.00")
            assert acct.account_type == "user_paper"

            assert pos is not None
            assert pos.fractional_entitlement == Decimal("0.000000")
            assert pos.original_quantity is None

            assert journal is not None
            assert journal.net_pnl == Decimal("-10739.33")
            assert journal.exit_time == datetime(2024, 2, 2, 3, 45, tzinfo=timezone.utc)
    finally:
        engine_v2.dispose()
