"""Integration tests for persistence services, transactions, and multi-account isolation."""

from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import select

from app.database.session import create_schema, make_engine, make_session_factory, session_scope
from app.market_data.sample import load_sample_bars
from app.models.tables import (
    Account,
    AuditLog,
    Candle,
    Execution,
    JournalEntry,
    Order,
    Position,
    RiskDecision,
    Signal,
)
from app.risk.engine import RiskLimits
from app.services import (
    DEMO_ACCOUNT_NAME,
    DemoAccountProtectionError,
    DuplicateOrderError,
    DuplicateSignalError,
    LiveAccountForbiddenError,
    ProvenanceMismatchError,
    close_or_reduce_position,
    create_order,
    create_paper_account,
    debit_for_buy,
    ensure_sample_strategy,
    get_or_create_demo_account,
    get_or_create_instrument,
    get_portfolio_summary,
    ingest_bars,
    list_audit_logs,
    list_journal_entries,
    load_candles_as_bars,
    open_position,
    record_execution,
    record_risk_decision,
    record_signal,
    reset_demo_account,
    run_paper_trading_workflow,
    update_risk_limits,
)
from tests.conftest import make_bar


@pytest.fixture
def db_factory(tmp_path: Path):
    db_path = tmp_path / "services_test.db"
    url = f"sqlite:///{db_path.as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    yield make_session_factory(engine), url
    engine.dispose()


def test_account_creation_blocks_live_accounts_and_updates_risk_limit_timestamp(db_factory) -> None:
    factory, _url = db_factory
    with session_scope(factory) as session:
        with pytest.raises(LiveAccountForbiddenError):
            create_paper_account(
                session,
                name="forbidden_live",
                initial_cash=Decimal("100000"),
                is_paper=0,
            )

        acct, limit_row = create_paper_account(
            session,
            name="paper_one",
            initial_cash=Decimal("500000"),
        )
        first_updated = limit_row.updated_at
        new_limits = RiskLimits(
            risk_fraction=Decimal("0.01"),
            stop_fraction=Decimal("0.03"),
            max_daily_loss_fraction=Decimal("0.02"),
            max_drawdown_fraction=Decimal("0.10"),
            max_open_positions=2,
            max_orders_per_run=5,
            kill_switch=True,
        )
        updated = update_risk_limits(session, account_id=acct.id, limits=new_limits)
        assert updated.kill_switch == 1
        assert updated.stop_fraction == Decimal("0.030000")
        assert updated.updated_at >= first_updated


def test_instrument_provenance_cannot_mix_synthetic_and_real_data(db_factory) -> None:
    factory, _url = db_factory
    with session_scope(factory) as session:
        get_or_create_instrument(
            session,
            symbol="LQDEMO",
            exchange="SAMPLE",
            is_sample=True,
            provenance="synthetic_sample",
        )
        with pytest.raises(ProvenanceMismatchError):
            get_or_create_instrument(
                session,
                symbol="LQDEMO",
                exchange="SAMPLE",
                is_sample=False,
                provenance="broker_feed",
            )


