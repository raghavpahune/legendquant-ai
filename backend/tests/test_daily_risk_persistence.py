"""Comprehensive Phase 4G-1B tests for persistent Asia/Kolkata daily risk engine."""

from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.config import Settings
from app.database.session import create_schema, make_engine, make_session_factory, session_scope
from app.execution.costs import CostSchedule
from app.market_data.bars import Bar
from app.market_data.calendar import CalendarCoverageError, MARKET_TZ
from app.market_data.providers import CorporateActionRecord
from calendar_test_helpers import build_test_calendar_port, seed_test_verified_calendar
from app.main import create_app
from app.models.tables import (
    DailyRiskPositionBaseline,
    DailyRiskSession,
    Order,
    Position,
)
from app.services import (
    apply_corporate_actions_to_position,
    create_paper_account,
    ensure_daily_risk_session,
    ensure_sample_strategy,
    evaluate_entry_risk_for_account,
    execute_paper_order,
    get_current_daily_risk_session,
    get_or_create_demo_account,
    get_or_create_instrument,
    ingest_bars,
    is_kolkata_trading_day,
    kolkata_session_date,
    list_audit_logs,
    list_daily_risk_sessions,
    record_corporate_actions,
    record_risk_decision,
    reset_demo_account,
    submit_paper_order,
)


def _bar(symbol: str, d: date, close: Decimal) -> Bar:
    ts = datetime(d.year, d.month, d.day, 15, 30, tzinfo=MARKET_TZ)
    return Bar(
        symbol=symbol,
        exchange="NSE",
        timeframe="1d",
        bar_time=ts.isoformat(),
        open=close,
        high=close + Decimal("5.0000"),
        low=max(Decimal("1.0000"), close - Decimal("5.0000")),
        close=close,
        volume=100_000,
        source="historical_csv",
        quality_status="ok",
    )


def _setup_factory(tmp_path: Path, name: str = "risk_persist.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    engine = make_engine(url)
    create_schema(engine)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))
    return url, engine, make_session_factory(engine)


def test_first_session_initialization_idempotency_and_duplicate_prevention(tmp_path: Path) -> None:
    _url, engine, factory = _setup_factory(tmp_path)
    day1 = datetime(2026, 12, 21, 9, 30, tzinfo=MARKET_TZ)  # Monday trading day
    later_day1 = datetime(2026, 12, 21, 15, 15, tzinfo=MARKET_TZ)

    try:
        with session_scope(factory) as session:
            acct, _lim = create_paper_account(
                session, name="desk_init", initial_cash=Decimal("1000000.00")
            )
            sess1 = ensure_daily_risk_session(session, account_id=acct.id, as_of=day1)
            init_ts = sess1.initialized_at

            assert sess1.session_date == date(2026, 12, 21)
            assert sess1.session_timezone == "Asia/Kolkata"
            assert sess1.is_trading_day == 1
            assert sess1.session_start_equity == Decimal("1000000.00")
            assert sess1.session_start_cash == Decimal("1000000.00")
            assert sess1.daily_loss_limit == Decimal("20000.00")
            assert sess1.daily_loss == Decimal("0.00")
            assert sess1.risk_status == "within_limits"

            # Simulate cash reduction later same day -> re-ensuring MUST NOT reset baseline!
            acct.cash = Decimal("995000.00")
            sess2 = ensure_daily_risk_session(session, account_id=acct.id, as_of=later_day1)
            assert sess2.id == sess1.id
            assert sess2.session_start_equity == Decimal("1000000.00")
            assert sess2.session_start_cash == Decimal("1000000.00")
            assert sess2.initialized_at == init_ts

            day1_rows = [
                r for r in list_daily_risk_sessions(session, account_id=acct.id) if r.session_date == date(2026, 12, 21)
            ]
            assert len(day1_rows) == 1

            # Direct DB duplicate for (account_id, session_date) is strictly blocked
            dup = DailyRiskSession(
                account_id=acct.id,
                session_date=date(2026, 12, 21),
                session_timezone="Asia/Kolkata",
                is_trading_day=1,
                session_start_equity=Decimal("1000000.00"),
                session_start_cash=Decimal("1000000.00"),
                current_equity=Decimal("1000000.00"),
                peak_equity_snapshot=Decimal("1000000.00"),
                daily_loss_limit=Decimal("20000.00"),
            )
            session.add(dup)
            with pytest.raises(IntegrityError):
                session.flush()
            session.rollback()
    finally:
        engine.dispose()


