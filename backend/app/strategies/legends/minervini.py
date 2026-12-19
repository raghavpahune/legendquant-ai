"""Mark Minervini — SEPA Trend Template strategy (long-only Stage 2 momentum leader).

Published methodology implemented here comes from Mark Minervini's Trend Template
(Trade Like a Stock Market Wizard / Think & Trade Like a Champion):
1. Current price above 150-day and 200-day SMAs.
2. 150-day SMA above 200-day SMA.
3. 200-day SMA trending upward for at least 1 month (~20 trading bars; often 4-5 months).
4. 50-day SMA above both 150-day and 200-day SMAs.
5. Current price above 50-day SMA.
6. Current price at least 30% above its 52-week low.
7. Current price within 25% of its 52-week high.
8. Relative Strength (RS) ranking >= 70 (requires genuine benchmark or peer universe data).

Optional VCP range-contraction and breakout-volume filters are clearly marked as
separately configurable EXPERIMENTAL filters and are NOT claimed to reproduce
Minervini's full subjective discretionary chart pattern analysis.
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
    average_percentage_range,
    average_percentage_range_series,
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

STRATEGY_CODE = "minervini"
STRATEGY_NAME = "Mark Minervini — Trend Template (SEPA Stage 2)"


@dataclass(frozen=True)
class MinerviniParameters:
    """Validated parameters for the Minervini Trend Template + experimental filters."""

    sma_short_period: int = 50
    sma_mid_period: int = 150
    sma_long_period: int = 200
    sma_long_trend_lookback: int = 20
    rolling_52w_period: int = 252
    min_pct_above_52w_low: Decimal = Decimal("0.30")
    max_pct_below_52w_high: Decimal = Decimal("0.25")
    min_rs_rank: Decimal = Decimal("70")
    min_benchmark_excess_return: Decimal = Decimal("0.00")
    require_relative_strength: bool = True
    max_stop_fraction: Decimal = Decimal("0.08")
    swing_low_lookback: int = 10
    exit_below_sma_short: bool = True
    # Optional separately configurable experimental filters (off by default)
    enable_vcp_filter: bool = False
    vcp_recent_window: int = 5
    vcp_prior_window: int = 15
    vcp_contraction_ratio: Decimal = Decimal("0.75")
    enable_breakout_filter: bool = False
    breakout_pivot_lookback: int = 10
    breakout_volume_period: int = 20
    breakout_volume_multiplier: Decimal = Decimal("1.40")

    def __post_init__(self) -> None:
        if not (1 < self.sma_short_period < self.sma_mid_period < self.sma_long_period):
            raise ValueError(
                "SMA periods must strictly satisfy 1 < short < mid < long "
                f"({self.sma_short_period}, {self.sma_mid_period}, {self.sma_long_period})"
            )
        if self.sma_long_trend_lookback < 1:
            raise ValueError("sma_long_trend_lookback must be >= 1")
        if self.rolling_52w_period < 20:
            raise ValueError("rolling_52w_period must be >= 20")

        min_low = to_decimal(self.min_pct_above_52w_low, name="min_pct_above_52w_low")
        max_high = to_decimal(self.max_pct_below_52w_high, name="max_pct_below_52w_high")
        rs_rank = to_decimal(self.min_rs_rank, name="min_rs_rank")
        _ = to_decimal(
            self.min_benchmark_excess_return, name="min_benchmark_excess_return"
        )
        max_stop = to_decimal(self.max_stop_fraction, name="max_stop_fraction")
        vcp_ratio = to_decimal(self.vcp_contraction_ratio, name="vcp_contraction_ratio")
        vol_mult = to_decimal(
            self.breakout_volume_multiplier, name="breakout_volume_multiplier"
        )

        if min_low < Decimal("0"):
            raise ValueError("min_pct_above_52w_low must be >= 0")
        if not (Decimal("0") <= max_high < Decimal("1")):
            raise ValueError("max_pct_below_52w_high must be in [0, 1)")
        if not (Decimal("0") <= rs_rank <= Decimal("99")):
            raise ValueError("min_rs_rank must be in [0, 99]")
        if not (Decimal("0") < max_stop < Decimal("1")):
            raise ValueError("max_stop_fraction must be in (0, 1)")
        if self.swing_low_lookback < 1:
            raise ValueError("swing_low_lookback must be >= 1")
        if self.vcp_recent_window < 2 or self.vcp_prior_window < 2:
            raise ValueError("vcp windows must be >= 2")
        if vcp_ratio <= Decimal("0"):
            raise ValueError("vcp_contraction_ratio must be positive")
        if self.breakout_pivot_lookback < 2 or self.breakout_volume_period < 2:
            raise ValueError("breakout lookback periods must be >= 2")
        if vol_mult <= Decimal("0"):
            raise ValueError("breakout_volume_multiplier must be positive")


class MinerviniTrendTemplateStrategy(BaseStrategy):
    """Causal Mark Minervini Trend Template implementation with optional experimental filters."""

    def __init__(self, params: MinerviniParameters | None = None) -> None:
        self._params = params or MinerviniParameters()

    @property
    def params(self) -> MinerviniParameters:
        return self._params

    @property
    def metadata(self) -> StrategyMetadata:
        p = self._params
        req = max(
            p.sma_long_period + p.sma_long_trend_lookback,
            p.rolling_52w_period,
            p.vcp_recent_window + p.vcp_prior_window if p.enable_vcp_filter else 0,
            max(p.breakout_pivot_lookback, p.breakout_volume_period) + 1
            if p.enable_breakout_filter
            else 0,
        )
        return StrategyMetadata(
            code=STRATEGY_CODE,
            name=STRATEGY_NAME,
            version="1.0.0",
            origin="Mark Minervini — SEPA Trend Template (Trade Like a Stock Market Wizard)",
            classification=StrategyClassification.RESEARCH_IMPLEMENTED,
            status="IMPLEMENTED",
            required_bars=req,
            published_methodology=(
                "Minervini's 8-point Stage 2 Trend Template: price above rising 50/150/200-day "
                "moving averages in proper bullish alignment (50 > 150 > 200), 200-day MA sloping "
                "upward for at least 1 month, price >= 30% above 52-week low, price within 25% of "
                "52-week high, and high Relative Strength ranking (>= 70) versus the equity universe."
            ),
            algorithmic_interpretation=(
                f"Evaluates exact Decimal SMAs ({p.sma_short_period}/{p.sma_mid_period}/"
                f"{p.sma_long_period}), compares SMA({p.sma_long_period})[t] > "
                f"SMA({p.sma_long_period})[t-{p.sma_long_trend_lookback}], measures trailing "
                f"{p.rolling_52w_period}-bar low/high thresholds, and scores Relative Strength "
                "from either supplied peer percentile (`universe_rs_rank`, 0-99) or 252-bar "
                "weighted performance vs causal benchmark bars. Fails closed if RS data is missing "
                "when `require_relative_strength=True`. Optional VCP contraction and pivot breakout "
                "filters are separated and labelled `[Experimental]`."
            ),
            required_data=(
                f"Minimum {req} chronological daily OHLCV bars for target security",
                "Peer universe RS percentile (0-99) OR >=252 aligned benchmark OHLCV bars when require_relative_strength=True",
            ),
            configurable_parameters={
                "sma_short_period": {"default": str(p.sma_short_period), "description": "Short trend SMA (default 50)"},
                "sma_mid_period": {"default": str(p.sma_mid_period), "description": "Medium trend SMA (default 150)"},
                "sma_long_period": {"default": str(p.sma_long_period), "description": "Long trend SMA (default 200)"},
                "sma_long_trend_lookback": {"default": str(p.sma_long_trend_lookback), "description": "Bars to verify SMA(200) upward slope (20 bars ~ 1M)"},
                "rolling_52w_period": {"default": str(p.rolling_52w_period), "description": "52-week high/low window in bars (252)"},
                "min_pct_above_52w_low": {"default": str(p.min_pct_above_52w_low), "description": "Min fraction above 52w low (0.30 = +30%)"},
                "max_pct_below_52w_high": {"default": str(p.max_pct_below_52w_high), "description": "Max fraction below 52w high (0.25 = -25%)"},
                "min_rs_rank": {"default": str(p.min_rs_rank), "description": "Minimum peer Relative Strength percentile (70/99)"},
                "require_relative_strength": {"default": str(p.require_relative_strength), "description": "Fail closed when benchmark/universe RS is missing"},
                "max_stop_fraction": {"default": str(p.max_stop_fraction), "description": "Max initial stop loss fraction below entry (0.08 = 8%)"},
                "enable_vcp_filter": {"default": str(p.enable_vcp_filter), "description": "[Experimental] Recent range contraction check"},
                "enable_breakout_filter": {"default": str(p.enable_breakout_filter), "description": "[Experimental] Pivot high & volume surge check"},
            },
            entry_conditions_summary=(
                "BUY when all 9 Trend Template criteria pass (price > SMA50 > SMA150 > SMA200, "
                "rising SMA200, >=30% above 52w low, within 25% of 52w high, valid RS >= threshold), "
                "plus any explicitly enabled experimental filters."
            ),
            exit_conditions_summary=(
                f"SELL when close <= protective stop price or (when exit_below_sma_short=True) "
                f"close falls below SMA({p.sma_short_period}); otherwise HOLD."
            ),
            stop_loss_logic=(
                f"Uses recent {p.swing_low_lookback}-bar swing low tightened so initial stop risk "
                f"never exceeds `max_stop_fraction` ({p.max_stop_fraction:.2%}) below entry close."
            ),
            risk_profile=(
                "Trend-following equity momentum strategy designed for established Stage 2 uptrends; "
                "stays out during Stage 1/3/4 markets; subject to pullback/gap risk in reversal regimes."
            ),
            research_category="Trend Following",
            required_indicators=("SMA(50)", "SMA(150)", "SMA(200)", "52W High/Low", "Weighted RS(252)"),
            risk_rules_summary=f"Swing-low stop capped at {p.max_stop_fraction:.1%} initial risk; Risk Engine enforces max drawdown, daily loss & cash caps.",
            known_limitations=(
                "Requires at least 252 trading bars; cannot classify newly listed equities without sufficient history.",
                "True IBD RS rating compares every listed stock simultaneously; when only a single benchmark index is provided, RS falls back to multi-horizon excess return vs that benchmark.",
                "Trend Template alone is a screening/alignment state; entry timing, fundamental earnings acceleration, and multi-contraction VCP chart nuance require additional context.",
                "Optional `enable_vcp_filter` and `enable_breakout_filter` are simplified experimental heuristics, not Minervini's full discretionary SEPA methodology.",
            ),
            live_trading_enabled=False,
        )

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

        sma_50_s = simple_moving_average_series(closes, p.sma_short_period)
        sma_150_s = simple_moving_average_series(closes, p.sma_mid_period)
        sma_200_s = simple_moving_average_series(closes, p.sma_long_period)
        low_52w_s = rolling_low_series(lows, p.rolling_52w_period)
        high_52w_s = rolling_high_series(highs, p.rolling_52w_period)
        swing_low_s = rolling_low_series(lows, p.swing_low_lookback)
        asset_rs_s = weighted_relative_strength_return_series(closes)

        bench_wrs_s: list[Decimal | None] = []
        bench_idx_map: list[int] = [-1] * n
        if benchmark_bars:
            if precomputed_benchmark is not None and "wrs" in precomputed_benchmark:
                bench_wrs_s = list(precomputed_benchmark["wrs"])
            else:
                bench_wrs_s = weighted_relative_strength_return_series(
                    [b.close for b in benchmark_bars]
                )
            bench_idx_map = align_benchmark_date_indices(bars, benchmark_bars)

        vcp_recent_s = (
            average_percentage_range_series(bars, p.vcp_recent_window)
            if p.enable_vcp_filter
            else []
        )
        vcp_prior_s = (
            average_percentage_range_series(bars, p.vcp_prior_window)
            if p.enable_vcp_filter
            else []
        )
        pivot_high_s = (
            highest_high_prior_series(bars, p.breakout_pivot_lookback)
            if p.enable_breakout_filter
            else []
        )
        vol_sma_s = (
            simple_moving_average_series([Decimal(b.volume) for b in bars], p.breakout_volume_period)
            if p.enable_breakout_filter
            else []
        )

        q4 = Decimal("0.0001")
        q2 = Decimal("0.01")
        req = self.metadata.required_bars
        out: list[dict[str, Decimal | int | str | None]] = [{} for _ in range(n)]
        for i in range(req - 1, n):
            sma50 = sma_50_s[i]
            sma150 = sma_150_s[i]
            sma200 = sma_200_s[i]
            sma200_prev = sma_200_s[i - p.sma_long_trend_lookback] if i >= p.sma_long_trend_lookback else None
            l52 = low_52w_s[i]
            h52 = high_52w_s[i]
            sw = swing_low_s[i]
            a_rs = asset_rs_s[i]
            b_i = bench_idx_map[i]
            b_rs = bench_wrs_s[b_i] if b_i >= 0 else None
            excess = (a_rs - b_rs).quantize(q4) if a_rs is not None and b_rs is not None else None

            rec_rng = vcp_recent_s[i] if p.enable_vcp_filter else None
            pri_idx = i - p.vcp_recent_window
            pri_rng = (
                vcp_prior_s[pri_idx]
                if p.enable_vcp_filter and i + 1 >= p.vcp_recent_window + p.vcp_prior_window and pri_idx >= 0
                else None
            )
            piv = pivot_high_s[i] if p.enable_breakout_filter else None
            avg_bv = (
                vol_sma_s[i - 1]
                if p.enable_breakout_filter and i >= p.breakout_volume_period
                else None
            )
            out[i] = {
                "close": closes[i],
                "sma_50": price(sma50) if sma50 is not None else None,
                "sma_150": price(sma150) if sma150 is not None else None,
                "sma_200": price(sma200) if sma200 is not None else None,
                "sma_200_prev": price(sma200_prev) if sma200_prev is not None else None,
                "low_52w": price(l52) if l52 is not None else None,
                "high_52w": price(h52) if h52 is not None else None,
                "swing_low": price(sw) if sw is not None else None,
                "asset_weighted_return": a_rs.quantize(q4) if a_rs is not None else None,
                "benchmark_weighted_return": b_rs.quantize(q4) if b_rs is not None else None,
                "benchmark_excess_return": excess,
                "universe_rs_rank": None,
                "rs_mode": "benchmark_excess_return" if excess is not None else "unavailable",
                "vcp_recent_range": rec_rng.quantize(q4) if rec_rng is not None else None,
                "vcp_prior_range": pri_rng.quantize(q4) if pri_rng is not None else None,
                "breakout_pivot_high": price(piv) if piv is not None else None,
                "breakout_avg_volume": avg_bv.quantize(q2) if avg_bv is not None else None,
            }
        return out

    def compute_indicators(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar],
        eval_input: StrategyEvaluationInput,
    ) -> dict[str, Decimal | int | str | None]:
        p = self._params
        ma_window = max(p.sma_short_period, p.sma_mid_period, p.sma_long_period + p.sma_long_trend_lookback)
        closes_tail = [b.close for b in bars[-ma_window:]]
        lows_52w = [b.low for b in bars[-p.rolling_52w_period :]]
        highs_52w = [b.high for b in bars[-p.rolling_52w_period :]]
        lows_swing = [b.low for b in bars[-p.swing_low_lookback :]]

        sma_50 = simple_moving_average(closes_tail, p.sma_short_period)
        sma_150 = simple_moving_average(closes_tail, p.sma_mid_period)
        sma_200_series = simple_moving_average_series(
            closes_tail[-(p.sma_long_period + p.sma_long_trend_lookback) :],
            p.sma_long_period,
        )
        sma_200 = sma_200_series[-1]
        sma_200_prev = sma_200_series[-(p.sma_long_trend_lookback + 1)]

        low_52w = rolling_low(lows_52w, p.rolling_52w_period)
        high_52w = rolling_high(highs_52w, p.rolling_52w_period)
        swing_low = rolling_low(lows_swing, p.swing_low_lookback)

        asset_rs_ret = (
            weighted_relative_strength_return([b.close for b in bars[-252:]])
            if len(bars) >= 252
            else None
        )
        bench_rs_ret = (
            weighted_relative_strength_return([b.close for b in benchmark_bars[-252:]])
            if len(benchmark_bars) >= 252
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

        recent_range = (
            average_percentage_range(bars, p.vcp_recent_window)
            if p.enable_vcp_filter
            else None
        )
        prior_range = (
            average_percentage_range(bars[: -p.vcp_recent_window], p.vcp_prior_window)
            if p.enable_vcp_filter and len(bars) >= p.vcp_recent_window + p.vcp_prior_window
            else None
        )
        pivot_high = (
            highest_high_prior(bars, p.breakout_pivot_lookback)
            if p.enable_breakout_filter
            else None
        )
        prior_vols = (
            [Decimal(b.volume) for b in bars[-(p.breakout_volume_period + 1) : -1]]
            if p.enable_breakout_filter and len(bars) >= p.breakout_volume_period + 1
            else []
        )
        avg_breakout_vol = (
            simple_moving_average(prior_vols, p.breakout_volume_period)
            if prior_vols
            else None
        )

        return {
            "close": bars[-1].close,
            "sma_50": price(sma_50) if sma_50 is not None else None,
            "sma_150": price(sma_150) if sma_150 is not None else None,
            "sma_200": price(sma_200) if sma_200 is not None else None,
            "sma_200_prev": price(sma_200_prev) if sma_200_prev is not None else None,
            "low_52w": price(low_52w) if low_52w is not None else None,
            "high_52w": price(high_52w) if high_52w is not None else None,
            "swing_low": price(swing_low) if swing_low is not None else None,
            "asset_weighted_return": asset_rs_ret.quantize(Decimal("0.0001")) if asset_rs_ret is not None else None,
            "benchmark_weighted_return": bench_rs_ret.quantize(Decimal("0.0001")) if bench_rs_ret is not None else None,
            "benchmark_excess_return": bench_excess,
            "universe_rs_rank": eval_input.universe_rs_rank,
            "rs_mode": rs_mode,
            "vcp_recent_range": recent_range.quantize(Decimal("0.0001")) if recent_range is not None else None,
            "vcp_prior_range": prior_range.quantize(Decimal("0.0001")) if prior_range is not None else None,
            "breakout_pivot_high": price(pivot_high) if pivot_high is not None else None,
            "breakout_avg_volume": avg_breakout_vol.quantize(Decimal("0.01")) if avg_breakout_vol is not None else None,
        }

    def evaluate_entry(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        close_d = indicators["close"]
        sma_50 = indicators["sma_50"]
        sma_150 = indicators["sma_150"]
        sma_200 = indicators["sma_200"]
        sma_200_prev = indicators["sma_200_prev"]
        low_52w = indicators["low_52w"]
        high_52w = indicators["high_52w"]

        assert isinstance(close_d, Decimal)
        assert isinstance(sma_50, Decimal)
        assert isinstance(sma_150, Decimal)
        assert isinstance(sma_200, Decimal)
        assert isinstance(sma_200_prev, Decimal)
        assert isinstance(low_52w, Decimal)
        assert isinstance(high_52w, Decimal)

        min_low_target = price(low_52w * (Decimal("1") + p.min_pct_above_52w_low))
        min_high_target = price(high_52w * (Decimal("1") - p.max_pct_below_52w_high))

        checks: list[RuleCheck] = [
            RuleCheck(
                code="price_above_sma50",
                description=f"Price above {p.sma_short_period}-day SMA",
                passed=close_d > sma_50,
                observed=str(close_d),
                threshold=f"> {sma_50}",
                status="PASS" if close_d > sma_50 else "FAIL",
            ),
            RuleCheck(
                code="price_above_sma150",
                description=f"Price above {p.sma_mid_period}-day SMA",
                passed=close_d > sma_150,
                observed=str(close_d),
                threshold=f"> {sma_150}",
                status="PASS" if close_d > sma_150 else "FAIL",
            ),
            RuleCheck(
                code="price_above_sma200",
                description=f"Price above {p.sma_long_period}-day SMA",
                passed=close_d > sma_200,
                observed=str(close_d),
                threshold=f"> {sma_200}",
                status="PASS" if close_d > sma_200 else "FAIL",
            ),
            RuleCheck(
                code="sma50_above_sma150",
                description=f"{p.sma_short_period}-day SMA above {p.sma_mid_period}-day SMA",
                passed=sma_50 > sma_150,
                observed=str(sma_50),
                threshold=f"> {sma_150}",
                status="PASS" if sma_50 > sma_150 else "FAIL",
            ),
            RuleCheck(
                code="sma150_above_sma200",
                description=f"{p.sma_mid_period}-day SMA above {p.sma_long_period}-day SMA",
                passed=sma_150 > sma_200,
                observed=str(sma_150),
                threshold=f"> {sma_200}",
                status="PASS" if sma_150 > sma_200 else "FAIL",
            ),
            RuleCheck(
                code="sma200_trending_up",
                description=f"{p.sma_long_period}-day SMA trending upward over {p.sma_long_trend_lookback} bars",
                passed=sma_200 > sma_200_prev,
                observed=f"{sma_200} vs prior {sma_200_prev}",
                threshold=f"> {sma_200_prev}",
                status="PASS" if sma_200 > sma_200_prev else "FAIL",
            ),
            RuleCheck(
                code="price_above_52w_low_threshold",
                description=f"Price >= {p.min_pct_above_52w_low:.0%} above 52-week low",
                passed=close_d >= min_low_target,
                observed=f"{close_d} (52w low {low_52w})",
                threshold=f">= {min_low_target}",
                status="PASS" if close_d >= min_low_target else "FAIL",
            ),
            RuleCheck(
                code="price_near_52w_high_threshold",
                description=f"Price within {p.max_pct_below_52w_high:.0%} of 52-week high",
                passed=close_d >= min_high_target,
                observed=f"{close_d} (52w high {high_52w})",
                threshold=f">= {min_high_target}",
                status="PASS" if close_d >= min_high_target else "FAIL",
            ),
        ]

        # 9th criterion: Relative Strength Ranking (explicit data required unless disabled)
        rs_mode = indicators["rs_mode"]
        if rs_mode == "universe_rank":
            rs_val = eval_input.universe_rs_rank
            assert isinstance(rs_val, Decimal)
            rs_ok = rs_val >= p.min_rs_rank
            checks.append(
                RuleCheck(
                    code="relative_strength_ranking",
                    description="Relative strength ranking vs equity universe",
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
                    code="relative_strength_ranking",
                    description="252-bar weighted Relative Strength excess return vs benchmark",
                    passed=rs_ok,
                    observed=f"{excess:+.4f}",
                    threshold=f">= {p.min_benchmark_excess_return:+.4f}",
                    status="PASS" if rs_ok else "FAIL",
                )
            )
        else:
            checks.append(
                RuleCheck(
                    code="relative_strength_ranking",
                    description="Relative strength ranking (benchmark or universe RS rank required)",
                    passed=not p.require_relative_strength,
                    observed=(
                        "Missing benchmark (>=252 bars) or universe RS rank; bypassed only because require_relative_strength=False"
                        if not p.require_relative_strength
                        else "Missing benchmark (>=252 bars) or universe RS rank"
                    ),
                    threshold=(
                        f"RS rank >= {p.min_rs_rank} or benchmark excess >= {p.min_benchmark_excess_return}"
                    ),
                    status="UNAVAILABLE_DATA",
                )
            )

        # Optional separately configurable experimental filters
        if p.enable_vcp_filter:
            recent_r = indicators["vcp_recent_range"]
            prior_r = indicators["vcp_prior_range"]
            if isinstance(recent_r, Decimal) and isinstance(prior_r, Decimal) and prior_r > Decimal("0"):
                target_r = (prior_r * p.vcp_contraction_ratio).quantize(Decimal("0.0001"))
                vcp_ok = recent_r <= target_r
                checks.append(
                    RuleCheck(
                        code="exp_volatility_contraction",
                        description="[Experimental] Volatility contraction (recent % range <= prior * ratio)",
                        passed=vcp_ok,
                        observed=f"recent={recent_r} vs prior={prior_r}",
                        threshold=f"<= {target_r}",
                        category="experimental_filter",
                        status="PASS" if vcp_ok else "FAIL",
                    )
                )
            else:
                checks.append(
                    RuleCheck(
                        code="exp_volatility_contraction",
                        description="[Experimental] Volatility contraction check",
                        passed=False,
                        observed="Unavailable contraction range",
                        threshold=f"Ratio <= {p.vcp_contraction_ratio}",
                        category="experimental_filter",
                        status="UNAVAILABLE_DATA",
                    )
                )

        if p.enable_breakout_filter:
            pivot = indicators["breakout_pivot_high"]
            avg_vol = indicators["breakout_avg_volume"]
            curr_vol = Decimal(bars[-1].volume)
            if isinstance(pivot, Decimal) and isinstance(avg_vol, Decimal) and avg_vol > Decimal("0"):
                vol_req = (avg_vol * p.breakout_volume_multiplier).quantize(Decimal("0.01"))
                brk_ok = close_d > pivot and curr_vol >= vol_req
                checks.append(
                    RuleCheck(
                        code="exp_breakout_confirmation",
                        description="[Experimental] Close above prior pivot high on elevated volume",
                        passed=brk_ok,
                        observed=f"close={close_d}, vol={bars[-1].volume}",
                        threshold=f"close > {pivot} and vol >= {vol_req}",
                        category="experimental_filter",
                        status="PASS" if brk_ok else "FAIL",
                    )
                )
            else:
                checks.append(
                    RuleCheck(
                        code="exp_breakout_confirmation",
                        description="[Experimental] Pivot breakout volume confirmation",
                        passed=False,
                        observed="Unavailable pivot/average volume",
                        threshold="Positive prior average volume and pivot high",
                        category="experimental_filter",
                        status="UNAVAILABLE_DATA",
                    )
                )

        all_passed = all(c.passed for c in checks)
        return all_passed, checks

    def evaluate_exit(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        curr_close = bars[-1].close
        sma_50 = indicators["sma_50"]
        assert isinstance(sma_50, Decimal)

        stop_hit = (
            eval_input.open_stop_price is not None
            and curr_close <= eval_input.open_stop_price
        )
        below_sma50 = p.exit_below_sma_short and curr_close < sma_50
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
                description=f"Close fell below {p.sma_short_period}-day SMA",
                passed=below_sma50,
                observed=str(curr_close),
                threshold=f"< {sma_50}",
                category="exit_rule",
                status="PASS" if below_sma50 else "FAIL",
            ),
        ]
        return stop_hit or below_sma50, checks

    def compute_stop_loss(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[Decimal | None, Decimal | None, str]:
        p = self._params
        entry_close = bars[-1].close
        floor_stop = price(entry_close * (Decimal("1") - p.max_stop_fraction))
        swing_low = indicators.get("swing_low")
        if isinstance(swing_low, Decimal) and swing_low < entry_close:
            swing_cushioned = price(swing_low * Decimal("0.995"))
            chosen = max(floor_stop, swing_cushioned)
            if chosen >= entry_close:
                chosen = floor_stop
            note = (
                f"Structural {p.swing_low_lookback}-bar swing low stop bounded by "
                f"{p.max_stop_fraction:.2%} maximum initial stop distance"
            )
            return chosen, None, note
        return (
            floor_stop,
            None,
            f"Hard maximum initial stop {p.max_stop_fraction:.2%} below close",
        )
