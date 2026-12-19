"""Comprehensive Phase 4G-1B tests for incremental indicator equivalence & research engine optimization."""

from datetime import date, datetime, timedelta
from decimal import Decimal
import math
import os
from pathlib import Path
import subprocess
import sys
import time
from unittest.mock import patch

from app.market_data.bars import Bar
from app.market_data.calendar import KNOWN_NSE_BSE_HOLIDAYS, MARKET_TZ
from app.market_data.corporate_actions import CorporateActionInput
from app.research import (
    compare_strategies,
    get_research_strategy,
    run_research_backtest,
    run_walk_forward_validation,
)
from app.strategies.framework import (
    FundamentalSnapshot,
    StrategyEvaluationInput,
    _CausalBarPrefixView,
)
from app.strategies.indicators import (
    atr_decimal,
    atr_decimal_series,
    average_percentage_range,
    average_percentage_range_series,
    bollinger_zscore,
    bollinger_zscore_series,
    highest_high_prior,
    highest_high_prior_series,
    lowest_low_prior,
    lowest_low_prior_series,
    mansfield_relative_strength,
    mansfield_relative_strength_series,
    relative_volume,
    relative_volume_series,
    rolling_high,
    rolling_high_series,
    rolling_low,
    rolling_low_series,
    rsi_wilder,
    rsi_wilder_series,
    simple_moving_average,
    simple_moving_average_series,
    weighted_relative_strength_return,
    weighted_relative_strength_return_series,
)


def _gen_series(symbol: str, count: int = 340, phase: float = 0.0) -> list[Bar]:
    bars: list[Bar] = []
    cur = date(2023, 1, 2)
    while len(bars) < count:
        if cur.weekday() < 5 and cur not in KNOWN_NSE_BSE_HOLIDAYS:
            i = len(bars)
            px = Decimal(f"{500.0 + i * 0.9 + math.sin(i / 8.0 + phase) * 22.0:.4f}")
            o = (px * Decimal("0.996")).quantize(Decimal("0.0001"))
            h = (px * Decimal("1.015")).quantize(Decimal("0.0001"))
            l = (px * Decimal("0.985")).quantize(Decimal("0.0001"))
            bars.append(
                Bar(
                    symbol=symbol,
                    exchange="NSE",
                    timeframe="1d",
                    bar_time=datetime(cur.year, cur.month, cur.day, 9, 15, tzinfo=MARKET_TZ).isoformat(),
                    open=o,
                    high=max(o, h, l, px),
                    low=min(o, h, l, px),
                    close=px,
                    volume=300_000 + (i % 13) * 45_000,
                    source="historical_csv",
                    quality_status="ok",
                )
            )
        cur += timedelta(days=1)
    return bars


def test_standalone_research_package_import_has_no_circular_dependency() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    env = os.environ.copy()
    env["PYTHONPATH"] = str(repo_root / "backend")
    proc = subprocess.run(
        [sys.executable, "-c", "import app.research; print(len(app.research.RESEARCH_CATEGORIES))"],
        cwd=str(repo_root),
        env=env,
        capture_output=True,
        text=True,
        check=True,
    )
    assert proc.stdout.strip() == "7"