def test_kolkata_boundaries_midnight_transition_and_non_trading_days(tmp_path: Path) -> None:
    # 18:29:59 UTC == 23:59:59 IST same calendar date; 18:30:00 UTC == 00:00:00 IST next date!
    before_midnight_utc = datetime(2026, 12, 21, 18, 29, 59, tzinfo=timezone.utc)
    at_midnight_utc = datetime(2026, 12, 21, 18, 30, 0, tzinfo=timezone.utc)
    assert kolkata_session_date(before_midnight_utc) == date(2026, 12, 21)
    assert kolkata_session_date(at_midnight_utc) == date(2026, 12, 22)

    with pytest.raises(ValueError, match="timezone-aware"):
        kolkata_session_date(datetime(2026, 12, 21, 12, 0))

    cal_port = build_test_calendar_port(years=(2026,))
    with pytest.raises(CalendarCoverageError):
        is_kolkata_trading_day(date(2026, 12, 21))
    assert is_kolkata_trading_day(date(2026, 12, 19), exchange="NSE", calendar_port=cal_port) is False  # Saturday
    assert is_kolkata_trading_day(date(2026, 1, 26), exchange="NSE", calendar_port=cal_port) is False  # Republic Day NSE holiday
    assert is_kolkata_trading_day(date(2026, 12, 21), exchange="NSE", calendar_port=cal_port) is True   # Monday

    _url, engine, factory = _setup_factory(tmp_path, "holidays.db")
    try:
        with session_scope(factory) as session:
            acct, _ = create_paper_account(
                session, name="holiday_desk", initial_cash=Decimal("1000000.00")
            )
            wknd = ensure_daily_risk_session(
                session,
                account_id=acct.id,
                as_of=datetime(2026, 12, 19, 10, 0, tzinfo=MARKET_TZ),
            )
            assert wknd.is_trading_day == 0

            hol = ensure_daily_risk_session(
                session,
                account_id=acct.id,
                as_of=datetime(2026, 1, 26, 10, 0, tzinfo=MARKET_TZ),
            )
            assert hol.is_trading_day == 0
    finally:
        engine.dispose()


