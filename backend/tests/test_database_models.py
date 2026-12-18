"""Database model constraints, precision, FK enforcement, and UTC timestamp tests."""

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError

from app.database.session import create_schema, make_engine, make_session_factory, session_scope
from app.models.tables import Account, Candle, Instrument, Order, RiskLimit, Signal, StrategyDefinition


@pytest.fixture
def file_session_factory(tmp_path: Path):
    db_path = tmp_path / "models_test.db"
    url = f"sqlite:///{db_path.as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    yield make_session_factory(engine), url
    engine.dispose()


def test_schema_creates_all_twelve_tables(file_session_factory) -> None:
    factory, _url = file_session_factory
    with factory() as session:
        rows = session.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' ORDER BY name")
        ).scalars().all()
    expected = {
        "accounts",
        "audit_logs",
        "candles",
        "executions",
        "instruments",
        "journal_entries",
        "orders",
        "positions",
        "risk_decisions",
        "risk_limits",
        "signals",
        "strategy_definitions",
    }
    assert expected.issubset(set(rows))


def test_paper_only_account_constraint_blocks_live_account_at_db_level(file_session_factory) -> None:
    factory, _url = file_session_factory
    with pytest.raises(IntegrityError):
        with session_scope(factory) as session:
            session.add(
                Account(
                    name="illegal_live",
                    account_type="user_paper",
                    currency="INR",
                    initial_cash=Decimal("100000.00"),
                    cash=Decimal("100000.00"),
                    peak_equity=Decimal("100000.00"),
                    is_paper=0,
                )
            )


def test_foreign_key_constraints_are_enforced_in_sqlite(file_session_factory) -> None:
    factory, _url = file_session_factory
    with pytest.raises(IntegrityError):
        with session_scope(factory) as session:
            session.add(
                Order(
                    account_id="nonexistent-account",
                    instrument_id="nonexistent-instrument",
                    signal_id=None,
                    risk_decision_id=None,
                    strategy_code="sample_sma_volume",
                    timeframe="1d",
                    side="sell",
                    order_type="market",
                    requested_quantity=10,
                    filled_quantity=0,
                    status="pending",
                    reason="fk check",
                )
            )


def test_decimal_precision_and_utc_timestamps_persist_across_engine_restart(tmp_path: Path) -> None:
    db_path = tmp_path / "restart_precision.db"
    url = f"sqlite:///{db_path.as_posix()}"

    engine1 = make_engine(url)
    create_schema(engine1)
    factory1 = make_session_factory(engine1)

    with session_scope(factory1) as session:
        inst = Instrument(
            symbol="LQDEMO",
            exchange="SAMPLE",
            name="LQDemo",
            currency="INR",
            is_sample=1,
            provenance="synthetic_sample",
        )
        session.add(inst)
        session.flush()
        inst_id = inst.id

        session.add(
            Candle(
                instrument_id=inst_id,
                timeframe="1d",
                bar_time="2024-01-22T09:15:00+05:30",  # type: ignore[arg-type]
                open=Decimal("110.1234"),
                high=Decimal("112.5678"),
                low=Decimal("109.0001"),
                close=Decimal("110.0550"),
                volume=20000,
                source="sample_file",
                quality_status="ok",
            )
        )
        acct = Account(
            name="precision_acct",
            account_type="user_paper",
            currency="INR",
            initial_cash=Decimal("1000000.00"),
            cash=Decimal("989260.67"),
            peak_equity=Decimal("1000000.00"),
            is_paper=1,
        )
        session.add(acct)
        session.flush()
        session.add(
            RiskLimit(
                account_id=acct.id,
                risk_fraction=Decimal("0.010000"),
                stop_fraction=Decimal("0.020000"),
                max_daily_loss_fraction=Decimal("0.020000"),
                max_drawdown_fraction=Decimal("0.100000"),
                max_open_positions=3,
                max_orders_per_run=10,
                kill_switch=0,
            )
        )
    engine1.dispose()

    # Simulate application restart with a fresh SQLAlchemy engine
    engine2 = make_engine(url)
    factory2 = make_session_factory(engine2)
    try:
        with factory2() as session:
            candle = session.query(Candle).one()
            acct_read = session.query(Account).one()
            limit_read = session.query(RiskLimit).one()

            assert isinstance(candle.open, Decimal)
            assert candle.open == Decimal("110.1234")
            assert candle.high == Decimal("112.5678")
            assert candle.close == Decimal("110.0550")
            assert candle.bar_time.tzinfo == timezone.utc
            # 09:15 IST == 03:45 UTC
            assert candle.bar_time == datetime(2024, 1, 22, 3, 45, tzinfo=timezone.utc)

            assert isinstance(acct_read.cash, Decimal)
            assert acct_read.cash == Decimal("989260.67")
            assert isinstance(limit_read.risk_fraction, Decimal)
            assert limit_read.risk_fraction == Decimal("0.010000")
    finally:
        engine2.dispose()


