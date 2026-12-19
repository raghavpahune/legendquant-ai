"""Unit tests for quantitative indicators, causal Strategy Framework, and registry."""

from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

from app.market_data.bars import Bar
from app.strategies.framework import (
    RuleCheck,
    SignalAction,
    StrategyEvaluationInput,
)
from app.strategies.indicators import (
    average_percentage_range,
    compute_rs_percentile,
    exponential_moving_average,
    highest_high_prior,
    percentage_return,
    rolling_high,
    rolling_low,
    simple_moving_average,
    simple_moving_average_series,
    weighted_relative_strength_return,
)
from app.strategies.legends import LEGEND_STATUS, run_legend
from app.strategies.registry import (
    get_strategy,
    is_strategy_implemented,
    list_strategy_metadata,
)
from app.strategies.sample_sma import SampleSmaVolumeStrategy, bullish_cross


def _make_bars(
    closes: list[Decimal],
    *,
    volumes: list[int] | None = None,
    symbol: str = "TEST",
    exchange: str = "NSE",
    timeframe: str = "1d",
) -> list[Bar]:
    start = datetime(2024, 1, 1, 9, 15, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    out: list[Bar] = []
    for idx, c in enumerate(closes):
        vol = volumes[idx] if volumes is not None else 10_000
        out.append(
            Bar(
                symbol=symbol,
                exchange=exchange,
                timeframe=timeframe,
                bar_time=(start + timedelta(days=idx)).isoformat(),
                open=c,
                high=c + Decimal("2"),
                low=max(Decimal("1"), c - Decimal("2")),
                close=c,
                volume=vol,
                source="historical_import",
                quality_status="ok",
            )
        )
    return out


def test_decimal_indicators_reject_floats_and_compute_exact_values() -> None:
    vals = [Decimal("10"), Decimal("20"), Decimal("30"), Decimal("40")]
    assert simple_moving_average(vals, 2) == Decimal("35")
    assert simple_moving_average_series(vals, 2) == [
        None,
        Decimal("15"),
        Decimal("25"),
        Decimal("35"),
    ]
    ema = exponential_moving_average(vals, 2)
    assert ema is not None
    assert rolling_high(vals, 3) == Decimal("40")
    assert rolling_low(vals, 3) == Decimal("20")
    assert percentage_return(Decimal("100"), Decimal("125")) == Decimal("0.25")
    assert percentage_return(Decimal("0"), Decimal("125")) is None

    with pytest.raises(TypeError, match="binary float"):
        simple_moving_average([Decimal("10"), 20.5], 2)  # type: ignore[list-item]

    rs_pct = compute_rs_percentile(
        Decimal("0.30"),
        [Decimal("-0.10"), Decimal("0.05"), Decimal("0.20"), Decimal("0.30"), Decimal("0.50")],
    )
    assert rs_pct == Decimal("79.20")

    closes_252 = [Decimal("100") + Decimal(i) * Decimal("0.5") for i in range(252)]
    w_ret = weighted_relative_strength_return(closes_252)
    assert w_ret is not None and w_ret > Decimal("0")
    assert weighted_relative_strength_return(closes_252[:-1]) is None

    bars = _make_bars([Decimal("100"), Decimal("105"), Decimal("103"), Decimal("110")])
    assert average_percentage_range(bars, 2) is not None
    assert highest_high_prior(bars, 3) == Decimal("107")  # excludes bars[-1] high (112)


def test_sample_sma_strategy_parity_and_lifecycle() -> None:
    closes = [Decimal("100")] * 10 + [Decimal("112"), Decimal("115"), Decimal("90")]
    vols = [1000] * 10 + [5000, 1200, 3000]
    bars = _make_bars(closes, volumes=vols)

    strat = SampleSmaVolumeStrategy()
    assert bullish_cross(bars[:11]) is True

    buy_res = strat.evaluate(StrategyEvaluationInput(bars=bars, eval_index=10))
    assert buy_res.action == SignalAction.BUY
    assert buy_res.entry_conditions_met is True
    assert buy_res.stop_loss_price is not None
    assert buy_res.sizing_inputs is not None
    assert buy_res.sizing_inputs.stop_loss_price < Decimal("112")
    assert buy_res.metadata.live_trading_enabled is False

    hold_res = strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            eval_index=11,
            has_open_position=True,
            open_entry_price=Decimal("112"),
            open_stop_price=buy_res.stop_loss_price,
        )
    )
    assert hold_res.action == SignalAction.HOLD

    sell_res = strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            eval_index=12,
            has_open_position=True,
            open_entry_price=Decimal("112"),
            open_stop_price=buy_res.stop_loss_price,
        )
    )
    assert sell_res.action == SignalAction.SELL
    assert sell_res.exit_conditions_met is True