def test_realized_loss_costs_midnight_reset_and_backend_restart_persistence(tmp_path: Path) -> None:
    url, engine1, factory1 = _setup_factory(tmp_path, "restart_daily.db")
    day1_open = datetime(2026, 12, 21, 9, 30, tzinfo=MARKET_TZ)
    day1_close = datetime(2026, 12, 21, 15, 15, tzinfo=MARKET_TZ)
    day2_open = datetime(2026, 12, 22, 9, 30, tzinfo=MARKET_TZ)
    zero_slip = CostSchedule(code="FEE_5BPS", slippage_bps=Decimal("0"), fee_bps=Decimal("5"), note="test")

    try:
        with session_scope(factory1) as session:
            inst = get_or_create_instrument(
                session, symbol="INFY", exchange="NSE", provenance="historical_import", is_sample=0
            )
            ingest_bars(session, instrument=inst, bars=[_bar("INFY", date(2026, 12, 21), Decimal("100.00"))])
            ensure_sample_strategy(session)
            acct, _ = create_paper_account(
                session, name="restart_acct", initial_cash=Decimal("1000000.00")
            )
            acct_id = acct.id
            inst_id = inst.id

            # Initialize Day 1 morning session explicitly
            s1 = ensure_daily_risk_session(session, account_id=acct_id, as_of=day1_open)
            assert s1.session_start_equity == Decimal("1000000.00")

            # Execute buy of 1000 shares @ 100 and close @ 70 on Day 1 -> loss = ~30,000 (> 20,000 daily limit)
            dec = record_risk_decision(
                session,
                account_id=acct_id,
                signal_id=None,
                verdict="approved",
                reason="test entry",
                quantity=1000,
                potential_loss=Decimal("2000.00"),
            )
            buy_ord = submit_paper_order(
                session,
                account_id=acct_id,
                instrument_id=inst_id,
                side="buy",
                order_type="market",
                requested_quantity=1000,
                risk_decision_id=dec.id,
                idempotency_key="d1-buy",
                submitted_at=day1_open,
            )
            execute_paper_order(
                session,
                order_id=buy_ord.id,
                fill_price=Decimal("100.00"),
                fill_time=day1_open,
                costs=zero_slip,
            )
            sell_ord = submit_paper_order(
                session,
                account_id=acct_id,
                instrument_id=inst_id,
                side="sell",
                order_type="stop",
                requested_quantity=1000,
                idempotency_key="d1-sell",
                submitted_at=day1_close,
            )
            execute_paper_order(
                session,
                order_id=sell_ord.id,
                fill_price=Decimal("70.00"),
                fill_time=day1_close,
                exit_reason="stop_hit",
                costs=zero_slip,
            )
    finally:
        engine1.dispose()

    # Restart backend (fresh SQLAlchemy engine & session factory)
    engine2 = make_engine(url)
    factory2 = make_session_factory(engine2)
    try:
        with session_scope(factory2) as session:
            # Verify Day 1 session persisted with realized P&L + trading costs and daily_loss_breached
            day1_persisted = ensure_daily_risk_session(session, account_id=acct_id, as_of=day1_close)
            # Buy fee = 100000 * 0.0005 = 50.00; Sell fee = 70000 * 0.0005 = 35.00; total costs = 85.00
            assert day1_persisted.trading_costs == Decimal("85.00")
            # Price realized = (70 - 100) * 1000 = -30000.00; net = -30085.00 -> daily_loss = 30085.00
            assert day1_persisted.realized_pnl == Decimal("-30000.00")
            assert day1_persisted.unrealized_pnl == Decimal("0.00")
            assert day1_persisted.daily_net_pnl == Decimal("-30085.00")
            assert day1_persisted.daily_loss == Decimal("30085.00")
            assert day1_persisted.orders_count == 2
            assert day1_persisted.risk_status == "daily_loss_breached"

            # Entry evaluation on Day 1 MUST reject due to persistent daily loss breach!
            dec_rej, app_rej = evaluate_entry_risk_for_account(
                session,
                account_id=acct_id,
                instrument_id=inst_id,
                signal_close=Decimal("100.00"),
                as_of=day1_close,
            )
            assert app_rej.approved is False
            assert "daily loss" in app_rej.reason.lower()
            assert dec_rej.verdict == "rejected"

            # Midnight passes to Day 2 IST -> new baseline starts at Day 1 ending equity (969,915.00)
            s2 = ensure_daily_risk_session(session, account_id=acct_id, as_of=day2_open)
            assert s2.session_date == date(2026, 12, 22)
            assert s2.session_start_equity == Decimal("969915.00")
            assert s2.realized_pnl == Decimal("0.00")
            assert s2.trading_costs == Decimal("0.00")
            assert s2.orders_count == 0
            assert s2.daily_loss == Decimal("0.00")
            assert s2.risk_status == "within_limits"

            # Now Day 2 entry is approved again (daily limit reset cleanly while Day 1 preserved!)
            _dec_ok, app_ok = evaluate_entry_risk_for_account(
                session,
                account_id=acct_id,
                instrument_id=inst_id,
                signal_close=Decimal("100.00"),
                as_of=day2_open,
            )
            assert app_ok.approved is True
            sess_dates = {r.session_date for r in list_daily_risk_sessions(session, account_id=acct_id)}
            assert {date(2026, 12, 21), date(2026, 12, 22)}.issubset(sess_dates)
    finally:
        engine2.dispose()