def test_incremental_series_indicators_match_scalar_prefix_bar_for_bar() -> None:
    bars = _gen_series("EQ1", count=320)
    bench = _gen_series("NIFTY50", count=320, phase=1.1)
    closes = [b.close for b in bars]
    highs = [b.high for b in bars]
    lows = [b.low for b in bars]

    sma_s = simple_moving_average_series(closes, 20)
    rh_s = rolling_high_series(highs, 25)
    rl_s = rolling_low_series(lows, 25)
    hh_p = highest_high_prior_series(bars, 15)
    ll_p = lowest_low_prior_series(bars, 15)
    rsi_s = rsi_wilder_series(closes, 14)
    atr_s = atr_decimal_series(bars, 14)
    bb_s = bollinger_zscore_series(closes, 20)
    rv_s = relative_volume_series(bars, 20)
    wrs_s = weighted_relative_strength_return_series(closes)
    apr_s = average_percentage_range_series(bars, 10)
    mrs_s = mansfield_relative_strength_series(bars, bench, period=60)

    for t in range(len(bars)):
        assert sma_s[t] == simple_moving_average(closes[: t + 1], 20)
        assert rh_s[t] == rolling_high(highs[: t + 1], 25)
        assert rl_s[t] == rolling_low(lows[: t + 1], 25)
        assert hh_p[t] == highest_high_prior(bars[: t + 1], 15)
        assert ll_p[t] == lowest_low_prior(bars[: t + 1], 15)
        assert rsi_s[t] == rsi_wilder(closes[: t + 1], 14)
        assert atr_s[t] == atr_decimal(bars[: t + 1], 14)
        assert bb_s[t] == bollinger_zscore(closes[: t + 1], 20)
        assert rv_s[t] == relative_volume(bars[: t + 1], 20)
        assert wrs_s[t] == weighted_relative_strength_return(closes[: t + 1])
        ref_apr = average_percentage_range(bars[: t + 1], 10)
        if apr_s[t] is None or ref_apr is None:
            assert apr_s[t] == ref_apr
        else:
            # Running-sum vs per-slice sum may differ by <= 1 ULP in the 28th Decimal digit
            assert abs(apr_s[t] - ref_apr) <= Decimal("1E-24")
        assert mrs_s[t] == mansfield_relative_strength(bars[: t + 1], bench[: t + 1], period=60)

    # Constant flat closes (prime window period=7) must preserve exact zero variance -> None (no FP ghost division)
    flat_closes = [Decimal("123.4500")] * 20
    assert bollinger_zscore_series(flat_closes, period=7) == [None] * 20


def test_mansfield_rs_series_day_fallback_with_mixed_hhmm_offsets() -> None:
    asset = _gen_series("EQ_A", count=90)
    bench_shifted = [
        Bar(
            symbol="NIFTY50",
            exchange="NSE",
            timeframe="1d",
            bar_time=b.bar_time.replace("T09:15:00+05:30", "T15:30:00+05:30"),
            open=b.open,
            high=b.high,
            low=b.low,
            close=b.close * Decimal("20"),
            volume=b.volume,
            source=b.source,
            quality_status=b.quality_status,
        )
        for b in asset
    ]
    series = mansfield_relative_strength_series(asset, bench_shifted, period=30)
    for t in range(30, len(asset)):
        # Causal benchmark stops on t (or before t)
        assert series[t] == mansfield_relative_strength(asset[: t + 1], bench_shifted[: t + 1], period=30)


def test_backtest_optimized_precompute_matches_scalar_fallback_across_all_strategies() -> None:
    bars_map = {
        "AAA@NSE": _gen_series("AAA", count=340, phase=0.2),
        "BBB@NSE": _gen_series("BBB", count=340, phase=0.9),
        "CCC@NSE": _gen_series("CCC", count=340, phase=1.7),
    }
    bench = _gen_series("NIFTY50", count=340, phase=0.0)
    pit_fund = {
        sym: FundamentalSnapshot(
            quarterly_eps_growth=Decimal("0.35"),
            annual_eps_growth=Decimal("0.32"),
            quarterly_sales_growth=Decimal("0.28"),
            institutional_holders_count=45,
            institutional_ownership_pct=Decimal("22.5"),
            institutional_holders_change=3,
        )
        for sym in bars_map
    }

    for code in (
        "minervini",
        "weinstein",
        "oneil",
        "quant_momentum",
        "quant_mean_reversion",
        "quant_multifactor",
        "sample_sma_volume",
    ):
        opt_res = run_research_backtest(
            strategy_code=code,
            bars_by_symbol=bars_map,
            benchmark_bars=bench,
            fundamentals_by_symbol=pit_fund if code == "oneil" else None,
        )
        strat = get_research_strategy(code)
        with patch.object(type(strat), "precompute_series", return_value=[]):
            ref_res = run_research_backtest(
                strategy_code=code,
                bars_by_symbol=bars_map,
                benchmark_bars=bench,
                fundamentals_by_symbol=pit_fund if code == "oneil" else None,
            )

        assert opt_res.ending_equity == ref_res.ending_equity, f"Equity mismatch on {code}"
        assert opt_res.metrics == ref_res.metrics, f"Metrics mismatch on {code}"
        assert opt_res.trades == ref_res.trades, f"Trades mismatch on {code}"
        assert opt_res.equity_curve == ref_res.equity_curve, f"Equity curve mismatch on {code}"