def test_db_rejects_duplicate_signal_across_timezone_representations(file_session_factory) -> None:
    factory, _url = file_session_factory
    with session_scope(factory) as session:
        inst = Instrument(
            symbol="LQDEMO",
            exchange="SAMPLE",
            name="LQDemo",
            currency="INR",
            is_sample=1,
            provenance="synthetic_sample",
        )
        strat = StrategyDefinition(
            code="sample_sma_volume",
            name="Sample SMA",
            category="experimental",
            origin="internal",
            status="experimental",
            summary="test",
        )
        session.add_all([inst, strat])
        session.flush()
        inst_id = inst.id
        strat_id = strat.id

        session.add(
            Signal(
                strategy_id=strat_id,
                instrument_id=inst_id,
                timeframe="1d",
                bar_time="2024-01-22T09:15:00+05:30",  # type: ignore[arg-type]
                direction="buy",
                explanation="first",
            )
        )

    with pytest.raises(IntegrityError):
        with session_scope(factory) as session:
            session.add(
                Signal(
                    strategy_id=strat_id,
                    instrument_id=inst_id,
                    timeframe="1d",
                    bar_time="2024-01-22T03:45:00+00:00",  # type: ignore[arg-type]
                    direction="buy",
                    explanation="duplicate instant",
                )
            )


def test_db_order_constraints_require_positive_qty_and_valid_buy_decision(file_session_factory) -> None:
    factory, _url = file_session_factory
    with session_scope(factory) as session:
        inst = Instrument(symbol="LQDEMO", exchange="SAMPLE", name="Demo", provenance="synthetic_sample")
        acct = Account(
            name="order_check",
            account_type="user_paper",
            initial_cash=Decimal("100000.00"),
            cash=Decimal("100000.00"),
            peak_equity=Decimal("100000.00"),
            is_paper=1,
        )
        session.add_all([inst, acct])
        session.flush()
        inst_id = inst.id
        acct_id = acct.id

    with pytest.raises(IntegrityError):
        with session_scope(factory) as session:
            session.add(
                Order(
                    account_id=acct_id,
                    instrument_id=inst_id,
                    risk_decision_id=None,  # buy without risk decision must fail
                    strategy_code="sample_sma_volume",
                    timeframe="1d",
                    side="buy",
                    order_type="market",
                    requested_quantity=10,
                    filled_quantity=0,
                    status="pending",
                    reason="missing risk decision",
                )
            )

    with pytest.raises(IntegrityError):
        with session_scope(factory) as session:
            session.add(
                Order(
                    account_id=acct_id,
                    instrument_id=inst_id,
                    risk_decision_id=None,
                    strategy_code="sample_sma_volume",
                    timeframe="1d",
                    side="sell",
                    order_type="market",
                    requested_quantity=0,  # zero quantity must fail
                    filled_quantity=0,
                    status="pending",
                    reason="zero qty",
                )
            )
