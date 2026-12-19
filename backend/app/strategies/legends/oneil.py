"""William O'Neil — CAN SLIM long-only growth leader strategy.

Published CAN SLIM framework (How to Make Money in Stocks):
- C: Current quarterly EPS growth (e.g. >= +25% YoY).
- A: Annual EPS growth (e.g. >= +25%).
- N: New highs / quarterly sales growth (e.g. >= +25% sales growth & price breaking out near 52w high).
- S: Supply and Demand (breakout volume surge vs 50-day average volume).
- L: Leader vs Laggard (IBD Relative Strength >= 80 or benchmark outperformance).
- I: Institutional Sponsorship (genuine institutional ownership/holders, rising/non-declining).
- M: Market Direction (benchmark index above 50-day and 200-day SMAs).

Strict integrity guarantee: unavailable fundamentals, institutional ownership, or
market/RS inputs NEVER default to synthetic passing numbers; they fail closed with
status `UNAVAILABLE_DATA`.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from app.core.money import price, to_decimal
from app.market_data.bars import Bar
from app.strategies.framework import (
    BaseStrategy,
    RuleCheck,
    StrategyClassification,
    StrategyEvaluationInput,
    StrategyMetadata,
)
from app.strategies.indicators import (
    align_benchmark_date_indices,
    highest_high_prior,
    highest_high_prior_series,
    rolling_high,
    rolling_high_series,
    rolling_low,
    rolling_low_series,
    simple_moving_average,
    simple_moving_average_series,
    weighted_relative_strength_return,
    weighted_relative_strength_return_series,
)

STRATEGY_CODE = "oneil"
STRATEGY_NAME = "William O'Neil — CAN SLIM"


@dataclass(frozen=True)
class ONeilParameters:
    """Validated parameters for William O'Neil CAN SLIM."""

    min_quarterly_eps_growth: Decimal = Decimal("0.25")
    min_annual_eps_growth: Decimal = Decimal("0.25")
    min_quarterly_sales_growth: Decimal = Decimal("0.25")
    rolling_52w_period: int = 252
    max_pct_below_52w_high: Decimal = Decimal("0.15")
    breakout_pivot_lookback: int = 10
    volume_avg_period: int = 50
    min_volume_multiplier: Decimal = Decimal("1.40")
    min_rs_rank: Decimal = Decimal("80")
    min_benchmark_excess_return: Decimal = Decimal("0.00")
    min_institutional_holders: int = 1
    min_institutional_ownership_pct: Decimal = Decimal("5.00")
    require_positive_institutional_change: bool = True
    market_ma_short: int = 50
    market_ma_long: int = 200
    require_fundamental_data: bool = True
    require_relative_strength: bool = True
    require_market_direction: bool = True
    max_stop_fraction: Decimal = Decimal("0.08")
    swing_low_lookback: int = 10
    profit_target_fraction: Decimal | None = Decimal("0.20")
    exit_below_sma_50: bool = True

    def __post_init__(self) -> None:
        _ = to_decimal(self.min_quarterly_eps_growth, name="min_quarterly_eps_growth")
        _ = to_decimal(self.min_annual_eps_growth, name="min_annual_eps_growth")
        _ = to_decimal(self.min_quarterly_sales_growth, name="min_quarterly_sales_growth")
        max_high = to_decimal(self.max_pct_below_52w_high, name="max_pct_below_52w_high")
        vol_mult = to_decimal(self.min_volume_multiplier, name="min_volume_multiplier")
        rs_rank = to_decimal(self.min_rs_rank, name="min_rs_rank")
        _ = to_decimal(
            self.min_benchmark_excess_return, name="min_benchmark_excess_return"
        )
        min_inst_pct = to_decimal(
            self.min_institutional_ownership_pct, name="min_institutional_ownership_pct"
        )
        max_stop = to_decimal(self.max_stop_fraction, name="max_stop_fraction")

        if self.rolling_52w_period < 20:
            raise ValueError("rolling_52w_period must be >= 20")
        if not (Decimal("0") <= max_high < Decimal("1")):
            raise ValueError("max_pct_below_52w_high must be in [0, 1)")
        if self.breakout_pivot_lookback < 2 or self.volume_avg_period < 2:
            raise ValueError("breakout_pivot_lookback and volume_avg_period must be >= 2")
        if vol_mult <= Decimal("0"):
            raise ValueError("min_volume_multiplier must be positive")
        if not (Decimal("0") <= rs_rank <= Decimal("99")):
            raise ValueError("min_rs_rank must be in [0, 99]")
        if self.min_institutional_holders < 0:
            raise ValueError("min_institutional_holders must be >= 0")
        if not (Decimal("0") <= min_inst_pct <= Decimal("100")):
            raise ValueError("min_institutional_ownership_pct must be in [0, 100]")
        if not (1 < self.market_ma_short < self.market_ma_long):
            raise ValueError("market_ma_short must be in (1, market_ma_long)")
        if not (Decimal("0") < max_stop < Decimal("1")):
            raise ValueError("max_stop_fraction must be in (0, 1)")
        if self.swing_low_lookback < 1:
            raise ValueError("swing_low_lookback must be >= 1")
        if self.profit_target_fraction is not None:
            tgt = to_decimal(self.profit_target_fraction, name="profit_target_fraction")
            if tgt <= Decimal("0"):
                raise ValueError("profit_target_fraction must be positive")


