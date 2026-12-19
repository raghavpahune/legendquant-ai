"""Reproducible research engine & incremental indicator benchmark suite.

Usage (from repository root):
    .\\.venv\\Scripts\\python.exe scripts/benchmark_research.py --save .run/benchmark_baseline.json
    .\\.venv\\Scripts\\python.exe scripts/benchmark_research.py --compare .run/benchmark_baseline.json
"""

from __future__ import annotations

import argparse
from datetime import date, datetime, timedelta
from decimal import Decimal
import json
import math
from pathlib import Path
import platform
import sys
import time
import tracemalloc

REPO_ROOT = Path(__file__).resolve().parents[1]
BACKEND_DIR = REPO_ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import app.services  # noqa: E402, F401
from app.market_data.bars import Bar  # noqa: E402
from app.market_data.calendar import KNOWN_NSE_BSE_HOLIDAYS, MARKET_TZ  # noqa: E402
from app.research import (  # noqa: E402
    compare_strategies,
    run_research_backtest,
    run_walk_forward_validation,
)
from app.strategies.indicators import (  # noqa: E402
    atr_decimal,
    bollinger_zscore,
    mansfield_relative_strength,
    relative_volume,
    rolling_high,
    rolling_low,
    rsi_wilder,
    simple_moving_average,
    weighted_relative_strength_return,
)


def make_synthetic_dataset(
    *,
    num_symbols: int = 10,
    num_bars: int = 750,
    start_day: date = date(2022, 1, 3),
) -> tuple[dict[str, list[Bar]], list[Bar]]:
    """Generate deterministic NSE trading bars and aligned benchmark index without floats in outputs."""
    days: list[date] = []
    cur = start_day
    while len(days) < num_bars:
        if cur.weekday() < 5 and cur not in KNOWN_NSE_BSE_HOLIDAYS:
            days.append(cur)
        cur += timedelta(days=1)

    bars_by_symbol: dict[str, list[Bar]] = {}
    bench_bars: list[Bar] = []

    for idx, d in enumerate(days):
        ts = datetime(d.year, d.month, d.day, 9, 15, tzinfo=MARKET_TZ)
        b_px = Decimal(f"{18000.0 + idx * 7.5 + math.sin(idx / 19.0) * 260.0:.4f}")
        b_o = (b_px * Decimal("0.997")).quantize(Decimal("0.0001"))
        b_h = (b_px * Decimal("1.010")).quantize(Decimal("0.0001"))
        b_l = (b_px * Decimal("0.990")).quantize(Decimal("0.0001"))
        bench_bars.append(
            Bar(
                symbol="NIFTY50",
                exchange="NSE",
                timeframe="1d",
                bar_time=ts.isoformat(),
                open=b_o,
                high=max(b_o, b_h, b_l, b_px),
                low=min(b_o, b_h, b_l, b_px),
                close=b_px,
                volume=10_000_000 + (idx % 20) * 150_000,
                source="historical_csv",
                quality_status="ok",
            )
        )

    for s_idx in range(num_symbols):
        sym = f"EQ{(s_idx + 1):02d}"
        key = f"{sym}@NSE"
        series: list[Bar] = []
        phase = s_idx * 0.7
        slope = 0.75 + s_idx * 0.14
        base0 = 400.0 + s_idx * 65.0
        for idx, d in enumerate(days):
            ts = datetime(d.year, d.month, d.day, 9, 15, tzinfo=MARKET_TZ)
            wave = math.sin(idx / 9.0 + phase) * 28.0 + math.cos(idx / 23.0 + phase) * 18.0
            px = Decimal(f"{max(50.0, base0 + idx * slope + wave):.4f}")
            o = (px * Decimal("0.995")).quantize(Decimal("0.0001"))
            h = (px * Decimal("1.016")).quantize(Decimal("0.0001"))
            l = (px * Decimal("0.984")).quantize(Decimal("0.0001"))
            vol = 400_000 + (idx % 17) * 85_000 + (600_000 if idx % 15 == 0 else 0)
            series.append(
                Bar(
                    symbol=sym,
                    exchange="NSE",
                    timeframe="1d",
                    bar_time=ts.isoformat(),
                    open=o,
                    high=max(o, h, l, px),
                    low=min(o, h, l, px),
                    close=px,
                    volume=vol,
                    source="historical_csv",
                    quality_status="ok",
                )
            )
        bars_by_symbol[key] = series

    return bars_by_symbol, bench_bars