def test_candle_signal_order_execution_position_lifecycle(db_factory, sample_csv_path: Path) -> None:
    factory, _url = db_factory
    bars = load_sample_bars(sample_csv_path)

    with session_scope(factory) as session:
        inst, created_candles = ingest_bars(session, bars)
        assert len(created_candles) == 26
        # Re-ingesting is idempotent
        _inst2, created_again = ingest_bars(session, bars)
        assert created_again == []

        loaded = load_candles_as_bars(session, instrument=inst, timeframe="1d", source="sample_file")
        assert len(loaded) == 26

        strat = ensure_sample_strategy(session)
        acct, _ = create_paper_account(session, name="lifecycle_user", initial_cash=Decimal("1000000"))

        sig, was_new = record_signal(
            session,
            strategy_id=strat.id,
            instrument_id=inst.id,
            timeframe="1d",
            bar_time="2024-01-22T09:15:00+05:30",
            direction="buy",
            explanation="SMA cross",
        )
        assert was_new is True
        with pytest.raises(DuplicateSignalError):
            record_signal(
                session,
                strategy_id=strat.id,
                instrument_id=inst.id,
                timeframe="1d",
                bar_time="2024-01-22T03:45:00+00:00",
                direction="buy",
                explanation="dup",
            )

        dec = record_risk_decision(
            session,
            account_id=acct.id,
            signal_id=sig.id,
            verdict="approved",
            reason="approved",
            quantity=100,
            potential_loss=Decimal("220.00"),
        )
        buy_order = create_order(
            session,
            account_id=acct.id,
            instrument_id=inst.id,
            signal_id=sig.id,
            risk_decision_id=dec.id,
            strategy_code=strat.code,
            timeframe="1d",
            signal_time=sig.bar_time,
            side="buy",
            order_type="market_cap",
            requested_quantity=100,
            limit_price=Decimal("110.0550"),
            idempotency_key="k-buy-1",
        )
        with pytest.raises(DuplicateOrderError):
            create_order(
                session,
                account_id=acct.id,
                instrument_id=inst.id,
                signal_id=sig.id,
                risk_decision_id=dec.id,
                strategy_code=strat.code,
                timeframe="1d",
                signal_time=sig.bar_time,
                side="buy",
                order_type="market_cap",
                requested_quantity=100,
                idempotency_key="k-buy-1",
            )

        record_execution(
            session,
            order=buy_order,
            quantity=100,
            fill_price=Decimal("110.0000"),
            fees=Decimal("5.50"),
            slippage=Decimal("0.00"),
            filled_at="2024-01-23T09:15:00+05:30",
        )
        assert buy_order.status == "filled"
        assert buy_order.filled_quantity == 100

        debit_for_buy(session, acct, notional=Decimal("11000.00"), fee=Decimal("5.50"))
        pos = open_position(
            session,
            account_id=acct.id,
            instrument_id=inst.id,
            strategy_code=strat.code,
            entry_order=buy_order,
            quantity=100,
            average_price=Decimal("110.0000"),
            stop_price=Decimal("107.8000"),
            opened_at="2024-01-23T09:15:00+05:30",
        )
        assert pos.status == "open"
        assert pos.entry_order_id == buy_order.id

        summary_open = get_portfolio_summary(
            session, account_id=acct.id, mark_prices={inst.id: Decimal("112.0000")}
        )
        assert summary_open.open_positions_count == 1
        assert summary_open.unrealized_pnl == Decimal("200.00")

        sell_order = create_order(
            session,
            account_id=acct.id,
            instrument_id=inst.id,
            signal_id=sig.id,
            risk_decision_id=None,
            strategy_code=strat.code,
            timeframe="1d",
            signal_time=sig.bar_time,
            side="sell",
            order_type="stop",
            requested_quantity=100,
            stop_price=Decimal("107.8000"),
            idempotency_key="k-sell-1",
        )
        record_execution(
            session,
            order=sell_order,
            quantity=100,
            fill_price=Decimal("107.8000"),
            fees=Decimal("5.39"),
            slippage=Decimal("0.00"),
            filled_at="2024-02-02T09:15:00+05:30",
        )
        close_or_reduce_position(
            session,
            position=pos,
            exit_order=sell_order,
            exit_quantity=100,
            net_realized_pnl=Decimal("-230.89"),
            closed_at="2024-02-02T09:15:00+05:30",
        )
        assert pos.status == "closed"
        assert pos.quantity == 0
        assert pos.exit_order_id == sell_order.id
        assert pos.closed_at == datetime(2024, 2, 2, 3, 45, tzinfo=timezone.utc)


