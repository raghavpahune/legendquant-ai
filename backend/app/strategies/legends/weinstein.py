"""Stan Weinstein — Stage Analysis strategy (Secrets for Profiting in Bull and Bear Markets).

Classifies securities strictly into one of four stages using a 30-week moving average
(150 daily bars for `1d`, or 30 weekly bars for `1w`), its slope, price relative to
the moving average, prior consolidation base bounds, breakout confirmation, volume
expansion, and Mansfield Relative Strength vs benchmark (or peer RS percentile).
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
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
    highest_high_prior,
    highest_high_prior_series,
    lowest_low_prior,
    lowest_low_prior_series,
    mansfield_relative_strength,
    mansfield_relative_strength_series,
    simple_moving_average,
    simple_moving_average_series,
)

STRATEGY_CODE = "weinstein"
STRATEGY_NAME = "Stan Weinstein — Stage Analysis"


class WeinsteinStage(str, Enum):
    STAGE_1_BASING = "STAGE_1_BASING"
    STAGE_2_ADVANCING = "STAGE_2_ADVANCING"
    STAGE_3_TOPPING = "STAGE_3_TOPPING"
    STAGE_4_DECLINING = "STAGE_4_DECLINING"


@dataclass(frozen=True)
class WeinsteinParameters:
    """Validated parameters for Stan Weinstein Stage Analysis (`1d` or `1w` bars)."""

    bar_interval: str = "1d"  # "1d" (5 bars/week) or "1w" (1 bar/week)
    ma_period: int | None = None
    slope_lookback: int | None = None
    base_lookback: int | None = None
    volume_avg_period: int | None = None
    rs_period: int | None = None
    flat_slope_tolerance: Decimal = Decimal("0.005")
    max_base_range_pct: Decimal = Decimal("0.35")
    min_breakout_volume_multiplier: Decimal = Decimal("1.50")
    min_mansfield_rs: Decimal = Decimal("0.00")
    min_rs_rank: Decimal = Decimal("70")
    require_relative_strength: bool = True
    max_stop_fraction: Decimal = Decimal("0.10")

    def __post_init__(self) -> None:
        clean_iv = self.bar_interval.strip().lower()
        if clean_iv not in {"1d", "1w"}:
            raise ValueError("bar_interval must be '1d' or '1w'")

        tol = to_decimal(self.flat_slope_tolerance, name="flat_slope_tolerance")
        max_rng = to_decimal(self.max_base_range_pct, name="max_base_range_pct")
        vol_mult = to_decimal(
            self.min_breakout_volume_multiplier, name="min_breakout_volume_multiplier"
        )
        _ = to_decimal(self.min_mansfield_rs, name="min_mansfield_rs")
        rs_rank = to_decimal(self.min_rs_rank, name="min_rs_rank")
        max_stop = to_decimal(self.max_stop_fraction, name="max_stop_fraction")

        if tol < Decimal("0") or tol >= Decimal("0.20"):
            raise ValueError("flat_slope_tolerance must be in [0, 0.20)")
        if max_rng <= Decimal("0"):
            raise ValueError("max_base_range_pct must be positive")
        if vol_mult <= Decimal("0"):
            raise ValueError("min_breakout_volume_multiplier must be positive")
        if not (Decimal("0") <= rs_rank <= Decimal("99")):
            raise ValueError("min_rs_rank must be in [0, 99]")
        if not (Decimal("0") < max_stop < Decimal("1")):
            raise ValueError("max_stop_fraction must be in (0, 1)")

        for name, val in (
            ("ma_period", self.resolved_ma_period),
            ("slope_lookback", self.resolved_slope_lookback),
            ("base_lookback", self.resolved_base_lookback),
            ("volume_avg_period", self.resolved_volume_avg_period),
            ("rs_period", self.resolved_rs_period),
        ):
            if val < 2:
                raise ValueError(f"{name} must be >= 2, got {val}")

    @property
    def resolved_ma_period(self) -> int:
        if self.ma_period is not None:
            return self.ma_period
        return 30 if self.bar_interval.strip().lower() == "1w" else 150

    @property
    def resolved_slope_lookback(self) -> int:
        if self.slope_lookback is not None:
            return self.slope_lookback
        return 4 if self.bar_interval.strip().lower() == "1w" else 20

    @property
    def resolved_base_lookback(self) -> int:
        if self.base_lookback is not None:
            return self.base_lookback
        return 10 if self.bar_interval.strip().lower() == "1w" else 50

    @property
    def resolved_volume_avg_period(self) -> int:
        if self.volume_avg_period is not None:
            return self.volume_avg_period
        return 10 if self.bar_interval.strip().lower() == "1w" else 50

    @property
    def resolved_rs_period(self) -> int:
        if self.rs_period is not None:
            return self.rs_period
        return 52 if self.bar_interval.strip().lower() == "1w" else 252


def classify_weinstein_stage(
    *,
    close_price: Decimal,
    ma_current: Decimal,
    ma_prev: Decimal,
    ma_older: Decimal,
    flat_slope_tolerance: Decimal,
) -> WeinsteinStage:
    """Classify security into Stage 1 (Basing), 2 (Advancing), 3 (Topping), or 4 (Declining)."""
    if ma_prev <= Decimal("0") or ma_older <= Decimal("0"):
        raise ValueError("Moving averages must be positive to classify stage")

    slope_pct = (ma_current - ma_prev) / ma_prev
    prior_slope_pct = (ma_prev - ma_older) / ma_older

    # Stage 4: price decisively below a declining 30-week MA
    if close_price < ma_current and slope_pct < -flat_slope_tolerance:
        return WeinsteinStage.STAGE_4_DECLINING

    # Stage 2: price above a rising 30-week MA
    if close_price > ma_current and slope_pct > flat_slope_tolerance:
        return WeinsteinStage.STAGE_2_ADVANCING

    # Mild turn-up breakout out of Stage 1 base while slope just turned >= 0 after non-rising prior
    if (
        close_price > ma_current
        and slope_pct > Decimal("0")
        and prior_slope_pct <= flat_slope_tolerance
    ):
        return WeinsteinStage.STAGE_2_ADVANCING

    # Flattening / decelerating zone: Stage 3 (Topping) after prior uptrend vs Stage 1 (Basing)
    if prior_slope_pct > flat_slope_tolerance:
        return WeinsteinStage.STAGE_3_TOPPING
    # Sharp breakdown >= 8% beneath a flat MA also transitions out of Stage 1 base to Stage 4
    if close_price < ma_current * Decimal("0.92"):
        return WeinsteinStage.STAGE_4_DECLINING
    return WeinsteinStage.STAGE_1_BASING


class WeinsteinStageAnalysisStrategy(BaseStrategy):
    """Causal Stan Weinstein 4-stage classification and Stage 2 breakout strategy."""

    def __init__(self, params: WeinsteinParameters | None = None) -> None:
        self._params = params or WeinsteinParameters()

    @property
    def params(self) -> WeinsteinParameters:
        return self._params

    @property
    def metadata(self) -> StrategyMetadata:
        p = self._params
        ma_p = p.resolved_ma_period
        sl_p = p.resolved_slope_lookback
        base_p = p.resolved_base_lookback
        vol_p = p.resolved_volume_avg_period
        rs_p = p.resolved_rs_period
        structural_req = max(ma_p + 2 * sl_p, base_p + 1, vol_p + 1)
        req = max(structural_req, rs_p if p.require_relative_strength else 0)
        return StrategyMetadata(
            code=STRATEGY_CODE,
            name=STRATEGY_NAME,
            version="1.0.0",
            origin="Stan Weinstein — Stage Analysis (Secrets for Profiting in Bull and Bear Markets)",
            classification=StrategyClassification.RESEARCH_IMPLEMENTED,
            status="IMPLEMENTED",
            required_bars=req,
            published_methodology=(
                "Weinstein classifies every security into four cyclical stages around its "
                "30-week moving average (150 daily bars / 30 weekly bars): Stage 1 Basing, "
                "Stage 2 Advancing, Stage 3 Topping, and Stage 4 Declining. Buys target "
                "Stage 2 breakouts from a valid consolidation base with volume surge and "
                "positive Mansfield Relative Strength; exits protect against Stage 4 decline."
            ),
            algorithmic_interpretation=(
                f"Configured for `{p.bar_interval}` bars: 30-week MA period={ma_p}, "
                f"slope lookback={sl_p}, prior base window={base_p}, volume avg={vol_p}, "
                f"Mansfield RS window={rs_p}. Classifies current stage deterministically into "
                "STAGE_1_BASING / STAGE_2_ADVANCING / STAGE_3_TOPPING / STAGE_4_DECLINING. "
                "Requires causal benchmark bars (or universe_rs_rank) when `require_relative_strength=True`."
            ),
            required_data=(
                f"Minimum {req} chronological `{p.bar_interval}` OHLCV bars",
                f"Aligned `{p.bar_interval}` benchmark OHLCV bars (>= {rs_p}) for Mansfield RS OR explicit universe_rs_rank",
            ),
            configurable_parameters={
                "bar_interval": {"default": p.bar_interval, "description": "'1d' (150-bar 30w MA) or '1w' (30-bar 30w MA)"},
                "flat_slope_tolerance": {"default": str(p.flat_slope_tolerance), "description": "MA slope threshold separating rising/falling vs flat"},
                "max_base_range_pct": {"default": str(p.max_base_range_pct), "description": "Maximum Stage 1 prior consolidation box height"},
                "min_breakout_volume_multiplier": {"default": str(p.min_breakout_volume_multiplier), "description": "Breakout volume multiple vs prior average"},
                "min_mansfield_rs": {"default": str(p.min_mansfield_rs), "description": "Minimum Mansfield RS (%) vs benchmark"},
                "require_relative_strength": {"default": str(p.require_relative_strength), "description": "Fail closed when benchmark/RS rank missing"},
                "max_stop_fraction": {"default": str(p.max_stop_fraction), "description": "Max initial protective stop distance (0.10 = 10%)"},
            },
            entry_conditions_summary=(
                "BUY on Stage 2 Advancing breakout: close > 30w MA, 30w MA sloping upward, "
                "valid prior consolidation base range, close > prior base resistance high, "
                "breakout volume >= threshold, and Mansfield RS > 0 (or RS rank >= min_rs_rank)."
            ),
            exit_conditions_summary=(
                "SELL when open position hits protective stop price or transitions into "
                "STAGE_4_DECLINING (close < declining 30w MA); otherwise HOLD."
            ),
            stop_loss_logic=(
                f"Places initial stop below the Stage 1/2 base low or 30-week MA, bounded strictly "
                f"by `max_stop_fraction` ({p.max_stop_fraction:.2%}) below entry close."
            ),
            risk_profile=(
                "Intermediate-term cyclical stage trend follower; avoids Stage 4 bear markets "
                "and choppy mid-base fluctuations, accepting moderate lag on sharp V-reversals."
            ),
            known_limitations=(
                "Single-instrument stage detection classifies consolidation using prior high/low box bounds rather than subjective multi-month chart pattern recognition.",
                "When daily (`1d`) bars are evaluated instead of native weekly (`1w`) bars, 30 weeks is approximated using 150 trading sessions.",
                "Missing benchmark series fails closed on Mansfield Relative Strength unless `universe_rs_rank` is supplied or `require_relative_strength=False`.",
            ),
            live_trading_enabled=False,
            research_category="Breakout",
            required_indicators=(f"MA({ma_p})", f"MA Slope({sl_p})", f"Base High/Low({base_p})", f"Vol({vol_p})", f"Mansfield RS({rs_p})"),
            risk_rules_summary=f"Stage 1/2 base low or 30w-MA stop bounded at {p.max_stop_fraction:.1%}; Stage 4 breakdown exit.",
        )

    def validate_inputs(
        self, eval_input: StrategyEvaluationInput
    ) -> tuple[list[Bar], list[Bar], list[str]]:
        causal_bars, causal_bench, issues = super().validate_inputs(eval_input)
        expected_tf = self._params.bar_interval.strip().lower()
        if causal_bars and causal_bars[0].timeframe.strip().lower() != expected_tf:
            issues.append(
                f"Weinstein configured for bar_interval='{expected_tf}', got timeframe='{causal_bars[0].timeframe}'"
            )
        return causal_bars, causal_bench, issues

    def precompute_series(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar] = (),
        *,
        precomputed_benchmark: Mapping[str, Any] | None = None,  # noqa: ARG002
    ) -> list[dict[str, Decimal | int | str | None]]:
        p = self._params
        ma_p = p.resolved_ma_period
        sl_p = p.resolved_slope_lookback
        base_p = p.resolved_base_lookback
        vol_p = p.resolved_volume_avg_period
        rs_p = p.resolved_rs_period

        n = len(bars)
        closes = [b.close for b in bars]
        ma_s = simple_moving_average_series(closes, ma_p)
        base_high_s = highest_high_prior_series(bars, base_p)
        base_low_s = lowest_low_prior_series(bars, base_p)
        vol_sma_s = simple_moving_average_series([Decimal(b.volume) for b in bars], vol_p)
        mrs_s = (
            mansfield_relative_strength_series(bars, benchmark_bars, period=rs_p)
            if benchmark_bars
            else [(None, None)] * n
        )

        q4 = Decimal("0.0001")
        q2 = Decimal("0.01")
        zero = Decimal("0")
        req = self.metadata.required_bars
        out: list[dict[str, Decimal | int | str | None]] = [{} for _ in range(n)]
        for i in range(req - 1, n):
            ma_curr = ma_s[i]
            ma_prev = ma_s[i - sl_p]
            ma_older = ma_s[i - 2 * sl_p]
            if ma_curr is None or ma_prev is None or ma_older is None:
                continue
            slope_pct = ((ma_curr - ma_prev) / ma_prev).quantize(q4)
            stage = classify_weinstein_stage(
                close_price=closes[i],
                ma_current=ma_curr,
                ma_prev=ma_prev,
                ma_older=ma_older,
                flat_slope_tolerance=p.flat_slope_tolerance,
            )
            bh = base_high_s[i]
            bl = base_low_s[i]
            br = (
                ((bh - bl) / bl).quantize(q4)
                if bh is not None and bl is not None and bl > zero
                else None
            )
            avg_vol = vol_sma_s[i - 1] if i >= vol_p else None
            mrs_pct, rs_ratio = mrs_s[i]
            out[i] = {
                "close": closes[i],
                "ma_30w": price(ma_curr),
                "ma_30w_prev": price(ma_prev),
                "ma_30w_older": price(ma_older),
                "ma_slope_pct": slope_pct,
                "weinstein_stage": stage.value,
                "base_high": price(bh) if bh is not None else None,
                "base_low": price(bl) if bl is not None else None,
                "base_range_pct": br,
                "volume": bars[i].volume,
                "avg_volume": avg_vol.quantize(q2) if avg_vol is not None else None,
                "mansfield_rs": mrs_pct,
                "rs_ratio": rs_ratio,
                "universe_rs_rank": None,
                "rs_mode": "mansfield_rs" if mrs_pct is not None else "unavailable",
            }
        return out

    def compute_indicators(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar],
        eval_input: StrategyEvaluationInput,
    ) -> dict[str, Decimal | int | str | None]:
        p = self._params
        ma_p = p.resolved_ma_period
        sl_p = p.resolved_slope_lookback
        base_p = p.resolved_base_lookback
        vol_p = p.resolved_volume_avg_period
        rs_p = p.resolved_rs_period

        ma_slice = [b.close for b in bars[-(ma_p + 2 * sl_p) :]]
        ma_series = simple_moving_average_series(ma_slice, ma_p)
        ma_curr = ma_series[-1]
        ma_prev = ma_series[-(sl_p + 1)]
        ma_older = ma_series[-(2 * sl_p + 1)]
        assert ma_curr is not None and ma_prev is not None and ma_older is not None

        slope_pct = ((ma_curr - ma_prev) / ma_prev).quantize(Decimal("0.0001"))
        stage = classify_weinstein_stage(
            close_price=bars[-1].close,
            ma_current=ma_curr,
            ma_prev=ma_prev,
            ma_older=ma_older,
            flat_slope_tolerance=p.flat_slope_tolerance,
        )

        base_high = highest_high_prior(bars, base_p)
        base_low = lowest_low_prior(bars, base_p)
        base_range_pct = (
            ((base_high - base_low) / base_low).quantize(Decimal("0.0001"))
            if base_high is not None and base_low is not None and base_low > Decimal("0")
            else None
        )

        prior_vols = [Decimal(b.volume) for b in bars[-(vol_p + 1) : -1]]
        avg_vol = simple_moving_average(prior_vols, vol_p)

        mrs_pct, rs_ratio = (
            mansfield_relative_strength(bars, benchmark_bars, period=rs_p)
            if benchmark_bars
            else (None, None)
        )
        rs_mode = "unavailable"
        if eval_input.universe_rs_rank is not None:
            rs_mode = "universe_rank"
        elif mrs_pct is not None:
            rs_mode = "mansfield_rs"

        return {
            "close": bars[-1].close,
            "ma_30w": price(ma_curr),
            "ma_30w_prev": price(ma_prev),
            "ma_30w_older": price(ma_older),
            "ma_slope_pct": slope_pct,
            "weinstein_stage": stage.value,
            "base_high": price(base_high) if base_high is not None else None,
            "base_low": price(base_low) if base_low is not None else None,
            "base_range_pct": base_range_pct,
            "volume": bars[-1].volume,
            "avg_volume": avg_vol.quantize(Decimal("0.01")) if avg_vol is not None else None,
            "mansfield_rs": mrs_pct,
            "rs_ratio": rs_ratio,
            "universe_rs_rank": eval_input.universe_rs_rank,
            "rs_mode": rs_mode,
        }

    def evaluate_entry(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        close_d = indicators["close"]
        ma_curr = indicators["ma_30w"]
        ma_prev = indicators["ma_30w_prev"]
        slope_pct = indicators["ma_slope_pct"]
        stage = indicators["weinstein_stage"]
        base_high = indicators["base_high"]
        base_range = indicators["base_range_pct"]
        avg_vol = indicators["avg_volume"]

        assert isinstance(close_d, Decimal)
        assert isinstance(ma_curr, Decimal)
        assert isinstance(ma_prev, Decimal)
        assert isinstance(slope_pct, Decimal)
        assert isinstance(stage, str)
        assert isinstance(base_high, Decimal)
        assert isinstance(base_range, Decimal)
        assert isinstance(avg_vol, Decimal)

        price_ok = close_d > ma_curr
        slope_ok = slope_pct > Decimal("0") and ma_curr > ma_prev
        stage_ok = stage == WeinsteinStage.STAGE_2_ADVANCING.value
        base_ok = base_range <= p.max_base_range_pct
        breakout_ok = close_d > base_high

        vol_req = (avg_vol * p.min_breakout_volume_multiplier).quantize(Decimal("0.01"))
        vol_ok = avg_vol > Decimal("0") and Decimal(bars[-1].volume) >= vol_req

        checks: list[RuleCheck] = [
            RuleCheck(
                code="price_above_ma30w",
                description="Close above 30-week moving average",
                passed=price_ok,
                observed=str(close_d),
                threshold=f"> {ma_curr}",
                status="PASS" if price_ok else "FAIL",
            ),
            RuleCheck(
                code="ma30w_slope_positive",
                description="30-week moving average sloping upward",
                passed=slope_ok,
                observed=f"{ma_curr} (prev={ma_prev}, slope={slope_pct:+.4f})",
                threshold="> 0",
                status="PASS" if slope_ok else "FAIL",
            ),
            RuleCheck(
                code="stage2_advancing_classification",
                description="Security classified as Stage 2 Advancing",
                passed=stage_ok,
                observed=stage,
                threshold=WeinsteinStage.STAGE_2_ADVANCING.value,
                status="PASS" if stage_ok else "FAIL",
            ),
            RuleCheck(
                code="base_formation_range",
                description="Prior consolidation base height within max range threshold",
                passed=base_ok,
                observed=f"{base_range:.2%}",
                threshold=f"<= {p.max_base_range_pct:.0%}",
                status="PASS" if base_ok else "FAIL",
            ),
            RuleCheck(
                code="base_breakout_confirmation",
                description="Close breaks out above prior base resistance high",
                passed=breakout_ok,
                observed=str(close_d),
                threshold=f"> {base_high}",
                status="PASS" if breakout_ok else "FAIL",
            ),
            RuleCheck(
                code="breakout_volume_confirmation",
                description=f"Breakout volume >= {p.min_breakout_volume_multiplier}x average",
                passed=vol_ok,
                observed=f"{bars[-1].volume} (avg={avg_vol})",
                threshold=f">= {vol_req}",
                status="PASS" if vol_ok else "FAIL",
            ),
        ]

        rs_mode = indicators["rs_mode"]
        if rs_mode == "universe_rank":
            rs_val = eval_input.universe_rs_rank
            assert isinstance(rs_val, Decimal)
            rs_ok = rs_val >= p.min_rs_rank
            checks.append(
                RuleCheck(
                    code="relative_strength_confirmation",
                    description="Universe Relative Strength rank",
                    passed=rs_ok,
                    observed=f"RS rank {rs_val}/99",
                    threshold=f">= {p.min_rs_rank}",
                    status="PASS" if rs_ok else "FAIL",
                )
            )
        elif rs_mode == "mansfield_rs":
            mrs = indicators["mansfield_rs"]
            assert isinstance(mrs, Decimal)
            rs_ok = mrs >= p.min_mansfield_rs
            checks.append(
                RuleCheck(
                    code="relative_strength_confirmation",
                    description="Mansfield Relative Strength vs benchmark",
                    passed=rs_ok,
                    observed=f"{mrs:+.2f}%",
                    threshold=f">= {p.min_mansfield_rs:+.2f}%",
                    status="PASS" if rs_ok else "FAIL",
                )
            )
        else:
            checks.append(
                RuleCheck(
                    code="relative_strength_confirmation",
                    description="Mansfield Relative Strength or peer RS rank",
                    passed=not p.require_relative_strength,
                    observed="Unavailable benchmark bars (>= rs_period) or universe RS rank",
                    threshold=f"Mansfield RS >= {p.min_mansfield_rs} or RS rank >= {p.min_rs_rank}",
                    status="UNAVAILABLE_DATA",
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
        ma_curr = indicators["ma_30w"]
        stage = indicators["weinstein_stage"]
        assert isinstance(ma_curr, Decimal)
        assert isinstance(stage, str)

        stop_hit = (
            eval_input.open_stop_price is not None
            and curr_close <= eval_input.open_stop_price
        )
        stage4_breakdown = (
            stage == WeinsteinStage.STAGE_4_DECLINING.value and curr_close < ma_curr
        )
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
                code="stage4_decline_breakdown",
                description="Security entered Stage 4 Declining below 30-week MA",
                passed=stage4_breakdown,
                observed=f"stage={stage}, close={curr_close}",
                threshold=f"stage != {WeinsteinStage.STAGE_4_DECLINING.value}",
                category="exit_rule",
                status="PASS" if stage4_breakdown else "FAIL",
            ),
        ]
        return stop_hit or stage4_breakdown, checks

    def compute_stop_loss(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[Decimal | None, Decimal | None, str]:
        p = self._params
        entry_close = bars[-1].close
        floor_stop = price(entry_close * (Decimal("1") - p.max_stop_fraction))
        ma_curr = indicators.get("ma_30w")
        base_low = indicators.get("base_low")

        candidates = [floor_stop]
        if isinstance(ma_curr, Decimal) and ma_curr < entry_close:
            candidates.append(price(ma_curr * Decimal("0.99")))
        if isinstance(base_low, Decimal) and base_low < entry_close:
            candidates.append(price(base_low * Decimal("0.995")))

        chosen = max(candidates)
        if chosen >= entry_close:
            chosen = floor_stop
        return (
            chosen,
            None,
            f"Weinstein base/30w-MA stop bounded at max {p.max_stop_fraction:.2%} below entry",
        )