def run_benchmark() -> dict[str, object]:
    bars_10, bench_750 = make_synthetic_dataset(num_symbols=10, num_bars=750)
    first_bars = bars_10["EQ01@NSE"]
    closes = [b.close for b in first_bars]

    print("[benchmark] step 1/5: indicator loop (750 bars)...", file=sys.stderr, flush=True)
    # 1. Iterative prefix indicator loop (simulating per-bar indicator evaluation across 750 bars)
    t0 = time.perf_counter()
    ind_checksum: list[str] = []
    for i in range(len(first_bars)):
        b_pref = first_bars[: i + 1]
        c_pref = closes[: i + 1]
        ben_pref = bench_750[: i + 1]
        s200 = simple_moving_average(c_pref, 200)
        r14 = rsi_wilder(c_pref, 14)
        a14 = atr_decimal(b_pref, 14)
        z20 = bollinger_zscore(c_pref, 20)
        rh252 = rolling_high(c_pref, 252)
        rl252 = rolling_low(c_pref, 252)
        rv20 = relative_volume(b_pref, 20)
        wrs = weighted_relative_strength_return(c_pref)
        mrs, _ = mansfield_relative_strength(b_pref, ben_pref, period=252)
        if i == len(first_bars) - 1:
            ind_checksum = [
                str(s200),
                str(r14),
                str(a14),
                str(z20),
                str(rh252),
                str(rl252),
                str(rv20),
                str(wrs),
                str(mrs),
            ]
    ind_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    # 2. Multi-symbol scaling backtests (1, 5, 10 instruments x 750 bars)
    print(f"[benchmark] step 1 done ({ind_ms} ms); step 2/5: scaling (1,5,10)...", file=sys.stderr, flush=True)
    scaling: dict[str, dict[str, object]] = {}
    for count in (1, 5, 10):
        subset = {k: bars_10[k] for k in sorted(bars_10.keys())[:count]}
        t_start = time.perf_counter()
        res = run_research_backtest(
            strategy_code="quant_multifactor",
            bars_by_symbol=subset,
            benchmark_bars=bench_750,
        )
        elapsed_ms = round((time.perf_counter() - t_start) * 1000.0, 2)
        scaling[f"{count}_symbols"] = {
            "elapsed_ms": elapsed_ms,
            "ending_equity": str(res.ending_equity),
            "trade_count": res.metrics.trade_count,
            "total_return_pct": str(res.metrics.total_return_pct),
        }

    # Separate tracemalloc pass on 5 symbols x 750 bars so timing is unskewed
    bars_5 = {k: bars_10[k] for k in sorted(bars_10.keys())[:5]}
    tracemalloc.start()
    _ = run_research_backtest(
        strategy_code="quant_multifactor",
        bars_by_symbol=bars_5,
        benchmark_bars=bench_750,
    )
    _, peak_bytes_5 = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    scaling["5_symbols"]["peak_memory_mb"] = round(peak_bytes_5 / (1024 * 1024), 3)

    # 3. Individual strategy backtests on 5 symbols x 750 bars
    print("[benchmark] step 2 done; step 3/5: 5 strategies x 5x750...", file=sys.stderr, flush=True)
    strategy_results: dict[str, dict[str, object]] = {}
    for code in ("minervini", "weinstein", "quant_momentum", "quant_mean_reversion", "quant_multifactor"):
        t_start = time.perf_counter()
        res = run_research_backtest(
            strategy_code=code,
            bars_by_symbol=bars_5,
            benchmark_bars=bench_750,
        )
        strategy_results[code] = {
            "elapsed_ms": round((time.perf_counter() - t_start) * 1000.0, 2),
            "ending_equity": str(res.ending_equity),
            "trade_count": res.metrics.trade_count,
            "max_drawdown_pct": str(res.metrics.max_drawdown_pct),
        }

    # 4. Walk-forward execution (3 symbols x 500 bars, 3 splits)
    print("[benchmark] step 3 done; step 4/5: walk-forward 3x500...", file=sys.stderr, flush=True)
    bars_3_500 = {k: bars_10[k][:500] for k in sorted(bars_10.keys())[:3]}
    bench_500 = bench_750[:500]
    t_wf = time.perf_counter()
    wf = run_walk_forward_validation(
        strategy_code="quant_momentum",
        bars_by_symbol=bars_3_500,
        benchmark_bars=bench_500,
        n_splits=3,
        train_ratio=Decimal("0.70"),
        embargo_bars=1,
    )
    wf_ms = round((time.perf_counter() - t_wf) * 1000.0, 2)

    # 5. Strategy comparison (3 strategies across 4 symbols x 600 bars)
    print(f"[benchmark] step 4 done ({wf_ms} ms); step 5/5: comparison 3x4x600...", file=sys.stderr, flush=True)
    bars_4_600 = {k: bars_10[k][:600] for k in sorted(bars_10.keys())[:4]}
    bench_600 = bench_750[:600]
    t_cmp = time.perf_counter()
    cmp_res = compare_strategies(
        strategy_codes=("quant_momentum", "quant_mean_reversion", "minervini"),
        bars_by_symbol=bars_4_600,
        benchmark_bars=bench_600,
        benchmark_symbol="NIFTY50@NSE",
    )
    cmp_ms = round((time.perf_counter() - t_cmp) * 1000.0, 2)

    return {
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "processor": platform.processor() or "unknown",
        },
        "dataset": {
            "max_symbols": 10,
            "bars_per_symbol": 750,
            "total_symbol_bars": 7500,
        },
        "indicator_loop_750_ms": ind_ms,
        "indicator_final_checksum": ind_checksum,
        "scaling": scaling,
        "strategies_5x750": strategy_results,
        "walk_forward_3x500_ms": wf_ms,
        "walk_forward_oos_pct": str(wf.oos_combined_return_pct),
        "comparison_3x4x600_ms": cmp_ms,
        "comparison_returns": {it.strategy_code: str(it.total_return_pct) for it in cmp_res.items},
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--save", type=Path, default=None)
    parser.add_argument("--compare", type=Path, default=None)
    args = parser.parse_args()

    current = run_benchmark()
    if args.save is not None:
        args.save.parent.mkdir(parents=True, exist_ok=True)
        args.save.write_text(json.dumps(current, indent=2), encoding="utf-8")
        print(f"SAVED BENCHMARK -> {args.save}")

    if args.compare is not None:
        baseline = json.loads(args.compare.read_text(encoding="utf-8"))
        # Strict equivalence verification!
        assert current["indicator_final_checksum"] == baseline["indicator_final_checksum"], (
            f"Indicator mismatch: {current['indicator_final_checksum']} != {baseline['indicator_final_checksum']}"
        )
        for k, b_vals in baseline["scaling"].items():
            c_vals = current["scaling"][k]
            assert c_vals["ending_equity"] == b_vals["ending_equity"], f"Scaling equity mismatch on {k}"
            assert c_vals["trade_count"] == b_vals["trade_count"], f"Scaling trades mismatch on {k}"
        for code, b_vals in baseline["strategies_5x750"].items():
            c_vals = current["strategies_5x750"][code]
            assert c_vals["ending_equity"] == b_vals["ending_equity"], f"Strategy equity mismatch on {code}"
            assert c_vals["trade_count"] == b_vals["trade_count"], f"Strategy trades mismatch on {code}"
        assert current["walk_forward_oos_pct"] == baseline["walk_forward_oos_pct"]
        assert current["comparison_returns"] == baseline["comparison_returns"]

        print("=== BASELINE VS OPTIMIZED COMPARISON ===")
        for label, b_ms, c_ms in [
            ("Indicator loop (750 bars)", baseline["indicator_loop_750_ms"], current["indicator_loop_750_ms"]),
            ("Backtest 10x750 (multifactor)", baseline["scaling"]["10_symbols"]["elapsed_ms"], current["scaling"]["10_symbols"]["elapsed_ms"]),
            ("Walk-forward (3x500, 3 folds)", baseline["walk_forward_3x500_ms"], current["walk_forward_3x500_ms"]),
            ("Comparison (3 strats x 4x600)", baseline["comparison_3x4x600_ms"], current["comparison_3x4x600_ms"]),
        ]:
            pct = ((b_ms - c_ms) / b_ms) * 100.0 if b_ms > 0 else 0.0
            print(f"{label:35s} | {b_ms:8.2f} ms -> {c_ms:8.2f} ms | {pct:+6.1f}%")

    print(json.dumps(current, indent=2))


if __name__ == "__main__":
    main()