def test_end_to_end_workflow_persists_isolates_accounts_and_protects_demo_resets(
    tmp_path: Path, sample_csv_path: Path
) -> None:
    db_path = tmp_path / "e2e_workflow.db"
    url = f"sqlite:///{db_path.as_posix()}"
    engine1 = make_engine(url)
    create_schema(engine1)
    factory1 = make_session_factory(engine1)

    bars = load_sample_bars(sample_csv_path)

    # 1) Run workflow on default synthetic demo account
    summary_demo_1 = run_paper_trading_workflow(factory1, bars)
    assert summary_demo_1.account_name == DEMO_ACCOUNT_NAME
    assert summary_demo_1.candles_ingested == 26
    assert summary_demo_1.signals_created == 1
    assert summary_demo_1.risk_decisions_created == 1
    assert summary_demo_1.orders_created == 2
    assert summary_demo_1.executions_created == 2
    assert summary_demo_1.journal_entries_created == 1
    assert summary_demo_1.ending_cash == Decimal("989260.67")
    assert summary_demo_1.realized_pnl == Decimal("-10739.33")

    # 2) Routine re-run on demo account must be idempotent & never delete historical journal
    summary_demo_2 = run_paper_trading_workflow(factory1, bars)
    assert summary_demo_2.candles_ingested == 0
    assert summary_demo_2.orders_created == 0
    assert summary_demo_2.journal_entries_created == 0
    assert summary_demo_2.skipped_duplicate_signals == 1
    assert summary_demo_2.ending_cash == Decimal("989260.67")

    # 3) Create an isolated user paper account and run the exact same sample bars
    with session_scope(factory1) as session:
        user_acct, _ = create_paper_account(
            session, name="user_alpha", initial_cash=Decimal("2000000.00")
        )
        user_acct_id = user_acct.id
        demo_acct, _ = get_or_create_demo_account(session)
        demo_acct_id = demo_acct.id

    summary_user = run_paper_trading_workflow(factory1, bars, account_name="user_alpha")
    assert summary_user.account_id == user_acct_id
    assert summary_user.journal_entries_created == 1
    assert summary_user.orders_created == 2
    assert summary_user.ending_cash < Decimal("2000000.00")

    # 4) Demo reset requires confirmation and CANNOT target user accounts; audit logs remain preserved
    with session_scope(factory1) as session:
        with pytest.raises(DemoAccountProtectionError):
            reset_demo_account(session, account_id=demo_acct_id, confirm_reset=False)
        with pytest.raises(DemoAccountProtectionError):
            reset_demo_account(session, account_id=user_acct_id, confirm_reset=True)

        reset_demo_account(session, account_id=demo_acct_id, confirm_reset=True)

    # 5) Dispose engine & reconnect cleanly -> user account journal untouched, demo reset & audited
    engine1.dispose()
    engine2 = make_engine(url)
    factory2 = make_session_factory(engine2)
    try:
        with factory2() as session:
            demo_journals = list_journal_entries(session, account_id=demo_acct_id)
            user_journals = list_journal_entries(session, account_id=user_acct_id)
            demo_audits = list_audit_logs(session, account_id=demo_acct_id)
            demo_after = session.get(Account, demo_acct_id)
            user_after = session.get(Account, user_acct_id)

            assert demo_journals == []
            assert len(user_journals) == 1
            assert user_journals[0].net_pnl == summary_user.realized_pnl
            assert demo_after is not None and demo_after.cash == Decimal("1000000.00")
            assert user_after is not None and user_after.cash == summary_user.ending_cash
            assert any(log.action == "demo_account_reset" for log in demo_audits)
            assert len(demo_audits) >= 3
    finally:
        engine2.dispose()