def test_carried_forward_positions_unrealized_pnl_and_split_continuity(tmp_path: Path) -> None:
    _url, engine, factory = _setup_factory(tmp_path, "carried.db")
    day1_buy_ts = datetime(2026, 12, 21, 10, 0, tzinfo=MARKET_TZ)
    day2_ts = datetime(2026, 12, 22, 11, 0, tzinfo=MARKET_TZ)
    day3_ts = datetime(2026, 12, 23, 11, 0, tzinfo=MARKET_TZ)
    zero_costs = CostSchedule(code="ZERO", slippage_bps=Decimal("0"), fee_bps=Decimal("0"), note="test")

    try:
        with session_scope(factory) as session:
            inst = get_or_create_instrument(
                session, symbol="TCS", exchange="NSE", provenance="historical_import", is_sample=0
            )
            ingest_bars(
                session,
                instrument=inst,
                bars=[
                    _bar("TCS", date(2026, 12, 21), Decimal("200.00")),  # Day 1 closes +100%
                    _bar("TCS", date(2026, 12, 22), Decimal("190.00")),  # Day 2 drops -10 from Day 1 EOD
                ],
            )
            acct, _ = create_paper_account(
                session, name="carry_acct", initial_cash=Decimal("1000000.00")
            )
            ensure_daily_risk_session(session, account_id=acct.id, as_of=day1_buy_ts)

            dec = record_risk_decision(
                session,
                account_id=acct.id,
                signal_id=None,
                verdict="approved",
                reason="ok",
                quantity=500,
                potential_loss=Decimal("1000.00"),
            )
            buy_o = submit_paper_order(
                session,
                account_id=acct.id,
                instrument_id=inst.id,
                side="buy",
                order_type="market",
                requested_quantity=500,
                risk_decision_id=dec.id,
                idempotency_key="carry-buy",
                submitted_at=day1_buy_ts,
            )
            execute_paper_order(
                session,
                order_id=buy_o.id,
                fill_price=Decimal("100.00"),
                fill_time=day1_buy_ts,
                costs=zero_costs,
            )

            # Day 2: Position is carried forward from Day 1! Pre-session EOD close on Day 1 was 200.00.
            # Remaining cash = 950,000.00; pre-session MTM = 500 * 200 = 100,000.00 -> start_equity = 1,050,000.00!
            s2 = ensure_daily_risk_session(
                session,
                account_id=acct.id,
                as_of=day2_ts,
                mark_prices={inst.id: Decimal("190.00")},
            )
            assert s2.session_start_equity == Decimal("1050000.00")
            assert s2.unrealized_pnl == Decimal("-5000.00")  # (190 - 200) * 500 (NOT +45000 vs entry!)
            assert s2.daily_loss == Decimal("5000.00")
            assert s2.current_equity == Decimal("1045000.00")

            baseline_row = session.scalar(
                select(DailyRiskPositionBaseline).where(DailyRiskPositionBaseline.session_id == s2.id)
            )
            assert baseline_row is not None
            assert baseline_row.start_quantity == 500
            assert baseline_row.start_mark_price == Decimal("200.0000")

            # Partial exit of 200 shares on Day 2 @ 185 -> realized vs Day 2 baseline (200) = -3000;
            # remaining 300 shares marked @ 190 -> unrealized = -3000; total Day 2 loss = 6000!
            sell_part = submit_paper_order(
                session,
                account_id=acct.id,
                instrument_id=inst.id,
                side="sell",
                order_type="market",
                requested_quantity=200,
                idempotency_key="carry-partial-sell",
                submitted_at=day2_ts,
            )
            execute_paper_order(
                session,
                order_id=sell_part.id,
                fill_price=Decimal("185.00"),
                fill_time=day2_ts,
                costs=zero_costs,
            )
            s2_after = ensure_daily_risk_session(
                session,
                account_id=acct.id,
                as_of=day2_ts,
                mark_prices={inst.id: Decimal("190.00")},
            )
            assert s2_after.realized_pnl == Decimal("-3000.00")
            assert s2_after.unrealized_pnl == Decimal("-3000.00")
            assert s2_after.daily_net_pnl == Decimal("-6000.00")

            # Day 3: 2:1 split hits on ex_date 2026-12-23 while 300 shares remain open!
            record_corporate_actions(
                session,
                instrument=inst,
                actions=[
                    CorporateActionRecord(
                        symbol="TCS",
                        exchange="NSE",
                        action_type="split",
                        ex_date=date(2026, 12, 23),
                        ratio_numerator=Decimal("2"),
                        ratio_denominator=Decimal("1"),
                        source="historical_csv",
                    )
                ],
            )
            # First initialize Day 3 BEFORE applying split, then apply split (post-split 600 shares @ 95)
            ingest_bars(session, instrument=inst, bars=[_bar("TCS", date(2026, 12, 23), Decimal("95.00"))])
            s3 = ensure_daily_risk_session(session, account_id=acct.id, as_of=day3_ts)
            # Note: resolve_latest_bar was 95, pre-session (< day3) was 190.00 * 300 = 57,000 -> cash + 57,000
            pos = session.scalar(select(Position).where(Position.account_id == acct.id))
            assert pos is not None
            apply_corporate_actions_to_position(
                session, position=pos, as_of_date=date(2026, 12, 23)
            )
            assert pos.quantity == 600
            s3_after_split = ensure_daily_risk_session(
                session,
                account_id=acct.id,
                as_of=day3_ts,
                mark_prices={inst.id: Decimal("95.00")},
            )
            # 600 * 95 = 57,000 == Day 3 pre-split baseline 300 * 190 = 57,000 -> ZERO fake split loss!
            assert s3_after_split.unrealized_pnl == Decimal("0.00")
            assert s3_after_split.daily_loss == Decimal("0.00")
    finally:
        engine.dispose()