def test_framework_validates_corrupt_inputs_insufficient_bars_and_duplicates() -> None:
    strat = SampleSmaVolumeStrategy()

    # Empty
    res_empty = strat.evaluate(StrategyEvaluationInput(bars=[]))
    assert res_empty.action == SignalAction.NO_SIGNAL
    assert res_empty.data_issues

    # Insufficient history
    short_bars = _make_bars([Decimal("100")] * 5)
    res_short = strat.evaluate(StrategyEvaluationInput(bars=short_bars))
    assert res_short.action == SignalAction.NO_SIGNAL
    assert "insufficient historical data" in res_short.explanation

    # NaN price rejected safely
    bars = _make_bars([Decimal("100")] * 12)
    bad_nan = list(bars)
    bad_nan[5] = Bar(
        symbol="TEST",
        exchange="NSE",
        timeframe="1d",
        bar_time=bad_nan[5].bar_time,
        open=Decimal("NaN"),
        high=Decimal("102"),
        low=Decimal("98"),
        close=Decimal("100"),
        volume=1000,
        source="historical_import",
        quality_status="ok",
    )
    res_nan = strat.evaluate(StrategyEvaluationInput(bars=bad_nan))
    assert res_nan.action == SignalAction.NO_SIGNAL
    assert any("non_finite_price" in msg for msg in res_nan.data_issues)

    # Duplicate bar timestamps across equivalent timezone offsets
    bad_dup = list(bars)
    utc_equiv = datetime.fromisoformat(bad_dup[4].bar_time).astimezone(timezone.utc).isoformat()
    bad_dup[5] = Bar(
        symbol="TEST",
        exchange="NSE",
        timeframe="1d",
        bar_time=utc_equiv,
        open=Decimal("100"),
        high=Decimal("102"),
        low=Decimal("98"),
        close=Decimal("100"),
        volume=1000,
        source="historical_import",
        quality_status="ok",
    )
    res_dup_ts = strat.evaluate(StrategyEvaluationInput(bars=bad_dup))
    assert res_dup_ts.action == SignalAction.NO_SIGNAL
    assert any("duplicate timestamps" in msg for msg in res_dup_ts.data_issues)

    # Mixed symbol series rejected
    mixed = list(bars)
    mixed[3] = Bar(
        symbol="OTHER",
        exchange="NSE",
        timeframe="1d",
        bar_time=mixed[3].bar_time,
        open=Decimal("100"),
        high=Decimal("102"),
        low=Decimal("98"),
        close=Decimal("100"),
        volume=1000,
        source="historical_import",
        quality_status="ok",
    )
    res_mixed = strat.evaluate(StrategyEvaluationInput(bars=mixed))
    assert res_mixed.action == SignalAction.NO_SIGNAL

    # Duplicate signal identity prevented
    first = strat.evaluate(StrategyEvaluationInput(bars=bars, eval_index=11))
    blocked = strat.evaluate(
        StrategyEvaluationInput(
            bars=bars,
            eval_index=11,
            seen_signal_ids=frozenset({first.signal_id}),
        )
    )
    assert blocked.action == SignalAction.NO_SIGNAL
    assert blocked.is_duplicate is True


def test_anti_lookahead_future_bar_mutation_cannot_affect_past_signal() -> None:
    closes = [Decimal("100")] * 10 + [Decimal("112"), Decimal("50"), Decimal("40")]
    vols = [1000] * 10 + [5000, 999_999, 999_999]
    bars_a = _make_bars(closes, volumes=vols)

    # Mutate future bars 11 and 12 drastically
    closes_mut = [Decimal("100")] * 10 + [Decimal("112"), Decimal("999"), Decimal("1")]
    vols_mut = [1000] * 10 + [5000, 1, 1]
    bars_b = _make_bars(closes_mut, volumes=vols_mut)

    strat = SampleSmaVolumeStrategy()
    res_a = strat.evaluate(StrategyEvaluationInput(bars=bars_a, eval_index=10))
    res_b = strat.evaluate(StrategyEvaluationInput(bars=bars_b, eval_index=10))
    assert res_a == res_b


def test_registry_and_legend_honesty_contract() -> None:
    assert is_strategy_implemented("minervini") is True
    assert is_strategy_implemented("oneil") is True
    assert is_strategy_implemented("weinstein") is True
    assert is_strategy_implemented("sample_sma_volume") is True
    assert is_strategy_implemented("buffett") is False

    meta_codes = {m.code for m in list_strategy_metadata()}
    assert meta_codes == {"minervini", "oneil", "weinstein", "sample_sma_volume"}
    assert all(m.live_trading_enabled is False for m in list_strategy_metadata())

    for impl in ("minervini", "oneil", "weinstein"):
        assert LEGEND_STATUS[impl] == "IMPLEMENTED"
    for unimpl in ("ryan", "seykota", "buffett", "dalio"):
        assert LEGEND_STATUS[unimpl] == "NOT_IMPLEMENTED"
        with pytest.raises(NotImplementedError):
            run_legend(unimpl)

    with pytest.raises(KeyError):
        run_legend("nonexistent_investor")
    with pytest.raises(ValueError, match="not implemented"):
        get_strategy("buffett")