def test_transaction_rollback_leaves_no_orphan_orders_or_cash_mutation(db_factory) -> None:
    factory, _url = db_factory
    with session_scope(factory) as session:
        inst = get_or_create_instrument(session, symbol="RBTEST", exchange="SAMPLE")
        strat = ensure_sample_strategy(session)
        acct, _ = create_paper_account(session, name="rollback_acct", initial_cash=Decimal("100000"))
        sig, _ = record_signal(
            session,
            strategy_id=strat.id,
            instrument_id=inst.id,
            timeframe="1d",
            bar_time="2024-01-10T09:15:00+05:30",
            direction="buy",
            explanation="rollback test",
        )
        dec = record_risk_decision(
            session,
            account_id=acct.id,
            signal_id=sig.id,
            verdict="approved",
            reason="approved",
            quantity=100,
            potential_loss=Decimal("200.00"),
        )
        inst_id, strat_code, acct_id, sig_id, dec_id = inst.id, strat.code, acct.id, sig.id, dec.id

    with pytest.raises(RuntimeError, match="simulated crash"):
        with session_scope(factory) as session:
            acct_obj = session.get(Account, acct_id)
            assert acct_obj is not None
            order = create_order(
                session,
                account_id=acct_id,
                instrument_id=inst_id,
                signal_id=sig_id,
                risk_decision_id=dec_id,
                strategy_code=strat_code,
                timeframe="1d",
                side="buy",
                order_type="market",
                requested_quantity=100,
                idempotency_key="rb-order-1",
            )
            debit_for_buy(session, acct_obj, notional=Decimal("10000.00"), fee=Decimal("5.00"))
            # Crash before execution and position creation -> whole transaction must roll back!
            raise RuntimeError(f"simulated crash after order {order.id}")

    with factory() as session:
        acct_check = session.get(Account, acct_id)
        orders_check = session.scalars(select(Order).where(Order.account_id == acct_id)).all()
        execs_check = session.scalars(select(Execution)).all()
        pos_check = session.scalars(select(Position).where(Position.account_id == acct_id)).all()

        assert acct_check is not None and acct_check.cash == Decimal("100000.00")
        assert orders_check == []
        assert execs_check == []
        assert pos_check == []


def test_workflow_persists_open_position_and_partial_exit_tranches(tmp_path: Path) -> None:
    db_path = tmp_path / "open_and_partial.db"
    url = f"sqlite:///{db_path.as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    factory = make_session_factory(engine)
    try:
        # 1) Open position left open at end of available data
        open_bars = [
            make_bar(f"2024-01-{d:02d}T09:15:00+05:30", "100", "100.5", "99.5", "100", 1000)
            for d in (1, 2, 3, 4, 5, 8, 9, 10, 11, 12)
        ] + [
            make_bar("2024-01-15T09:15:00+05:30", "100", "110.5", "99.5", "110", 5000),
            make_bar("2024-01-16T09:15:00+05:30", "110", "115", "109.5", "114", 100000),
        ]
        summary_open = run_paper_trading_workflow(factory, open_bars)
        assert summary_open.open_positions == 1
        assert summary_open.journal_entries_created == 0
        assert summary_open.orders_created == 1
        assert summary_open.executions_created == 1

        # 2) Separate user account with partial buy & 2-tranche partial exit
        with session_scope(factory) as session:
            create_paper_account(session, name="partial_user", initial_cash=Decimal("1000000"))

        partial_bars = [
            make_bar(
                f"2024-02-{d:02d}T09:15:00+05:30",
                "100",
                "100.5",
                "99.5",
                "100",
                1000,
                symbol="PARTIAL",
            )
            for d in (1, 2, 5, 6, 7, 8, 9, 12, 13, 14)
        ] + [
            make_bar("2024-02-15T09:15:00+05:30", "100", "110.5", "99.5", "110", 5000, symbol="PARTIAL"),
            make_bar("2024-02-16T09:15:00+05:30", "110", "112", "109", "111", 20000, symbol="PARTIAL"),
            make_bar("2024-02-19T09:15:00+05:30", "111", "111", "94", "95", 10000, symbol="PARTIAL"),
            make_bar("2024-02-20T09:15:00+05:30", "95", "96", "94", "95", 10000, symbol="PARTIAL"),
            make_bar("2024-02-21T09:15:00+05:30", "96", "97", "95", "96", 20000, symbol="PARTIAL"),
        ]
        limits = RiskLimits(
            risk_fraction=Decimal("0.10"),
            stop_fraction=Decimal("0.20"),
            max_daily_loss_fraction=Decimal("0.50"),
            max_drawdown_fraction=Decimal("0.50"),
            max_open_positions=3,
            max_orders_per_run=10,
            kill_switch=False,
        )
        summary_partial = run_paper_trading_workflow(
            factory,
            partial_bars,
            account_name="partial_user",
            limits=limits,
            volume_participation=Decimal("0.10"),
        )
        assert summary_partial.open_positions == 0
        assert summary_partial.orders_created == 3
        assert summary_partial.executions_created == 3
        assert summary_partial.journal_entries_created == 2
    finally:
        engine.dispose()
