"""Acceptance tests for the paper-trading simulator (Priority C)."""

from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from app.execution.costs import DEMO_V1, CostSchedule
from app.execution.paper.simulator import simulate
from app.market_data.sample import load_sample_bars
from app.risk.engine import RiskLimits, make_signal_id
from tests.conftest import make_bar


def _weekday_timestamps(count: int, start: date = date(2024, 1, 1)) -> list[str]:
    dates: list[str] = []
    cur = start
    while len(dates) < count:
        if cur.weekday() < 5:
            dates.append(f"{cur.isoformat()}T09:15:00+05:30")
        cur += timedelta(days=1)
    return dates


def _flat_warmup(count: int = 10, start: date = date(2024, 1, 1)) -> tuple[list, list[str]]:
    ts = _weekday_timestamps(count + 15, start=start)
    bars = [make_bar(ts[i], "100", "100.50", "99.50", "100", 1000) for i in range(count)]
    return bars, ts


def test_sample_fixture_simulation_produces_expected_result(sample_csv_path: Path) -> None:
    bars = load_sample_bars(sample_csv_path)
    result = simulate(bars)

    assert result.data_issues == []
    assert len(result.risk_events) == 1
    assert result.risk_events[0].verdict == "approved"
    assert len(result.trades) == 1
    trade = result.trades[0]
    assert trade.entry_price == "110.0550"
    assert trade.exit_price == "107.8000"
    assert trade.quantity == 4543
    assert trade.gross_pnl == "-10244.47"
    assert trade.net_pnl == "-10739.33"
    assert result.ending_cash == Decimal("989260.67")
    assert result.available_cash == Decimal("989260.67")
    assert result.total_equity == Decimal("989260.67")
    assert result.realized_pnl == Decimal("-10739.33")
    assert result.unrealized_pnl == Decimal("0.00")
    assert result.open_quantity == 0
    assert result.open_position_count == 0
    assert result.entry_order_count == 1
    assert result.exit_order_count == 1


def test_next_open_price_cap_rejects_buy_order(zero_costs: CostSchedule) -> None:
    bars, ts = _flat_warmup(10)
    # Signal on bar 10 (close 110)
    bars.append(make_bar(ts[10], "100", "110.50", "99.50", "110", 5000))
    # Next bar gaps above signal close cap (110)
    bars.append(make_bar(ts[11], "112", "113", "111", "112", 10000))

    result = simulate(bars, costs=zero_costs)
    assert result.rejected_order_count == 1
    assert result.orders[0].status == "rejected"
    assert result.open_quantity == 0


def test_liquidity_limits_apply_to_both_buys_and_sells_with_partial_fills(
    zero_costs: CostSchedule,
) -> None:
    bars, ts = _flat_warmup(10)
    # Signal at bar 10: close=110 -> approved qty = 5000 (risk 1% of 1M = 10,000; stop 2% = 2.20 -> 4545)
    bars.append(make_bar(ts[10], "100", "110.50", "99.50", "110", 5000))
    # Bar 11: volume=20000, participation=0.10 -> max buy = 2000 (partial fill!)
    bars.append(make_bar(ts[11], "110", "112", "109", "111", 20000))
    # Bar 12: close below SMA (say 100 -> wait SMA ~102, close 95 triggers sma_exit, stop at 107.8 -> stop hit!)
    # Let's trigger an sma_exit cleanly above stop_price (107.8): wait SMA rises if closes are high
    # Simpler: set stop_fraction=0.20 so stop is 88, then close at 95 triggers sma_exit
    bars.append(make_bar(ts[12], "111", "111", "94", "95", 10000))
    # Bar 13: zero volume -> cannot sell! Order stays open/deferred
    bars.append(make_bar(ts[13], "95", "96", "94", "95", 0))
    # Bar 14: volume=10000, participation=0.10 -> max sell = 1000 (partial exit! 1000 remain open)
    bars.append(make_bar(ts[14], "95", "96", "94", "95", 10000))
    # Bar 15: volume=20000, participation=0.10 -> max sell = 2000 -> fills remaining 1000!
    bars.append(make_bar(ts[15], "96", "97", "95", "96", 20000))

    limits = RiskLimits(
        risk_fraction=Decimal("0.10"),
        stop_fraction=Decimal("0.20"),
        max_daily_loss_fraction=Decimal("0.50"),
        max_drawdown_fraction=Decimal("0.50"),
        max_open_positions=3,
        max_orders_per_run=10,
        kill_switch=False,
    )
    result = simulate(
        bars,
        limits=limits,
        costs=zero_costs,
        volume_participation=Decimal("0.10"),
    )

    buy_order = result.orders[0]
    assert buy_order.side == "buy"
    assert buy_order.status == "partial"
    assert buy_order.filled_quantity == 2000
    assert buy_order.requested_quantity == 4545
    assert "approved 4545" in result.trades[0].explanation
    assert "filled 2000" in result.trades[0].explanation

    sell_orders = [o for o in result.orders if o.side == "sell"]
    assert len(sell_orders) == 2
    assert sell_orders[0].status == "partial"
    assert sell_orders[0].filled_quantity == 1000
    assert sell_orders[1].status == "filled"
    assert sell_orders[1].filled_quantity == 1000
    assert result.open_quantity == 0
    assert result.partial_order_count == 2
    assert result.realized_pnl == Decimal("-29000.00")


