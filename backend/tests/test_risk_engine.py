"""Acceptance tests for the risk engine (Priority A)."""

from decimal import Decimal

import pytest

from app.execution.costs import CostSchedule
from app.execution.live_disabled import LiveTradingDisabled, live_order_routing_enabled, submit_live_order
from app.risk.engine import RiskLimits, RiskState, approve_long_entry, make_signal_id


def test_normal_long_entry_approval(default_limits: RiskLimits) -> None:
    costs = CostSchedule(code="DEMO_V1", slippage_bps=Decimal("5"), fee_bps=Decimal("5"), note="test")
    approval = approve_long_entry(
        signal_close=Decimal("110"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        realized_pnl=Decimal("0"),
        open_positions=0,
        orders_sent=0,
        data_ok=True,
        duplicate=False,
        limits=default_limits,
        costs=costs,
    )
    assert approval.approved is True
    assert approval.reason == "approved"
    assert approval.quantity == 4543
    assert approval.stop_price < approval.reference_price
    assert approval.potential_loss <= approval.risk_budget


def test_kill_switch_and_bad_data_rejections(default_limits: RiskLimits, zero_costs: CostSchedule) -> None:
    killed = RiskLimits(
        risk_fraction=default_limits.risk_fraction,
        stop_fraction=default_limits.stop_fraction,
        max_daily_loss_fraction=default_limits.max_daily_loss_fraction,
        max_drawdown_fraction=default_limits.max_drawdown_fraction,
        max_open_positions=default_limits.max_open_positions,
        max_orders_per_run=default_limits.max_orders_per_run,
        kill_switch=True,
    )
    res = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        limits=killed,
        costs=zero_costs,
    )
    assert res.approved is False
    assert "kill switch" in res.reason

    bad_data = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        data_ok=False,
        limits=default_limits,
        costs=zero_costs,
    )
    assert bad_data.approved is False
    assert "data quality" in bad_data.reason


def test_duplicate_bar_signal_and_order_rejections_are_distinct_and_reachable(
    default_limits: RiskLimits, zero_costs: CostSchedule
) -> None:
    dup_bar = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        data_ok=True,
        duplicate_bar=True,
        limits=default_limits,
        costs=zero_costs,
    )
    assert dup_bar.approved is False
    assert "bar" in dup_bar.reason

    dup_sig = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        data_ok=True,
        duplicate_signal=True,
        limits=default_limits,
        costs=zero_costs,
    )
    assert dup_sig.approved is False
    assert "signal" in dup_sig.reason

    dup_ord = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        data_ok=True,
        duplicate_order=True,
        limits=default_limits,
        costs=zero_costs,
    )
    assert dup_ord.approved is False
    assert "order" in dup_ord.reason

    # Equivalent instants with different offsets produce identical stable signal identity
    id_ist = make_signal_id("sample_sma_volume", "LQDEMO", "SAMPLE", "1d", "2024-01-22T09:15:00+05:30")
    id_utc = make_signal_id("sample_sma_volume", "lqdemo", "sample", "1d", "2024-01-22T03:45:00+00:00")
    assert id_ist == id_utc


def test_position_count_and_order_count_limits(
    default_limits: RiskLimits, zero_costs: CostSchedule
) -> None:
    max_pos = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        open_positions=default_limits.max_open_positions,
        limits=default_limits,
        costs=zero_costs,
    )
    assert max_pos.approved is False
    assert "positions" in max_pos.reason

    max_ord = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        orders_sent=default_limits.max_orders_per_run,
        limits=default_limits,
        costs=zero_costs,
    )
    assert max_ord.approved is False
    assert "order count" in max_ord.reason


def test_high_water_mark_drawdown_rejects_after_profit_giveback(
    default_limits: RiskLimits, zero_costs: CostSchedule
) -> None:
    # A1 test scenario:
    # Initial ₹10,00,000, Peak ₹12,00,000, Current ₹10,50,000 -> 12.5% drawdown (> 10% limit)
    state = RiskState.for_initial_cash(Decimal("1000000"))
    state.sync_bar("2024-01-01T09:15:00+05:30", Decimal("1200000"))
    state.sync_bar("2024-01-02T09:15:00+05:30", Decimal("1050000"))
    assert state.peak_equity == Decimal("1200000.00")

    res = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1050000"),
        equity=Decimal("1050000"),
        initial_cash=Decimal("1000000"),
        peak_equity=state.peak_equity,
        daily_start_equity=state.session_start_equity,
        limits=default_limits,
        costs=zero_costs,
    )
    assert res.approved is False
    assert "drawdown" in res.reason