def test_causal_prefix_view_corporate_actions_walkforward_and_no_lookahead() -> None:
    bars = _gen_series("SPLITCO", count=320)
    bench = _gen_series("NIFTY50", count=320, phase=0.4)

    # _CausalBarPrefixView strictly blocks reading any future bar > eval_index
    view = _CausalBarPrefixView(bars, 100)
    assert len(view) == 101
    assert view[-1] == bars[100]
    assert len(view[-10:]) == 10
    try:
        _ = view[101]
        raise AssertionError("Should not reach past eval_index")
    except IndexError:
        pass

    # Mutating future bars after cutoff t=270 cannot change past equity/trades up to t=270
    cutoff_date = date.fromisoformat(bars[270].bar_time[:10])
    truncated_res = run_research_backtest(
        strategy_code="quant_multifactor",
        bars_by_symbol={"SPLITCO@NSE": bars[:271], "AAA@NSE": _gen_series("AAA", count=320)[:271]},
        benchmark_bars=bench[:271],
        end_date=cutoff_date,
    )
    shocked_bars = list(bars)
    for i in range(271, len(shocked_bars)):
        b = shocked_bars[i]
        shocked_bars[i] = Bar(
            symbol=b.symbol,
            exchange=b.exchange,
            timeframe=b.timeframe,
            bar_time=b.bar_time,
            open=Decimal("5.0000"),
            high=Decimal("6.0000"),
            low=Decimal("4.0000"),
            close=Decimal("5.5000"),
            volume=9_000_000,
            source=b.source,
            quality_status=b.quality_status,
        )
    future_mutated_res = run_research_backtest(
        strategy_code="quant_multifactor",
        bars_by_symbol={"SPLITCO@NSE": shocked_bars, "AAA@NSE": _gen_series("AAA", count=320)},
        benchmark_bars=bench,
        end_date=cutoff_date,
    )
    assert future_mutated_res.ending_equity == truncated_res.ending_equity
    assert future_mutated_res.trades == truncated_res.trades

    # Corporate actions, walk-forward embargo, comparison & determinism
    ex_d = date.fromisoformat(bars[280].bar_time[:10])
    ca_map = {
        "SPLITCO@NSE": [
            CorporateActionInput(
                action_id="ca-1",
                action_type="split",
                ex_date=ex_d,
                ratio_numerator=Decimal("2"),
                ratio_denominator=Decimal("1"),
            )
        ]
    }
    r1 = run_research_backtest(
        strategy_code="quant_momentum",
        bars_by_symbol={"SPLITCO@NSE": bars},
        benchmark_bars=bench,
        corporate_actions_by_symbol=ca_map,
        adjustment_mode="split_bonus",
    )
    r2 = run_research_backtest(
        strategy_code="quant_momentum",
        bars_by_symbol={"SPLITCO@NSE": bars},
        benchmark_bars=bench,
        corporate_actions_by_symbol=ca_map,
        adjustment_mode="split_bonus",
    )
    assert r1 == r2
    assert len(r1.applied_corporate_actions) == 1

    wf = run_walk_forward_validation(
        strategy_code="quant_momentum",
        bars_by_symbol={"SPLITCO@NSE": bars, "AAA@NSE": _gen_series("AAA", count=320)},
        benchmark_bars=bench,
        n_splits=3,
        embargo_bars=2,
    )
    assert wf.embargo_bars == 2
    assert len(wf.folds) >= 2

    cmp_res = compare_strategies(
        strategy_codes=("quant_momentum", "quant_mean_reversion", "minervini"),
        bars_by_symbol={"SPLITCO@NSE": bars, "AAA@NSE": _gen_series("AAA", count=320)},
        benchmark_bars=bench,
    )
    assert len(cmp_res.items) == 3


def test_multi_symbol_scaling_executes_within_linear_budget() -> None:
    universe = {f"SYM{i}@NSE": _gen_series(f"SYM{i}", count=450, phase=i * 0.4) for i in range(6)}
    bench = _gen_series("NIFTY50", count=450)
    t0 = time.perf_counter()
    res = run_research_backtest(
        strategy_code="quant_multifactor",
        bars_by_symbol=universe,
        benchmark_bars=bench,
    )
    elapsed_s = time.perf_counter() - t0
    assert res.bars_evaluated == 450
    assert elapsed_s < 5.0