def test_open_position_accounting_and_pending_expiration(zero_costs: CostSchedule) -> None:
    bars, ts = _flat_warmup(10)
    # Bar 10: bullish cross
    bars.append(make_bar(ts[10], "100", "110.50", "99.50", "110", 5000))
    # Bar 11: fill at 110, closes at 115
    bars.append(make_bar(ts[11], "110", "116", "109", "115", 100000))

    limits = RiskLimits.demo_defaults()
    result = simulate(
        bars,
        limits=limits,
        costs=zero_costs,
        target_fraction=Decimal("0.10"),
    )
    assert result.open_position_count == 1
    assert result.open_quantity == 4545
    assert result.average_entry_price == Decimal("110.0000")
    assert result.current_market_price == Decimal("115.0000")
    assert result.stop_loss_price == Decimal("107.8000")
    assert result.target_price == Decimal("121.0000")
    assert result.unrealized_pnl == Decimal("22725.00")
    assert result.total_equity == result.available_cash + Decimal("115") * 4545

    # Pending order on final bar expires explicitly
    bars_exp, ts_exp = _flat_warmup(10)
    bars_exp.append(make_bar(ts_exp[10], "100", "110.50", "99.50", "110", 5000))
    exp_res = simulate(bars_exp, limits=limits, costs=zero_costs)
    assert exp_res.expired_order_count == 1
    assert exp_res.orders[-1].status == "expired"


def test_conservative_intrabar_execution_when_both_stop_and_target_crossed(
    zero_costs: CostSchedule,
) -> None:
    bars, ts = _flat_warmup(10)
    bars.append(make_bar(ts[10], "100", "110.50", "99.50", "110", 5000))
    # Entry at 110 (stop=107.80, target=114.40)
    bars.append(make_bar(ts[11], "110", "111", "109", "110.5", 100000))
    # Next candle crosses BOTH stop (107.80) AND target (114.40): conservative assumes stop first
    bars.append(make_bar(ts[12], "110.5", "116", "106", "115", 100000))

    result = simulate(
        bars,
        costs=zero_costs,
        target_fraction=Decimal("0.04"),
    )
    assert len(result.trades) == 1
    assert result.trades[0].exit_reason == "stop"
    assert result.trades[0].exit_price == "107.8000"