def test_daily_loss_includes_unrealized_and_costs_and_resets_at_kolkata_session(
    default_limits: RiskLimits, zero_costs: CostSchedule
) -> None:
    # Initial ₹10,00,000; max_daily_loss_fraction = 2% -> ₹20,000 daily limit
    # Realized -12,000 + Unrealized -7,500 - Costs 600 = -20,100 -> rejected
    rejected = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("980000"),
        equity=Decimal("979900"),
        initial_cash=Decimal("1000000"),
        daily_start_equity=Decimal("1000000"),
        realized_pnl=Decimal("-12000"),
        unrealized_pnl=Decimal("-7500"),
        trading_costs=Decimal("600"),
        limits=default_limits,
        costs=zero_costs,
    )
    assert rejected.approved is False
    assert "daily loss" in rejected.reason

    # Verify session boundary reset in Asia/Kolkata does NOT reset cumulative drawdown
    state = RiskState.for_initial_cash(Decimal("1000000"))
    # Peak at 12,00,000 on Jan 1
    state.sync_bar("2024-01-01T10:00:00+05:30", Decimal("1200000"))
    # Still Jan 1 IST: 2024-01-01T18:00:00+00:00 == 2024-01-01T23:30:00+05:30 (same date)
    state.sync_bar("2024-01-01T18:00:00+00:00", Decimal("1170000"))
    assert state.session_date.isoformat() == "2024-01-01"
    # Drops 25k on Jan 2 IST -> 2024-01-01T19:00:00+00:00 == 2024-01-02T00:30:00+05:30
    state.sync_bar("2024-01-01T19:00:00+00:00", Decimal("1170000"))
    assert state.session_date.isoformat() == "2024-01-02"
    assert state.session_start_equity == Decimal("1170000.00")
    # Peak equity MUST stay 12,00,000 across the date boundary
    assert state.peak_equity == Decimal("1200000.00")

    # On Jan 2, daily loss is 0 (reset), drawdown is (1200000 - 1170000)/1200000 = 2.5% (<10%) -> approved!
    approved_next_day = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1170000"),
        equity=Decimal("1170000"),
        initial_cash=Decimal("1000000"),
        peak_equity=state.peak_equity,
        daily_start_equity=state.session_start_equity,
        realized_pnl=Decimal("0"),
        unrealized_pnl=Decimal("0"),
        trading_costs=Decimal("0"),
        limits=default_limits,
        costs=zero_costs,
    )
    assert approved_next_day.approved is True


def test_insufficient_buying_power_and_zero_quantity_rejections(
    default_limits: RiskLimits, zero_costs: CostSchedule
) -> None:
    low_cash = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        limits=default_limits,
        costs=zero_costs,
    )
    assert low_cash.approved is False
    assert "buying power" in low_cash.reason

    too_expensive = approve_long_entry(
        signal_close=Decimal("600000"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        limits=default_limits,
        costs=zero_costs,
    )
    assert too_expensive.approved is False
    assert "rounded to zero" in too_expensive.reason

    non_positive_qty = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        requested_quantity=0,
        limits=default_limits,
        costs=zero_costs,
    )
    assert non_positive_qty.approved is False
    assert "positive" in non_positive_qty.reason

    exceeds_budget = approve_long_entry(
        signal_close=Decimal("100"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        requested_quantity=6000,
        limits=default_limits,
        costs=zero_costs,
    )
    assert exceeds_budget.approved is False
    assert "risk budget" in exceeds_budget.reason


def test_risk_parameter_validation(default_limits: RiskLimits, zero_costs: CostSchedule) -> None:
    with pytest.raises(ValueError):
        RiskLimits(
            risk_fraction=Decimal("0"),
            stop_fraction=Decimal("0.02"),
            max_daily_loss_fraction=Decimal("0.02"),
            max_drawdown_fraction=Decimal("0.10"),
            max_open_positions=3,
            max_orders_per_run=10,
            kill_switch=False,
        )
    with pytest.raises(ValueError):
        RiskLimits(
            risk_fraction=Decimal("0.01"),
            stop_fraction=Decimal("1.0"),
            max_daily_loss_fraction=Decimal("0.02"),
            max_drawdown_fraction=Decimal("0.10"),
            max_open_positions=3,
            max_orders_per_run=10,
            kill_switch=False,
        )
    with pytest.raises(ValueError):
        RiskLimits(
            risk_fraction=Decimal("0.01"),
            stop_fraction=Decimal("-0.02"),
            max_daily_loss_fraction=Decimal("0.02"),
            max_drawdown_fraction=Decimal("0.10"),
            max_open_positions=3,
            max_orders_per_run=10,
            kill_switch=False,
        )
    with pytest.raises(ValueError):
        approve_long_entry(
            signal_close=Decimal("100"),
            cash=Decimal("1000000"),
            equity=Decimal("1000000"),
            initial_cash=Decimal("0"),
            limits=default_limits,
            costs=zero_costs,
        )
    with pytest.raises(ValueError):
        approve_long_entry(
            signal_close=Decimal("100"),
            cash=Decimal("1000000"),
            equity=Decimal("1000000"),
            initial_cash=Decimal("1000000"),
            limits=default_limits,
            costs=CostSchedule(code="BAD", slippage_bps=Decimal("-1"), fee_bps=Decimal("0"), note="bad"),
        )
    bad_entry_price = approve_long_entry(
        signal_close=Decimal("0"),
        cash=Decimal("1000000"),
        equity=Decimal("1000000"),
        initial_cash=Decimal("1000000"),
        limits=default_limits,
        costs=zero_costs,
    )
    assert bad_entry_price.approved is False
    assert "entry price" in bad_entry_price.reason


def test_live_trading_remains_disabled() -> None:
    assert live_order_routing_enabled() is False
    with pytest.raises(LiveTradingDisabled):
        submit_live_order()