def test_hwm_drawdown_persists_across_midnight_and_multi_account_isolation(tmp_path: Path) -> None:
    _url, engine, factory = _setup_factory(tmp_path, "hwm_isolation.db")
    day1 = datetime(2026, 12, 21, 10, 0, tzinfo=MARKET_TZ)
    day2 = datetime(2026, 12, 22, 10, 0, tzinfo=MARKET_TZ)
    zero_costs = CostSchedule(code="ZERO", slippage_bps=Decimal("0"), fee_bps=Decimal("0"), note="test")

    try:
        with session_scope(factory) as session:
            inst = get_or_create_instrument(
                session, symbol="HDFCBANK", exchange="NSE", provenance="historical_import", is_sample=0
            )
            ingest_bars(session, instrument=inst, bars=[_bar("HDFCBANK", date(2026, 12, 21), Decimal("350.00"))])
            acct_a, _ = create_paper_account(
                session, name="acct_alpha", initial_cash=Decimal("1000000.00")
            )
            acct_b, _ = create_paper_account(
                session, name="acct_beta", initial_cash=Decimal("1000000.00")
            )
            demo, _ = get_or_create_demo_account(session)

            # Account A grows peak equity to 12,00,000 first, then loses 1,50,000 down to 10,50,000 (12.5% HWM DD)
            acct_a.cash = Decimal("1200000.00")
            acct_a.peak_equity = Decimal("1200000.00")
            ensure_daily_risk_session(session, account_id=acct_a.id, as_of=day1)
            dec = record_risk_decision(
                session,
                account_id=acct_a.id,
                signal_id=None,
                verdict="approved",
                reason="ok",
                quantity=1000,
                potential_loss=Decimal("1000.00"),
            )
            buy_o = submit_paper_order(
                session,
                account_id=acct_a.id,
                instrument_id=inst.id,
                side="buy",
                order_type="market",
                requested_quantity=1000,
                risk_decision_id=dec.id,
                idempotency_key="hwm-buy",
                submitted_at=day1,
            )
            execute_paper_order(
                session, order_id=buy_o.id, fill_price=Decimal("500.00"), fill_time=day1, costs=zero_costs
            )
            sell_o = submit_paper_order(
                session,
                account_id=acct_a.id,
                instrument_id=inst.id,
                side="sell",
                order_type="stop",
                requested_quantity=1000,
                idempotency_key="hwm-sell",
                submitted_at=day1,
            )
            execute_paper_order(
                session, order_id=sell_o.id, fill_price=Decimal("350.00"), fill_time=day1, costs=zero_costs
            )
            # Now acct_a cash == 10,50,000.00 and peak_equity == 12,00,000.00 (12.50% drawdown >= 10% limit!)

            # Advance across midnight -> daily_loss resets, BUT cumulative drawdown DOES NOT!
            s2_a = ensure_daily_risk_session(session, account_id=acct_a.id, as_of=day2)
            assert s2_a.daily_loss == Decimal("0.00")
            assert s2_a.cumulative_drawdown_pct == Decimal("12.50")
            assert s2_a.risk_status == "max_drawdown_breached"

            _d, app_a = evaluate_entry_risk_for_account(
                session, account_id=acct_a.id, instrument_id=inst.id, signal_close=Decimal("350.00"), as_of=day2
            )
            assert app_a.approved is False
            assert "drawdown" in app_a.reason.lower()

            # Account B remains completely unaffected
            s2_b = ensure_daily_risk_session(session, account_id=acct_b.id, as_of=day2)
            assert s2_b.risk_status == "within_limits"
            _db, app_b = evaluate_entry_risk_for_account(
                session, account_id=acct_b.id, instrument_id=inst.id, signal_close=Decimal("350.00"), as_of=day2
            )
            assert app_b.approved is True

            # Resetting demo account preserves audit logs and Account A/B sessions
            ensure_daily_risk_session(session, account_id=demo.id, as_of=day2)
            reset_demo_account(session, account_id=demo.id, confirm_reset=True)
            assert len(list_daily_risk_sessions(session, account_id=acct_a.id)) >= 2
            assert len(list_audit_logs(session, account_id=demo.id)) >= 1
    finally:
        engine.dispose()