def test_target_hit_and_stop_gap_and_no_same_bar_reentry(zero_costs: CostSchedule) -> None:
    bars, ts = _flat_warmup(10)
    bars.append(make_bar(ts[10], "100", "110.50", "99.50", "110", 5000))
    # Entry at 110, stop=107.80, target=114.40; closes below SMA to schedule sma_exit?
    # Wait: close=110.2 is above SMA (~101), so let's hit target on bar 12 cleanly!
    bars.append(make_bar(ts[11], "110", "111", "109", "110.2", 100000))
    bars.append(make_bar(ts[12], "110.2", "115", "109.5", "115", 100000))

    target_res = simulate(bars, costs=zero_costs, target_fraction=Decimal("0.04"))
    assert len(target_res.trades) == 1
    assert target_res.trades[0].exit_reason == "target"
    assert target_res.trades[0].exit_price == "114.4000"

    # Now test NO same-bar re-entry after open sma_exit
    bars2, ts2 = _flat_warmup(10)
    bars2.append(make_bar(ts2[10], "100", "110.50", "99.50", "110", 5000))
    # Fill at 110; bar 11 drops below SMA (say 100 -> wait with 20% stop=88, close=100 < SMA~101)
    bars2.append(make_bar(ts2[11], "110", "110.5", "99", "100", 100000))
    # Bar 12 exits at open (100) via sma_exit AND closes sharply up above SMA with huge volume!
    # Must NOT trigger a new buy signal on the exit bar itself.
    bars2.append(make_bar(ts2[12], "100", "125", "99", "124", 500000))
    limits = RiskLimits(
        risk_fraction=Decimal("0.01"),
        stop_fraction=Decimal("0.20"),
        max_daily_loss_fraction=Decimal("0.50"),
        max_drawdown_fraction=Decimal("0.50"),
        max_open_positions=3,
        max_orders_per_run=10,
        kill_switch=False,
    )
    reentry_res = simulate(bars2, limits=limits, costs=zero_costs)
    assert len(reentry_res.trades) == 1
    assert reentry_res.entry_order_count == 1
    assert len(reentry_res.risk_events) == 1


def test_no_lookahead_bias_and_duplicate_seen_signal_blocking(zero_costs: CostSchedule) -> None:
    bars, ts = _flat_warmup(10)
    bars.append(make_bar(ts[10], "100", "110.50", "99.50", "110", 5000))
    bars.append(make_bar(ts[11], "110", "112", "109", "111", 100000))
    bars.append(make_bar(ts[12], "111", "112", "109", "111", 100000))

    bars_alt = list(bars)
    bars_alt[-1] = make_bar(ts[12], "111", "200", "50", "60", 999999)

    r1 = simulate(bars, costs=zero_costs)
    r2 = simulate(bars_alt, costs=zero_costs)
    # Signal, risk approval, and entry fill on bars 10-11 must be identical regardless of bar 12
    assert r1.risk_events[0] == r2.risk_events[0]
    assert r1.orders[0] == r2.orders[0]

    # Pre-seeded seen_signals triggers duplicate signal rejection even with clean data
    dup_id = make_signal_id("sample_sma_volume", "TEST", "SAMPLE", "1d", ts[10])
    r_dup = simulate(bars, costs=zero_costs, seen_signals={dup_id})
    assert len(r_dup.risk_events) == 1
    assert r_dup.risk_events[0].verdict == "rejected"
    assert "signal" in r_dup.risk_events[0].reason
    assert r_dup.entry_order_count == 0


def test_stop_gap_target_gap_and_zero_volume_buy_rejection(zero_costs: CostSchedule) -> None:
    # 1) stop_gap fills at open below stop price
    bars, ts = _flat_warmup(10)
    bars.append(make_bar(ts[10], "100", "110.50", "99.50", "110", 5000))
    bars.append(make_bar(ts[11], "110", "111", "109", "110.5", 100000))
    bars.append(make_bar(ts[12], "102", "103", "101", "102", 100000))
    res_gap = simulate(bars, costs=zero_costs)
    assert res_gap.trades[0].exit_reason == "stop_gap"
    assert res_gap.trades[0].exit_price == "102.0000"

    # 2) target_gap fills at open above target price
    bars_tg, ts_tg = _flat_warmup(10)
    bars_tg.append(make_bar(ts_tg[10], "100", "110.50", "99.50", "110", 5000))
    bars_tg.append(make_bar(ts_tg[11], "110", "111", "109", "110.5", 100000))
    bars_tg.append(make_bar(ts_tg[12], "120", "121", "119", "120", 100000))
    res_tgap = simulate(bars_tg, costs=zero_costs, target_fraction=Decimal("0.05"))
    assert res_tgap.trades[0].exit_reason == "target_gap"
    assert res_tgap.trades[0].exit_price == "120.0000"

    # 3) zero-volume next bar rejects entry cleanly
    bars_zv, ts_zv = _flat_warmup(10)
    bars_zv.append(make_bar(ts_zv[10], "100", "110.50", "99.50", "110", 5000))
    bars_zv.append(make_bar(ts_zv[11], "110", "111", "109", "110", 0))
    res_zv = simulate(bars_zv, costs=zero_costs)
    assert res_zv.rejected_order_count == 1
    assert res_zv.open_quantity == 0