class ONeilCanSlimStrategy(BaseStrategy):
    """Causal William O'Neil CAN SLIM strategy with fail-closed fundamental/RS/market checks."""

    def __init__(self, params: ONeilParameters | None = None) -> None:
        self._params = params or ONeilParameters()

    @property
    def params(self) -> ONeilParameters:
        return self._params

    @property
    def metadata(self) -> StrategyMetadata:
        p = self._params
        req = max(
            p.rolling_52w_period,
            p.breakout_pivot_lookback + 1,
            p.volume_avg_period + 1,
        )
        return StrategyMetadata(
            code=STRATEGY_CODE,
            name=STRATEGY_NAME,
            version="1.0.0",
            origin="William O'Neil — CAN SLIM (How to Make Money in Stocks)",
            classification=StrategyClassification.RESEARCH_IMPLEMENTED,
            status="IMPLEMENTED",
            required_bars=req,
            published_methodology=(
                "O'Neil's CAN SLIM system combines earnings and sales acceleration (C, A), "
                "new highs and price/volume breakouts (N, S), relative-strength market "
                "leadership (L), institutional sponsorship (I), and confirmed broad market "
                "uptrend direction (M), protected by a strict 7%-8% initial stop-loss."
            ),
            algorithmic_interpretation=(
                f"Requires point-in-time quarterly EPS growth >= {p.min_quarterly_eps_growth:.0%}, "
                f"annual EPS growth >= {p.min_annual_eps_growth:.0%}, quarterly sales growth "
                f">= {p.min_quarterly_sales_growth:.0%}, institutional sponsorship without decline, "
                f"close within {p.max_pct_below_52w_high:.0%} of 52w high breaking above prior "
                f"{p.breakout_pivot_lookback}-bar high on volume >= {p.min_volume_multiplier}x "
                f"{p.volume_avg_period}-bar average, RS rank >= {p.min_rs_rank} (or 252-bar "
                f"benchmark outperformance), and benchmark close > SMA({p.market_ma_short}) & "
                f"SMA({p.market_ma_long}). Missing fundamental, RS, or market-direction data "
                "fails closed with status `UNAVAILABLE_DATA`."
            ),
            required_data=(
                f"Minimum {req} chronological daily OHLCV bars for target security",
                f"Minimum {max(p.market_ma_long, req if p.require_relative_strength else p.market_ma_long)} aligned benchmark OHLCV bars for M and/or L",
                "Point-in-time FundamentalSnapshot (quarterly_eps_growth, annual_eps_growth, quarterly_sales_growth, institutional sponsorship)",
            ),
            configurable_parameters={
                "min_quarterly_eps_growth": {"default": str(p.min_quarterly_eps_growth), "description": "C: Min YoY quarterly EPS growth (0.25 = +25%)"},
                "min_annual_eps_growth": {"default": str(p.min_annual_eps_growth), "description": "A: Min annual EPS growth (0.25 = +25%)"},
                "min_quarterly_sales_growth": {"default": str(p.min_quarterly_sales_growth), "description": "N: Min quarterly sales growth (0.25 = +25%)"},
                "max_pct_below_52w_high": {"default": str(p.max_pct_below_52w_high), "description": "N: Max pullback below 52w high (0.15 = 15%)"},
                "min_volume_multiplier": {"default": str(p.min_volume_multiplier), "description": "S: Breakout volume multiple vs 50d avg"},
                "min_rs_rank": {"default": str(p.min_rs_rank), "description": "L: Minimum RS percentile (80/99)"},
                "require_fundamental_data": {"default": str(p.require_fundamental_data), "description": "Fail closed when EPS, sales, or institutional data missing"},
                "require_market_direction": {"default": str(p.require_market_direction), "description": "Fail closed when benchmark index bars missing"},
                "max_stop_fraction": {"default": str(p.max_stop_fraction), "description": "Max initial stop-loss distance (0.08 = 8%)"},
            },
            entry_conditions_summary=(
                "BUY when all C-A-N-S-L-I-M checks pass without missing fundamental, RS, or market data."
            ),
            exit_conditions_summary=(
                "SELL when close <= protective stop price or (when exit_below_sma_50=True) close < SMA(50); otherwise HOLD."
            ),
            stop_loss_logic=(
                f"Uses recent {p.swing_low_lookback}-bar swing low bounded strictly by `max_stop_fraction` "
                f"({p.max_stop_fraction:.2%}), aligning with O'Neil's 7%-8% loss-cut discipline."
            ),
            risk_profile=(
                "High-momentum growth breakout strategy; vulnerable to failed breakouts in choppy "
                "or late-cycle markets and gaps past stop levels."
            ),
            known_limitations=(
                "Point-in-time historical EPS, revenue, and institutional-holding series are not stored in SQLite candle tables and must be passed explicitly via `FundamentalSnapshot`; otherwise C/A/N-sales/I fail closed as `UNAVAILABLE_DATA`.",
                "Multi-year EPS stability, base shape classification (cup-with-handle, double bottom), and market distribution-day counts are not implemented.",
                "No profitability claims are made without multi-stock out-of-sample backtesting (Milestones 5-6).",
            ),
            live_trading_enabled=False,
            research_category="Fundamental",
            required_indicators=("SMA(50)", "52W High", "10d Pivot High", "Vol(50)", "RS(252)", "EPS/Sales/Inst"),
            risk_rules_summary=f"Swing-low / {p.max_stop_fraction:.1%} max hard stop + fundamental/market gate fail-closed protection.",
        )

    def apply_dynamic_eval_inputs(
        self,
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> dict[str, Decimal | int | str | None]:
        indicators = super().apply_dynamic_eval_inputs(indicators, eval_input)
        fund = eval_input.fundamentals
        if fund is not None:
            indicators["quarterly_eps_growth"] = fund.quarterly_eps_growth
            indicators["annual_eps_growth"] = fund.annual_eps_growth
            indicators["quarterly_sales_growth"] = fund.quarterly_sales_growth
            indicators["institutional_holders_count"] = fund.institutional_holders_count
            indicators["institutional_ownership_pct"] = fund.institutional_ownership_pct
            indicators["institutional_holders_change"] = fund.institutional_holders_change
        return indicators

    def precompute_series(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar] = (),
        *,
        precomputed_benchmark: Mapping[str, Any] | None = None,
    ) -> list[dict[str, Decimal | int | str | None]]:
        p = self._params
        n = len(bars)
        closes = [b.close for b in bars]
        highs = [b.high for b in bars]
        lows = [b.low for b in bars]

        sma_50_s = simple_moving_average_series(closes, 50)
        high_52w_s = rolling_high_series(highs, p.rolling_52w_period)
        swing_low_s = rolling_low_series(lows, p.swing_low_lookback)
        pivot_high_s = highest_high_prior_series(bars, p.breakout_pivot_lookback)
        vol_sma_s = simple_moving_average_series([Decimal(b.volume) for b in bars], p.volume_avg_period)
        asset_rs_s = weighted_relative_strength_return_series(closes)

        bench_closes: list[Decimal] = []
        bench_wrs_s: list[Decimal | None] = []
        bench_sma_short_s: list[Decimal | None] = []
        bench_sma_long_s: list[Decimal | None] = []
        bench_idx_map: list[int] = [-1] * n
        if benchmark_bars:
            if precomputed_benchmark is not None:
                bench_closes = list(precomputed_benchmark["closes"])
                bench_wrs_s = list(precomputed_benchmark["wrs"])
                sma_cache: dict[int, list[Decimal | None]] = precomputed_benchmark["sma_cache"]
                bench_sma_short_s = sma_cache.setdefault(
                    p.market_ma_short, simple_moving_average_series(bench_closes, p.market_ma_short)
                )
                bench_sma_long_s = sma_cache.setdefault(
                    p.market_ma_long, simple_moving_average_series(bench_closes, p.market_ma_long)
                )
            else:
                bench_closes = [b.close for b in benchmark_bars]
                bench_wrs_s = weighted_relative_strength_return_series(bench_closes)
                bench_sma_short_s = simple_moving_average_series(bench_closes, p.market_ma_short)
                bench_sma_long_s = simple_moving_average_series(bench_closes, p.market_ma_long)
            bench_idx_map = align_benchmark_date_indices(bars, benchmark_bars)

        q4 = Decimal("0.0001")
        q2 = Decimal("0.01")
        req = self.metadata.required_bars
        out: list[dict[str, Decimal | int | str | None]] = [{} for _ in range(n)]
        for i in range(req - 1, n):
            sma50 = sma_50_s[i]
            h52 = high_52w_s[i]
            piv = pivot_high_s[i]
            sw = swing_low_s[i]
            avg_v = vol_sma_s[i - 1] if i >= p.volume_avg_period else None
            a_rs = asset_rs_s[i]
            b_i = bench_idx_map[i]
            b_rs = bench_wrs_s[b_i] if b_i >= 0 else None
            excess = (a_rs - b_rs).quantize(q4) if a_rs is not None and b_rs is not None else None
            b_cls = bench_closes[b_i] if b_i >= 0 else None
            b_s_short = bench_sma_short_s[b_i] if b_i >= 0 else None
            b_s_long = bench_sma_long_s[b_i] if b_i >= 0 else None
            out[i] = {
                "close": closes[i],
                "sma_50": price(sma50) if sma50 is not None else None,
                "high_52w": price(h52) if h52 is not None else None,
                "pivot_high": price(piv) if piv is not None else None,
                "swing_low": price(sw) if sw is not None else None,
                "volume": bars[i].volume,
                "avg_volume_50": avg_v.quantize(q2) if avg_v is not None else None,
                "universe_rs_rank": None,
                "benchmark_excess_return": excess,
                "rs_mode": "benchmark_excess_return" if excess is not None else "unavailable",
                "benchmark_close": price(b_cls) if b_cls is not None else None,
                "benchmark_sma_short": price(b_s_short) if b_s_short is not None else None,
                "benchmark_sma_long": price(b_s_long) if b_s_long is not None else None,
                "quarterly_eps_growth": None,
                "annual_eps_growth": None,
                "quarterly_sales_growth": None,
                "institutional_holders_count": None,
                "institutional_ownership_pct": None,
                "institutional_holders_change": None,
            }
        return out

    def compute_indicators(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar],
        eval_input: StrategyEvaluationInput,
    ) -> dict[str, Decimal | int | str | None]:
        p = self._params
        sma_50 = simple_moving_average([b.close for b in bars[-50:]], 50)
        high_52w = rolling_high([b.high for b in bars[-p.rolling_52w_period :]], p.rolling_52w_period)
        swing_low = rolling_low([b.low for b in bars[-p.swing_low_lookback :]], p.swing_low_lookback)
        pivot_high = highest_high_prior(bars, p.breakout_pivot_lookback)

        prior_vols = [Decimal(b.volume) for b in bars[-(p.volume_avg_period + 1) : -1]]
        avg_vol = simple_moving_average(prior_vols, p.volume_avg_period)

        asset_rs_ret = (
            weighted_relative_strength_return([b.close for b in bars[-252:]])
            if len(bars) >= 252
            else None
        )
        bench_tail = benchmark_bars[-max(252, p.market_ma_long) :] if benchmark_bars else ()
        bench_closes = [b.close for b in bench_tail]
        bench_rs_ret = (
            weighted_relative_strength_return(bench_closes)
            if len(bench_closes) >= 252
            else None
        )
        bench_excess = (
            (asset_rs_ret - bench_rs_ret).quantize(Decimal("0.0001"))
            if asset_rs_ret is not None and bench_rs_ret is not None
            else None
        )
        rs_mode = "unavailable"
        if eval_input.universe_rs_rank is not None:
            rs_mode = "universe_rank"
        elif bench_excess is not None:
            rs_mode = "benchmark_excess_return"

        bench_close = bench_closes[-1] if bench_closes else None
        bench_sma_short = (
            simple_moving_average(bench_closes, p.market_ma_short)
            if len(bench_closes) >= p.market_ma_short
            else None
        )
        bench_sma_long = (
            simple_moving_average(bench_closes, p.market_ma_long)
            if len(bench_closes) >= p.market_ma_long
            else None
        )

        fund = eval_input.fundamentals
        return {
            "close": bars[-1].close,
            "sma_50": price(sma_50) if sma_50 is not None else None,
            "high_52w": price(high_52w) if high_52w is not None else None,
            "pivot_high": price(pivot_high) if pivot_high is not None else None,
            "swing_low": price(swing_low) if swing_low is not None else None,
            "volume": bars[-1].volume,
            "avg_volume_50": avg_vol.quantize(Decimal("0.01")) if avg_vol is not None else None,
            "universe_rs_rank": eval_input.universe_rs_rank,
            "benchmark_excess_return": bench_excess,
            "rs_mode": rs_mode,
            "benchmark_close": price(bench_close) if bench_close is not None else None,
            "benchmark_sma_short": price(bench_sma_short) if bench_sma_short is not None else None,
            "benchmark_sma_long": price(bench_sma_long) if bench_sma_long is not None else None,
            "quarterly_eps_growth": fund.quarterly_eps_growth if fund else None,
            "annual_eps_growth": fund.annual_eps_growth if fund else None,
            "quarterly_sales_growth": fund.quarterly_sales_growth if fund else None,
            "institutional_holders_count": fund.institutional_holders_count if fund else None,
            "institutional_ownership_pct": fund.institutional_ownership_pct if fund else None,
            "institutional_holders_change": fund.institutional_holders_change if fund else None,
        }

    def evaluate_entry(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        fund = eval_input.fundamentals
        close_d = indicators["close"]
        high_52w = indicators["high_52w"]
        pivot_high = indicators["pivot_high"]
        avg_vol = indicators["avg_volume_50"]
        assert isinstance(close_d, Decimal)
        assert isinstance(high_52w, Decimal)
        assert isinstance(pivot_high, Decimal)
        assert isinstance(avg_vol, Decimal)

        checks: list[RuleCheck] = []

        # C: Current quarterly EPS growth
        q_eps = fund.quarterly_eps_growth if fund else None
        if q_eps is None:
            checks.append(
                RuleCheck(
                    code="c_quarterly_eps_growth",
                    description="C: Current quarterly EPS growth",
                    passed=not p.require_fundamental_data,
                    observed="Unavailable quarterly_eps_growth",
                    threshold=f">= {p.min_quarterly_eps_growth:.0%}",
                    status="UNAVAILABLE_DATA",
                )
            )
        else:
            q_ok = q_eps >= p.min_quarterly_eps_growth
            checks.append(
                RuleCheck(
                    code="c_quarterly_eps_growth",
                    description="C: Current quarterly EPS growth",
                    passed=q_ok,
                    observed=f"{q_eps:.2%}",
                    threshold=f">= {p.min_quarterly_eps_growth:.0%}",
                    status="PASS" if q_ok else "FAIL",
                )
            )

        # A: Annual EPS growth
        a_eps = fund.annual_eps_growth if fund else None
        if a_eps is None:
            checks.append(
                RuleCheck(
                    code="a_annual_eps_growth",
                    description="A: Annual EPS growth",
                    passed=not p.require_fundamental_data,
                    observed="Unavailable annual_eps_growth",
                    threshold=f">= {p.min_annual_eps_growth:.0%}",
                    status="UNAVAILABLE_DATA",
                )
            )
        else:
            a_ok = a_eps >= p.min_annual_eps_growth
            checks.append(
                RuleCheck(
                    code="a_annual_eps_growth",
                    description="A: Annual EPS growth",
                    passed=a_ok,
                    observed=f"{a_eps:.2%}",
                    threshold=f">= {p.min_annual_eps_growth:.0%}",
                    status="PASS" if a_ok else "FAIL",
                )
            )

        # N (Fundamentals): Quarterly sales growth
        q_sales = fund.quarterly_sales_growth if fund else None
        if q_sales is None:
            checks.append(
                RuleCheck(
                    code="n_sales_growth",
                    description="N: Quarterly sales growth",
                    passed=not p.require_fundamental_data,
                    observed="Unavailable quarterly_sales_growth",
                    threshold=f">= {p.min_quarterly_sales_growth:.0%}",
                    status="UNAVAILABLE_DATA",
                )
            )
        else:
            s_ok = q_sales >= p.min_quarterly_sales_growth
            checks.append(
                RuleCheck(
                    code="n_sales_growth",
                    description="N: Quarterly sales growth",
                    passed=s_ok,
                    observed=f"{q_sales:.2%}",
                    threshold=f">= {p.min_quarterly_sales_growth:.0%}",
                    status="PASS" if s_ok else "FAIL",
                )
            )

        # N (Price): New highs / pivot breakout
        min_high_target = price(high_52w * (Decimal("1") - p.max_pct_below_52w_high))
        price_ok = close_d >= min_high_target and close_d > pivot_high
        checks.append(
            RuleCheck(
                code="n_new_high_breakout",
                description=f"N: Close near 52w high and above prior {p.breakout_pivot_lookback}-bar pivot high",
                passed=price_ok,
                observed=f"close={close_d} (52w high {high_52w}, pivot {pivot_high})",
                threshold=f">= {min_high_target} and > {pivot_high}",
                status="PASS" if price_ok else "FAIL",
            )
        )

        # S: Supply and Demand (breakout volume surge)
        vol_req = (avg_vol * p.min_volume_multiplier).quantize(Decimal("0.01"))
        curr_vol = Decimal(bars[-1].volume)
        vol_ok = avg_vol > Decimal("0") and curr_vol >= vol_req
        checks.append(
            RuleCheck(
                code="s_breakout_volume_surge",
                description=f"S: Volume surge >= {p.min_volume_multiplier}x {p.volume_avg_period}-bar average",
                passed=vol_ok,
                observed=f"{bars[-1].volume} (avg={avg_vol})",
                threshold=f">= {vol_req}",
                status="PASS" if vol_ok else "FAIL",
            )
        )

        # L: Leader vs Laggard (Relative Strength)
        rs_mode = indicators["rs_mode"]
        if rs_mode == "universe_rank":
            rs_val = eval_input.universe_rs_rank
            assert isinstance(rs_val, Decimal)
            rs_ok = rs_val >= p.min_rs_rank
            checks.append(
                RuleCheck(
                    code="l_relative_strength_leader",
                    description="L: Equity universe Relative Strength rank",
                    passed=rs_ok,
                    observed=f"RS rank {rs_val}/99",
                    threshold=f">= {p.min_rs_rank}",
                    status="PASS" if rs_ok else "FAIL",
                )
            )
        elif rs_mode == "benchmark_excess_return":
            excess = indicators["benchmark_excess_return"]
            assert isinstance(excess, Decimal)
            rs_ok = excess >= p.min_benchmark_excess_return
            checks.append(
                RuleCheck(
                    code="l_relative_strength_leader",
                    description="L: 252-bar weighted Relative Strength vs benchmark",
                    passed=rs_ok,
                    observed=f"{excess:+.4f}",
                    threshold=f">= {p.min_benchmark_excess_return:+.4f}",
                    status="PASS" if rs_ok else "FAIL",
                )
            )
        else:
            checks.append(
                RuleCheck(
                    code="l_relative_strength_leader",
                    description="L: Relative strength leadership",
                    passed=not p.require_relative_strength,
                    observed="Unavailable universe RS rank or >=252 benchmark bars",
                    threshold=f"RS rank >= {p.min_rs_rank} or benchmark excess >= {p.min_benchmark_excess_return}",
                    status="UNAVAILABLE_DATA",
                )
            )

        # I: Institutional Sponsorship (never invented if missing)
        has_holders = fund is not None and fund.institutional_holders_count is not None
        has_own_pct = fund is not None and fund.institutional_ownership_pct is not None
        has_change = fund is not None and fund.institutional_holders_change is not None
        if not (has_holders or has_own_pct) or (
            p.require_positive_institutional_change and not has_change
        ):
            checks.append(
                RuleCheck(
                    code="i_institutional_sponsorship",
                    description="I: Institutional sponsorship and accumulation",
                    passed=not p.require_fundamental_data,
                    observed="Unavailable institutional holdings / sponsorship change",
                    threshold=(
                        f"holders >= {p.min_institutional_holders} or ownership >= "
                        f"{p.min_institutional_ownership_pct}%, change >= 0"
                    ),
                    status="UNAVAILABLE_DATA",
                )
            )
        else:
            assert fund is not None
            holders_ok = (
                fund.institutional_holders_count >= p.min_institutional_holders
                if fund.institutional_holders_count is not None
                else True
            )
            pct_ok = (
                fund.institutional_ownership_pct >= p.min_institutional_ownership_pct
                if fund.institutional_ownership_pct is not None
                else True
            )
            change_ok = (
                fund.institutional_holders_change >= 0
                if (p.require_positive_institutional_change and fund.institutional_holders_change is not None)
                else True
            )
            inst_ok = holders_ok and pct_ok and change_ok
            checks.append(
                RuleCheck(
                    code="i_institutional_sponsorship",
                    description="I: Institutional sponsorship and accumulation",
                    passed=inst_ok,
                    observed=(
                        f"holders={fund.institutional_holders_count}, "
                        f"ownership_pct={fund.institutional_ownership_pct}, "
                        f"change={fund.institutional_holders_change}"
                    ),
                    threshold=(
                        f"holders >= {p.min_institutional_holders}, "
                        f"pct >= {p.min_institutional_ownership_pct}%, change >= 0"
                    ),
                    status="PASS" if inst_ok else "FAIL",
                )
            )

        # M: Market Direction (benchmark confirmed uptrend)
        b_close = indicators["benchmark_close"]
        b_short = indicators["benchmark_sma_short"]
        b_long = indicators["benchmark_sma_long"]
        if not (isinstance(b_close, Decimal) and isinstance(b_short, Decimal) and isinstance(b_long, Decimal)):
            checks.append(
                RuleCheck(
                    code="m_market_direction_uptrend",
                    description=f"M: Benchmark index above SMA({p.market_ma_short}) and SMA({p.market_ma_long})",
                    passed=not p.require_market_direction,
                    observed=f"Unavailable benchmark >= {p.market_ma_long} bars",
                    threshold=f"bench > SMA({p.market_ma_short}) and > SMA({p.market_ma_long})",
                    status="UNAVAILABLE_DATA",
                )
            )
        else:
            mkt_ok = b_close > b_short and b_close > b_long
            checks.append(
                RuleCheck(
                    code="m_market_direction_uptrend",
                    description=f"M: Benchmark index above SMA({p.market_ma_short}) and SMA({p.market_ma_long})",
                    passed=mkt_ok,
                    observed=f"bench={b_close} (SMA{p.market_ma_short}={b_short}, SMA{p.market_ma_long}={b_long})",
                    threshold=f"> {b_short} and > {b_long}",
                    status="PASS" if mkt_ok else "FAIL",
                )
            )

        return all(c.passed for c in checks), checks

    def evaluate_exit(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        curr_close = bars[-1].close
        sma_50 = indicators["sma_50"]
        assert isinstance(sma_50, Decimal)

        stop_hit = (
            eval_input.open_stop_price is not None
            and curr_close <= eval_input.open_stop_price
        )
        below_50 = self._params.exit_below_sma_50 and curr_close < sma_50
        checks = [
            RuleCheck(
                code="protective_stop_hit",
                description="Close breached protective stop price",
                passed=stop_hit,
                observed=str(curr_close),
                threshold=f"<= {eval_input.open_stop_price}" if eval_input.open_stop_price else "N/A",
                category="exit_rule",
                status="PASS" if stop_hit else "FAIL",
            ),
            RuleCheck(
                code="close_below_sma50",
                description="Close fell below 50-day SMA",
                passed=below_50,
                observed=str(curr_close),
                threshold=f"< {sma_50}",
                category="exit_rule",
                status="PASS" if below_50 else "FAIL",
            ),
        ]
        return stop_hit or below_50, checks

    def compute_stop_loss(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[Decimal | None, Decimal | None, str]:
        p = self._params
        entry_close = bars[-1].close
        floor_stop = price(entry_close * (Decimal("1") - p.max_stop_fraction))
        target = (
            price(entry_close * (Decimal("1") + p.profit_target_fraction))
            if p.profit_target_fraction is not None
            else None
        )
        swing_low = indicators.get("swing_low")
        if isinstance(swing_low, Decimal) and swing_low < entry_close:
            chosen = max(floor_stop, price(swing_low * Decimal("0.995")))
            if chosen >= entry_close:
                chosen = floor_stop
            return (
                chosen,
                target,
                f"O'Neil protective stop bounded at max {p.max_stop_fraction:.2%} below entry",
            )
        return (
            floor_stop,
            target,
            f"Hard O'Neil initial stop {p.max_stop_fraction:.2%} below close",
        )