def test_missing_or_corrupted_baseline_fails_safely_and_transaction_rolls_back(tmp_path: Path) -> None:
    _url, engine, factory = _setup_factory(tmp_path, "missing_rollback.db")
    day_other = datetime(2026, 12, 25, 10, 0, tzinfo=MARKET_TZ)

    try:
        with session_scope(factory) as session:
            inst = get_or_create_instrument(
                session, symbol="WIPRO", exchange="NSE", provenance="historical_import", is_sample=0
            )
            acct, _ = create_paper_account(
                session, name="strict_acct", initial_cash=Decimal("1000000.00")
            )
            acct_id = acct.id
            inst_id = inst.id

            # Direct missing baseline fails closed
            with pytest.raises(LookupError, match="Daily risk session baseline missing"):
                get_current_daily_risk_session(
                    session, account_id=acct_id, as_of=day_other, initialize_if_missing=False
                )

            # Entry evaluation with strict_baseline=True records rejected RiskDecision without inventing defaults
            dec, app = evaluate_entry_risk_for_account(
                session,
                account_id=acct_id,
                instrument_id=inst_id,
                signal_close=Decimal("500.00"),
                as_of=day_other,
                strict_baseline=True,
            )
            assert app.approved is False
            assert dec.verdict == "rejected"
            assert "baseline" in app.reason.lower()

        # Verify transaction rollback during failed execution leaves DailyRiskSession unmutated
        with session_scope(factory) as session:
            cur_day = datetime(2026, 12, 21, 11, 0, tzinfo=MARKET_TZ)
            s_before = ensure_daily_risk_session(session, account_id=acct_id, as_of=cur_day)
            assert s_before.orders_count == 0
            dec_ok = record_risk_decision(
                session,
                account_id=acct_id,
                signal_id=None,
                verdict="approved",
                reason="ok",
                quantity=100,
                potential_loss=Decimal("200.00"),
            )
            ord_row = submit_paper_order(
                session,
                account_id=acct_id,
                instrument_id=inst_id,
                side="buy",
                order_type="market",
                requested_quantity=100,
                risk_decision_id=dec_ok.id,
                idempotency_key="rb-order",
                submitted_at=cur_day,
            )
            ord_id = ord_row.id

        with pytest.raises(RuntimeError, match="simulated failure"):
            with session_scope(factory) as session:
                with patch("app.services.paper_execution.open_position", side_effect=RuntimeError("simulated failure")):
                    execute_paper_order(
                        session,
                        order_id=ord_id,
                        fill_price=Decimal("500.00"),
                        fill_time=cur_day,
                    )

        with session_scope(factory) as session:
            s_after = get_current_daily_risk_session(
                session, account_id=acct_id, as_of=cur_day, initialize_if_missing=False
            )
            assert s_after.trading_costs == Decimal("0.00")
            assert s_after.current_equity == Decimal("1000000.00")
            ord_check = session.get(Order, ord_id)
            assert ord_check is not None and ord_check.status == "pending"
    finally:
        engine.dispose()


def test_daily_risk_api_endpoints_auth_session_and_history(tmp_path: Path) -> None:
    db_path = tmp_path / "daily_risk_api.db"
    url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(database_url=url, api_token="risk-api-token")
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine)
    seed_test_verified_calendar(
        engine,
        years=tuple(sorted({2024, 2025, 2026, datetime.now(MARKET_TZ).year})),
    )
    client = TestClient(app)
    headers = {"Authorization": "Bearer risk-api-token"}

    try:
        # Unauthenticated rejected fail-closed
        assert client.get("/api/v1/risk/session/any-id").status_code == 401
        assert client.get("/api/v1/risk/sessions/any-id").status_code == 401

        create_resp = client.post(
            "/api/v1/accounts",
            json={"name": "api_risk_acct", "initial_cash": "500000.00"},
            headers=headers,
        )
        assert create_resp.status_code == 201
        acct_id = create_resp.json()["account"]["id"]

        sess_resp = client.get(f"/api/v1/risk/session/{acct_id}", headers=headers)
        assert sess_resp.status_code == 200
        body = sess_resp.json()
        assert body["session_timezone"] == "Asia/Kolkata"
        assert Decimal(body["session_start_equity"]) == Decimal("500000.00")
        assert Decimal(body["daily_loss_limit"]) == Decimal("10000.00")
        assert body["risk_status"] == "within_limits"

        hist_resp = client.get(f"/api/v1/risk/sessions/{acct_id}", headers=headers)
        assert hist_resp.status_code == 200
        assert len(hist_resp.json()) == 1
    finally:
        engine.dispose()