def test_intraday_daily_loss_blocks_then_resets_next_kolkata_session_while_drawdown_persists(
    zero_costs: CostSchedule,
) -> None:
    # Two intraday 1h bars on Jan 15: lose > 2% on first trade -> second signal same day rejected.
    # Next session on Jan 16: daily loss resets so signal is approved (total drawdown < 10%).
    bars = [
        make_bar(f"2024-01-{d:02d}T09:15:00+05:30", "100", "100.5", "99.5", "100", 1000, timeframe="1h")
        for d in range(1, 6)
    ] + [
        make_bar(f"2024-01-{d:02d}T10:15:00+05:30", "100", "100.5", "99.5", "100", 1000, timeframe="1h")
        for d in range(1, 6)
    ]
    # Ensure strictly sorted timestamps for warmup (10 bars from Jan 1..5 at 09:15 & 10:15)
    bars.sort(key=lambda b: b.bar_time)
    # Add missing intermediate weekdays? Use Jan 8..Jan 12 + Jan 15..16 cleanly
    ts_base = [
        f"2024-01-{d:02d}T09:15:00+05:30" for d in (1, 2, 3, 4, 5, 8, 9, 10, 11, 12)
    ]
    bars = [make_bar(t, "100", "100.5", "99.5", "100", 1000, timeframe="1h") for t in ts_base]
    # Jan 15 09:15 -> signal 1 (close 110)
    bars.append(make_bar("2024-01-15T09:15:00+05:30", "100", "110.5", "99.5", "110", 5000, timeframe="1h"))
    # Jan 15 10:15 -> enters at 110, gaps/drops to stop at 107.8 -> wait 2.20*4545 = -10k (1%).
    # Use stop_fraction=0.05, risk=0.05 -> potential ~5% > 2% daily limit!
    bars.append(make_bar("2024-01-15T10:15:00+05:30", "110", "110.5", "100", "100", 100000, timeframe="1h"))
    # Jan 15 11:15 -> resets SMA flat below 100? Actually SMA(10) ~ 101; close 95 then 105 crosses above!
    bars.append(make_bar("2024-01-15T11:15:00+05:30", "100", "100.5", "94.5", "95", 1000, timeframe="1h"))
    bars.append(make_bar("2024-01-15T12:15:00+05:30", "95", "112", "94.5", "111", 50000, timeframe="1h"))
    # Jan 16 09:15 (new Asia/Kolkata day!) -> flat bar, then 10:15 crosses above SMA again!
    bars.append(make_bar("2024-01-16T09:15:00+05:30", "95", "95.5", "94.5", "95", 1000, timeframe="1h"))
    bars.append(make_bar("2024-01-16T10:15:00+05:30", "95", "112", "94.5", "111", 50000, timeframe="1h"))
    bars.append(make_bar("2024-01-16T11:15:00+05:30", "111", "112", "110", "111", 50000, timeframe="1h"))

    limits = RiskLimits(
        risk_fraction=Decimal("0.03"),
        stop_fraction=Decimal("0.05"),
        max_daily_loss_fraction=Decimal("0.02"),
        max_drawdown_fraction=Decimal("0.10"),
        max_open_positions=3,
        max_orders_per_run=10,
        kill_switch=False,
    )
    res = simulate(bars, limits=limits, costs=zero_costs)
    # Signal 1 (Jan 15 09:15): approved (loses ~30,000 = 3% > 2% daily loss limit)
    # Signal 2 (Jan 15 12:15): rejected due to maximum daily loss reached
    # Signal 3 (Jan 16 10:15): approved because daily baseline reset on Jan 16 and drawdown (~3% < 10%)
    assert len(res.risk_events) == 3
    assert res.risk_events[0].verdict == "approved"
    assert res.risk_events[1].verdict == "rejected"
    assert "daily loss" in res.risk_events[1].reason
    assert res.risk_events[2].verdict == "approved"


def test_linear_window_handles_large_series_fast(zero_costs: CostSchedule) -> None:
    ts = _weekday_timestamps(1000)
    bars = [make_bar(t, "100", "101", "99", "100", 1000) for t in ts]
    res = simulate(bars, costs=zero_costs)
    assert res.data_issues == []
    assert res.total_equity == Decimal("1000000.00")


def test_simulator_safely_handles_corrupt_nan_bar_without_crashing(zero_costs: CostSchedule) -> None:
    bars, ts = _flat_warmup(10)
    bars.append(make_bar(ts[10], open_=Decimal("NaN"), quality_status="ok"))
    res = simulate(bars, costs=zero_costs)
    assert res.data_issues != []
    assert res.open_quantity == 0
    assert res.total_equity == Decimal("1000000.00")


def test_aud_maj_02_simulator_check_missing_sessions_and_extra_issues(
    zero_costs: CostSchedule,
    sample_csv_path: Path,
) -> None:
    # 1. Existing callers omit new params and get bit-for-bit identical deterministic output.
    baseline_res = simulate(load_sample_bars(sample_csv_path))
    assert baseline_res.data_issues == []
    assert baseline_res.ending_cash == Decimal("989260.67")
    assert len(baseline_res.trades) == 1

    # 2. Naive weekday gap check flags Republic Day (Fri 2024-01-26) by default,
    #    while check_missing_sessions=False matches explicit holidays={2024-01-26} identically.
    warmup_dates = [
        date(2024, 1, d) for d in (12, 15, 16, 17, 18, 19, 22, 23, 24, 25)
    ]
    bars = [
        make_bar(f"{d.isoformat()}T09:15:00+05:30", "100", "100.5", "99.5", "100", 1000)
        for d in warmup_dates
    ]
    # Skip Fri 2024-01-26 (verified exchange holiday), then cross above SMA on Mon Jan 29 and enter Jan 30.
    bars.append(make_bar("2024-01-29T09:15:00+05:30", "100", "110.5", "99.5", "110", 5000))
    bars.append(make_bar("2024-01-30T09:15:00+05:30", "110", "111.0", "109.5", "110.5", 10000))

    default_res = simulate(bars, costs=zero_costs)
    assert default_res.data_issues == ["missing trading sessions: 2024-01-26"]
    assert default_res.risk_events[0].verdict == "rejected"
    assert default_res.entry_order_count == 0

    holiday_aware_res = simulate(bars, costs=zero_costs, holidays={date(2024, 1, 26)})
    cal_validated_res = simulate(bars, costs=zero_costs, check_missing_sessions=False)
    assert cal_validated_res.data_issues == []
    assert cal_validated_res.entry_order_count == 1
    assert cal_validated_res.ending_cash == holiday_aware_res.ending_cash
    assert cal_validated_res.open_quantity == holiday_aware_res.open_quantity
    assert cal_validated_res.total_equity == holiday_aware_res.total_equity

    # 3. extra_data_issues preserves caller calendar findings (deduplicated, strips blanks) and blocks entry.
    with_extra = simulate(
        bars,
        costs=zero_costs,
        check_missing_sessions=False,
        extra_data_issues=[
            "missing trading sessions: 2024-01-25",
            "  ",
            "missing trading sessions: 2024-01-25",
        ],
    )
    assert with_extra.data_issues == ["missing trading sessions: 2024-01-25"]
    assert with_extra.risk_events[0].verdict == "rejected"
    assert with_extra.entry_order_count == 0

    # 4. Other quality checks (duplicate timestamps, OHLCV errors, bad status) still run with check_missing_sessions=False.
    dup_bars = list(bars) + [make_bar("2024-01-30T09:15:00+05:30", "110", "111", "109", "110", 5000)]
    dup_res = simulate(dup_bars, costs=zero_costs, check_missing_sessions=False)
    assert any(i.startswith("duplicate timestamps:") for i in dup_res.data_issues)
    assert dup_res.entry_order_count == 0

    bad_status_bars = list(bars[:-1]) + [
        make_bar("2024-01-30T09:15:00+05:30", "110", "111", "109", "110", 5000, quality_status="corrupt")
    ]
    bad_res = simulate(bad_status_bars, costs=zero_costs, check_missing_sessions=False)
    assert any(i.startswith("invalid bars:") for i in bad_res.data_issues)
    assert bad_res.entry_order_count == 0
