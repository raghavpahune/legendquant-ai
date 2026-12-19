"""Categorized quantitative research strategies spanning all 7 research families.

Preserves core Phase 4B/4C strategies cleanly while completing coverage of:
- Trend Following (`minervini`)
- Breakout (`weinstein`)
- Fundamental (`oneil`)
- Volume-Based (`sample_sma_volume`)
- Momentum (`quant_momentum`)
- Mean Reversion (`quant_mean_reversion`)
- Multi-Factor (`quant_multifactor`)

None of the experimental quantitative rules claim profitability or replace live execution controls.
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
    atr_decimal,
    atr_decimal_series,
    bollinger_zscore,
    bollinger_zscore_series,
    lowest_low_prior,
    lowest_low_prior_series,
    percentage_return,
    relative_volume,
    relative_volume_series,
    rsi_wilder,
    rsi_wilder_series,
    simple_moving_average,
    simple_moving_average_series,
    weighted_relative_strength_return,
    weighted_relative_strength_return_series,
)
from app.strategies.legends.minervini import (
    MinerviniParameters,
    MinerviniTrendTemplateStrategy,
)
from app.strategies.legends.oneil import ONeilCanSlimStrategy, ONeilParameters
from app.strategies.legends.weinstein import (
    WeinsteinParameters,
    WeinsteinStageAnalysisStrategy,
)
from app.strategies.sample_sma import SampleSmaVolumeStrategy

RESEARCH_CATEGORIES: tuple[str, ...] = (
    "Momentum",
    "Trend Following",
    "Mean Reversion",
    "Breakout",
    "Volume-Based",
    "Fundamental",
    "Multi-Factor",
)


@dataclass(frozen=True)
class QuantMomentumParameters:
    roc_short_period: int = 63
    roc_long_period: int = 126
    sma_trend_period: int = 50
    rsi_period: int = 14
    min_roc_short: Decimal = Decimal("0.04")
    min_roc_long: Decimal = Decimal("0.00")
    min_rsi: Decimal = Decimal("50")
    max_rsi: Decimal = Decimal("82")
    max_stop_fraction: Decimal = Decimal("0.07")
    swing_low_lookback: int = 10

    def __post_init__(self) -> None:
        if self.roc_short_period < 10 or self.roc_long_period <= self.roc_short_period:
            raise ValueError("Require 10 <= roc_short_period < roc_long_period")
        if self.sma_trend_period < 5:
            raise ValueError("sma_trend_period must be >= 5")
        if self.rsi_period < 2:
            raise ValueError("rsi_period must be >= 2")
        stop = to_decimal(self.max_stop_fraction, name="max_stop_fraction")
        if not (Decimal("0") < stop < Decimal("0.5")):
            raise ValueError("max_stop_fraction must be in (0, 0.5)")


class QuantMomentumStrategy(BaseStrategy):
    """Causal intermediate-horizon price momentum + RSI regime filter."""

    def __init__(self, params: QuantMomentumParameters | None = None) -> None:
        self._params = params or QuantMomentumParameters()

    @property
    def params(self) -> QuantMomentumParameters:
        return self._params

    @property
    def metadata(self) -> StrategyMetadata:
        p = self._params
        req = max(p.roc_long_period + 1, p.sma_trend_period, p.rsi_period + 1)
        return StrategyMetadata(
            code="quant_momentum",
            name="Cross-Horizon Momentum (ROC + RSI Trend)",
            version="1.0.0",
            origin="LegendQuant Quantitative Research Rule",
            classification=StrategyClassification.RESEARCH_IMPLEMENTED,
            status="IMPLEMENTED",
            required_bars=req,
            published_methodology=(
                "Combines 3-month and 6-month trailing price rate-of-change (ROC) persistence "
                "with a 50-day trend filter and Wilder RSI bounded below overbought exhaustion."
            ),
            algorithmic_interpretation=(
                f"Requires close > SMA({p.sma_trend_period}), ROC({p.roc_short_period}) >= "
                f"{p.min_roc_short:.1%}, ROC({p.roc_long_period}) >= {p.min_roc_long:.1%}, and "
                f"RSI({p.rsi_period}) inside [{p.min_rsi}, {p.max_rsi}]."
            ),
            required_data=(f"Minimum {req} chronological daily OHLCV bars",),
            configurable_parameters={
                "roc_short_period": {"default": str(p.roc_short_period), "description": "Short ROC window"},
                "roc_long_period": {"default": str(p.roc_long_period), "description": "Long ROC window"},
                "min_roc_short": {"default": str(p.min_roc_short), "description": "Minimum trailing short ROC"},
                "min_rsi": {"default": str(p.min_rsi), "description": "Minimum RSI threshold"},
                "max_stop_fraction": {"default": str(p.max_stop_fraction), "description": "Max initial stop fraction"},
            },
            entry_conditions_summary=(
                f"BUY when close > SMA({p.sma_trend_period}), dual ROC positive above threshold, "
                f"and RSI({p.rsi_period}) within [{p.min_rsi}, {p.max_rsi}]."
            ),
            exit_conditions_summary=(
                f"SELL when close <= protective stop or close < SMA({p.sma_trend_period}) or RSI({p.rsi_period}) < 42."
            ),
            stop_loss_logic=f"Swing-low stop capped strictly at {p.max_stop_fraction:.1%} below entry close.",
            risk_profile="Medium-turnover momentum strategy; vulnerable to sharp momentum crashes and mean-reverting chop.",
            known_limitations=(
                "Does not adjust signals for sector crowding or earnings gaps.",
                "Requires out-of-sample walk-forward verification before assuming stability across regimes.",
            ),
            live_trading_enabled=False,
            research_category="Momentum",
            required_indicators=(f"SMA({p.sma_trend_period})", f"ROC({p.roc_short_period})", f"ROC({p.roc_long_period})", f"RSI({p.rsi_period})"),
            risk_rules_summary=f"Max stop {p.max_stop_fraction:.1%}; exit on SMA({p.sma_trend_period}) breakdown or RSI < 42.",
        )

    def precompute_series(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar] = (),  # noqa: ARG002
        *,
        precomputed_benchmark: Mapping[str, Any] | None = None,  # noqa: ARG002
    ) -> list[dict[str, Decimal | int | str | None]]:
        p = self._params
        n = len(bars)
        closes = [b.close for b in bars]
        sma_s = simple_moving_average_series(closes, p.sma_trend_period)
        rsi_s = rsi_wilder_series(closes, p.rsi_period)
        swing_low_s = lowest_low_prior_series(bars, p.swing_low_lookback)
        q4 = Decimal("0.0001")
        req = self.metadata.required_bars
        out: list[dict[str, Decimal | int | str | None]] = [{} for _ in range(n)]
        for i in range(req - 1, n):
            sma_t = sma_s[i]
            roc_s = percentage_return(closes[i - p.roc_short_period], closes[i])
            roc_l = percentage_return(closes[i - p.roc_long_period], closes[i])
            out[i] = {
                "close": closes[i],
                "sma_trend": price(sma_t) if sma_t is not None else None,
                "roc_short": roc_s.quantize(q4) if roc_s is not None else None,
                "roc_long": roc_l.quantize(q4) if roc_l is not None else None,
                "rsi_14": rsi_s[i],
                "swing_low": swing_low_s[i],
            }
        return out

    def compute_indicators(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar],  # noqa: ARG002
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> dict[str, Decimal | int | str | None]:
        p = self._params
        closes = [b.close for b in bars]
        curr_close = closes[-1]
        sma_trend = simple_moving_average(closes, p.sma_trend_period)
        roc_short = percentage_return(closes[-(p.roc_short_period + 1)], curr_close)
        roc_long = percentage_return(closes[-(p.roc_long_period + 1)], curr_close)
        rsi = rsi_wilder(closes, p.rsi_period)
        swing_low = lowest_low_prior(bars, p.swing_low_lookback)
        return {
            "close": curr_close,
            "sma_trend": price(sma_trend) if sma_trend is not None else None,
            "roc_short": roc_short.quantize(Decimal("0.0001")) if roc_short is not None else None,
            "roc_long": roc_long.quantize(Decimal("0.0001")) if roc_long is not None else None,
            "rsi_14": rsi,
            "swing_low": swing_low,
        }

    def evaluate_entry(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        curr_close = bars[-1].close
        sma_t = indicators["sma_trend"]
        roc_s = indicators["roc_short"]
        roc_l = indicators["roc_long"]
        rsi = indicators["rsi_14"]
        assert isinstance(sma_t, Decimal)
        assert isinstance(roc_s, Decimal)
        assert isinstance(roc_l, Decimal)
        assert isinstance(rsi, Decimal)

        c1 = curr_close > sma_t
        c2 = roc_s >= p.min_roc_short and roc_l >= p.min_roc_long
        c3 = p.min_rsi <= rsi <= p.max_rsi
        checks = [
            RuleCheck(
                code="trend_above_sma",
                description=f"Close above SMA({p.sma_trend_period})",
                passed=c1,
                observed=str(curr_close),
                threshold=f"> {sma_t}",
                status="PASS" if c1 else "FAIL",
            ),
            RuleCheck(
                code="dual_roc_momentum",
                description=f"ROC({p.roc_short_period}) and ROC({p.roc_long_period}) confirm positive trend momentum",
                passed=c2,
                observed=f"short={roc_s:.2%}, long={roc_l:.2%}",
                threshold=f">= {p.min_roc_short:.1%} and >= {p.min_roc_long:.1%}",
                status="PASS" if c2 else "FAIL",
            ),
            RuleCheck(
                code="rsi_momentum_band",
                description=f"RSI({p.rsi_period}) inside momentum regime band without blow-off",
                passed=c3,
                observed=str(rsi),
                threshold=f"[{p.min_rsi}, {p.max_rsi}]",
                status="PASS" if c3 else "FAIL",
            ),
        ]
        return all(c.passed for c in checks), checks

    def evaluate_exit(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        curr_close = bars[-1].close
        sma_t = indicators["sma_trend"]
        rsi = indicators["rsi_14"]
        assert isinstance(sma_t, Decimal)
        assert isinstance(rsi, Decimal)

        stop_hit = (
            eval_input.open_stop_price is not None and curr_close <= eval_input.open_stop_price
        )
        trend_lost = curr_close < sma_t or rsi < Decimal("42")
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
                code="momentum_loss_exit",
                description=f"Close below SMA({p.sma_trend_period}) or RSI < 42",
                passed=trend_lost,
                observed=f"close={curr_close}, rsi={rsi}",
                threshold=f"close >= {sma_t} and rsi >= 42",
                category="exit_rule",
                status="PASS" if trend_lost else "FAIL",
            ),
        ]
        return stop_hit or trend_lost, checks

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
            chosen = max(floor_stop, price(swing_low * Decimal("0.995")))
            if chosen >= entry_close:
                chosen = floor_stop
            return chosen, None, f"Momentum swing-low stop capped at {p.max_stop_fraction:.1%}"
        return floor_stop, None, f"Hard momentum stop {p.max_stop_fraction:.1%} below entry close"


@dataclass(frozen=True)
class QuantMeanReversionParameters:
    long_sma_period: int = 200
    reversion_sma_period: int = 20
    rsi_period: int = 14
    max_entry_rsi: Decimal = Decimal("40")
    max_zscore: Decimal = Decimal("-1.10")
    max_stop_fraction: Decimal = Decimal("0.06")
    atr_period: int = 14

    def __post_init__(self) -> None:
        if self.reversion_sma_period < 5 or self.long_sma_period <= self.reversion_sma_period:
            raise ValueError("Require 5 <= reversion_sma_period < long_sma_period")
        stop = to_decimal(self.max_stop_fraction, name="max_stop_fraction")
        if not (Decimal("0") < stop < Decimal("0.5")):
            raise ValueError("max_stop_fraction must be in (0, 0.5)")


class QuantMeanReversionStrategy(BaseStrategy):
    """Causal pullback mean-reversion within an established primary uptrend."""

    def __init__(self, params: QuantMeanReversionParameters | None = None) -> None:
        self._params = params or QuantMeanReversionParameters()

    @property
    def params(self) -> QuantMeanReversionParameters:
        return self._params

    @property
    def metadata(self) -> StrategyMetadata:
        p = self._params
        req = max(p.long_sma_period, p.reversion_sma_period, p.rsi_period + 1, p.atr_period + 1)
        return StrategyMetadata(
            code="quant_mean_reversion",
            name="Uptrend Pullback Mean Reversion (RSI + Z-Score)",
            version="1.0.0",
            origin="LegendQuant Quantitative Research Rule",
            classification=StrategyClassification.RESEARCH_IMPLEMENTED,
            status="IMPLEMENTED",
            required_bars=req,
            published_methodology=(
                "Targets short-term oversold pullbacks inside a primary bull trend (close > SMA200), "
                "entering on depressed Bollinger Z-score / RSI(14) and exiting on reversion to SMA(20)."
            ),
            algorithmic_interpretation=(
                f"Requires close > SMA({p.long_sma_period}) AND (RSI({p.rsi_period}) <= {p.max_entry_rsi} "
                f"OR Bollinger Z({p.reversion_sma_period}) <= {p.max_zscore}). Exits on close >= SMA({p.reversion_sma_period}) "
                f"or break below SMA({p.long_sma_period}) or protective stop."
            ),
            required_data=(f"Minimum {req} chronological daily OHLCV bars",),
            configurable_parameters={
                "long_sma_period": {"default": str(p.long_sma_period), "description": "Primary bull trend SMA"},
                "reversion_sma_period": {"default": str(p.reversion_sma_period), "description": "Mean-reversion target SMA"},
                "max_entry_rsi": {"default": str(p.max_entry_rsi), "description": "Max RSI for oversold pullback entry"},
                "max_zscore": {"default": str(p.max_zscore), "description": "Max Z-score vs reversion SMA"},
                "max_stop_fraction": {"default": str(p.max_stop_fraction), "description": "Hard max stop fraction"},
            },
            entry_conditions_summary=(
                f"BUY when primary trend holds (close > SMA{p.long_sma_period}) and short-term price is "
                f"oversold (RSI <= {p.max_entry_rsi} or Z-score <= {p.max_zscore})."
            ),
            exit_conditions_summary=(
                f"SELL when close reverts above SMA({p.reversion_sma_period}), closes below SMA({p.long_sma_period}), or breaches protective stop."
            ),
            stop_loss_logic=f"2x ATR(14) volatility stop floored by max_stop_fraction ({p.max_stop_fraction:.1%}).",
            risk_profile="Counter-swing pullback strategy; catches falling knives during bear reversals if stop-loss is bypassed.",
            known_limitations=(
                "Assumes multi-month structural trend support near SMA200 holds after sharp pullbacks.",
                "Performs poorly in sustained Stage 4 bear transitions or structural news shocks.",
            ),
            live_trading_enabled=False,
            research_category="Mean Reversion",
            required_indicators=(f"SMA({p.long_sma_period})", f"SMA({p.reversion_sma_period})", f"RSI({p.rsi_period})", f"Z-Score({p.reversion_sma_period})", f"ATR({p.atr_period})"),
            risk_rules_summary=f"2x ATR stop capped at {p.max_stop_fraction:.1%}; SMA({p.long_sma_period}) trend-break invalidation.",
        )

    def precompute_series(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar] = (),  # noqa: ARG002
        *,
        precomputed_benchmark: Mapping[str, Any] | None = None,  # noqa: ARG002
    ) -> list[dict[str, Decimal | int | str | None]]:
        p = self._params
        n = len(bars)
        closes = [b.close for b in bars]
        sma_long_s = simple_moving_average_series(closes, p.long_sma_period)
        sma_rev_s = simple_moving_average_series(closes, p.reversion_sma_period)
        rsi_s = rsi_wilder_series(closes, p.rsi_period)
        z_s = bollinger_zscore_series(closes, p.reversion_sma_period)
        atr_s = atr_decimal_series(bars, p.atr_period)
        req = self.metadata.required_bars
        out: list[dict[str, Decimal | int | str | None]] = [{} for _ in range(n)]
        for i in range(req - 1, n):
            sl = sma_long_s[i]
            sr = sma_rev_s[i]
            out[i] = {
                "close": closes[i],
                "sma_long": price(sl) if sl is not None else None,
                "sma_rev": price(sr) if sr is not None else None,
                "rsi_14": rsi_s[i],
                "zscore_20": z_s[i],
                "atr_14": atr_s[i],
            }
        return out

    def compute_indicators(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar],  # noqa: ARG002
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> dict[str, Decimal | int | str | None]:
        p = self._params
        closes = [b.close for b in bars]
        sma_long = simple_moving_average(closes[-p.long_sma_period :], p.long_sma_period)
        sma_rev = simple_moving_average(closes[-p.reversion_sma_period :], p.reversion_sma_period)
        rsi = rsi_wilder(closes, p.rsi_period)
        z = bollinger_zscore(closes[-p.reversion_sma_period :], p.reversion_sma_period)
        atr = atr_decimal(bars[-(p.atr_period + 1) :], p.atr_period)
        return {
            "close": closes[-1],
            "sma_long": price(sma_long) if sma_long is not None else None,
            "sma_rev": price(sma_rev) if sma_rev is not None else None,
            "rsi_14": rsi,
            "zscore_20": z,
            "atr_14": atr,
        }

    def evaluate_entry(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        curr_close = bars[-1].close
        sma_l = indicators["sma_long"]
        rsi = indicators["rsi_14"]
        z = indicators["zscore_20"]
        assert isinstance(sma_l, Decimal)
        assert isinstance(rsi, Decimal)

        trend_ok = curr_close > sma_l
        rsi_oversold = rsi <= p.max_entry_rsi
        z_oversold = isinstance(z, Decimal) and z <= p.max_zscore
        pullback_ok = rsi_oversold or z_oversold
        checks = [
            RuleCheck(
                code="primary_bull_trend",
                description=f"Close remains above long-term SMA({p.long_sma_period})",
                passed=trend_ok,
                observed=str(curr_close),
                threshold=f"> {sma_l}",
                status="PASS" if trend_ok else "FAIL",
            ),
            RuleCheck(
                code="oversold_pullback_trigger",
                description=f"RSI({p.rsi_period}) <= {p.max_entry_rsi} or Z-score <= {p.max_zscore}",
                passed=pullback_ok,
                observed=f"RSI={rsi}, Z={z}",
                threshold=f"RSI <= {p.max_entry_rsi} OR Z <= {p.max_zscore}",
                status="PASS" if pullback_ok else "FAIL",
            ),
        ]
        return all(c.passed for c in checks), checks

    def evaluate_exit(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        curr_close = bars[-1].close
        sma_l = indicators["sma_long"]
        sma_r = indicators["sma_rev"]
        assert isinstance(sma_l, Decimal)
        assert isinstance(sma_r, Decimal)

        stop_hit = (
            eval_input.open_stop_price is not None and curr_close <= eval_input.open_stop_price
        )
        mean_reverted = curr_close >= sma_r
        trend_broken = curr_close < sma_l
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
                code="mean_reversion_target_or_trend_break",
                description=f"Close reclaimed SMA({p.reversion_sma_period}) or broke SMA({p.long_sma_period})",
                passed=mean_reverted or trend_broken,
                observed=f"close={curr_close}, SMA{p.reversion_sma_period}={sma_r}",
                threshold=f">= {sma_r} or < {sma_l}",
                category="exit_rule",
                status="PASS" if (mean_reverted or trend_broken) else "FAIL",
            ),
        ]
        return stop_hit or mean_reverted or trend_broken, checks

    def compute_stop_loss(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[Decimal | None, Decimal | None, str]:
        p = self._params
        entry_close = bars[-1].close
        floor_stop = price(entry_close * (Decimal("1") - p.max_stop_fraction))
        atr = indicators.get("atr_14")
        target = (
            price(indicators["sma_rev"])
            if isinstance(indicators.get("sma_rev"), Decimal)
            and indicators["sma_rev"] > entry_close
            else None
        )
        if isinstance(atr, Decimal) and atr > Decimal("0"):
            atr_stop = price(entry_close - (Decimal("2") * atr))
            chosen = max(floor_stop, atr_stop)
            if chosen >= entry_close:
                chosen = floor_stop
            return chosen, target, f"2x ATR(14) stop floored by {p.max_stop_fraction:.1%}"
        return floor_stop, target, f"Hard mean-reversion stop {p.max_stop_fraction:.1%} below entry close"


@dataclass(frozen=True)
class QuantMultiFactorParameters:
    min_composite_score: int = 75
    min_rel_volume: Decimal = Decimal("1.20")
    min_rs_rank: Decimal = Decimal("65")
    require_relative_strength: bool = True
    max_stop_fraction: Decimal = Decimal("0.08")

    def __post_init__(self) -> None:
        if not (1 <= self.min_composite_score <= 100):
            raise ValueError("min_composite_score must be within [1, 100]")
        stop = to_decimal(self.max_stop_fraction, name="max_stop_fraction")
        if not (Decimal("0") < stop < Decimal("0.5")):
            raise ValueError("max_stop_fraction must be in (0, 0.5)")


class QuantMultiFactorStrategy(BaseStrategy):
    """Transparent composite scoring across Trend (30), Momentum (25), Volume (20), RS (25)."""

    def __init__(self, params: QuantMultiFactorParameters | None = None) -> None:
        self._params = params or QuantMultiFactorParameters()

    @property
    def params(self) -> QuantMultiFactorParameters:
        return self._params

    @property
    def metadata(self) -> StrategyMetadata:
        p = self._params
        req = 252 if p.require_relative_strength else 200
        return StrategyMetadata(
            code="quant_multifactor",
            name="Multi-Factor Composite (Trend + Momentum + Volume + RS)",
            version="1.0.0",
            origin="LegendQuant Quantitative Research Rule",
            classification=StrategyClassification.RESEARCH_IMPLEMENTED,
            status="IMPLEMENTED",
            required_bars=req,
            published_methodology=(
                "Combines four independent quantitative factor buckets: structural SMA trend alignment (30 pts), "
                "63-day ROC & Wilder RSI momentum (25 pts), 20-day relative volume surge (20 pts), and "
                "peer/benchmark Relative Strength leadership (25 pts)."
            ),
            algorithmic_interpretation=(
                f"Requires composite factor score >= {p.min_composite_score}/100 and fails closed when "
                "benchmark or peer RS data is missing if require_relative_strength=True."
            ),
            required_data=(
                f"Minimum {req} chronological daily OHLCV bars",
                "Benchmark OHLCV (>=252 bars) or universe_rs_rank when require_relative_strength=True",
            ),
            configurable_parameters={
                "min_composite_score": {"default": str(p.min_composite_score), "description": "Composite score threshold (0-100)"},
                "min_rel_volume": {"default": str(p.min_rel_volume), "description": "Relative volume multiplier threshold"},
                "require_relative_strength": {"default": str(p.require_relative_strength), "description": "Fail closed on missing RS"},
                "max_stop_fraction": {"default": str(p.max_stop_fraction), "description": "Max initial stop fraction"},
            },
            entry_conditions_summary=f"BUY when composite 4-factor score >= {p.min_composite_score}/100 and RS available.",
            exit_conditions_summary="SELL when close <= protective stop or close falls below SMA(50).",
            stop_loss_logic=f"Hard protective stop bounded by {p.max_stop_fraction:.1%} below entry close.",
            risk_profile="Balanced multi-factor model requiring confirmatory volume and relative strength alignment.",
            known_limitations=(
                "Equal fixed factor weights (30/25/20/25) may underperform pure single-factor surges.",
                "Requires out-of-sample walk-forward verification to assess parameter robustness.",
            ),
            live_trading_enabled=False,
            research_category="Multi-Factor",
            required_indicators=("SMA(50)", "SMA(200)", "ROC(63)", "RSI(14)", "RelVol(20)", "RS(252)"),
            risk_rules_summary=f"Max stop {p.max_stop_fraction:.1%}; close < SMA(50) exit; fail-closed RS gate.",
        )

    def precompute_series(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar] = (),
        *,
        precomputed_benchmark: Mapping[str, Any] | None = None,
    ) -> list[dict[str, Decimal | int | str | None]]:
        n = len(bars)
        closes = [b.close for b in bars]
        sma50_s = simple_moving_average_series(closes, 50)
        sma200_s = simple_moving_average_series(closes, 200)
        rsi14_s = rsi_wilder_series(closes, 14)
        rel_vol_s = relative_volume_series(bars, 20)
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

        q4 = Decimal("0.0001")
        req = self.metadata.required_bars
        out: list[dict[str, Decimal | int | str | None]] = [{} for _ in range(n)]
        for i in range(req - 1, n):
            sma50 = sma50_s[i]
            sma200 = sma200_s[i]
            roc63 = percentage_return(closes[i - 63], closes[i]) if i >= 63 else None
            a_rs = asset_rs_s[i]
            b_i = bench_idx_map[i]
            b_rs = bench_wrs_s[b_i] if b_i >= 0 else None
            out[i] = {
                "close": closes[i],
                "sma_50": price(sma50) if sma50 is not None else None,
                "sma_200": price(sma200) if sma200 is not None else None,
                "roc_63": roc63.quantize(q4) if roc63 is not None else None,
                "rsi_14": rsi14_s[i],
                "rel_volume": rel_vol_s[i],
                "asset_rs_return": a_rs.quantize(q4) if a_rs is not None else None,
                "bench_rs_return": b_rs.quantize(q4) if b_rs is not None else None,
                "universe_rs_rank": None,
            }
        return out

    def compute_indicators(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar],
        eval_input: StrategyEvaluationInput,
    ) -> dict[str, Decimal | int | str | None]:
        closes = [b.close for b in bars]
        curr_close = closes[-1]
        sma50 = simple_moving_average(closes[-50:], 50)
        sma200 = simple_moving_average(closes[-200:], 200)
        roc63 = percentage_return(closes[-64], curr_close) if len(closes) >= 64 else None
        rsi14 = rsi_wilder(closes, 14)
        rel_vol = relative_volume(bars, 20)
        asset_rs = weighted_relative_strength_return(closes[-252:])
        bench_rs = (
            weighted_relative_strength_return([b.close for b in benchmark_bars[-252:]])
            if len(benchmark_bars) >= 252
            else None
        )
        return {
            "close": curr_close,
            "sma_50": price(sma50) if sma50 is not None else None,
            "sma_200": price(sma200) if sma200 is not None else None,
            "roc_63": roc63.quantize(Decimal("0.0001")) if roc63 is not None else None,
            "rsi_14": rsi14,
            "rel_volume": rel_vol,
            "asset_rs_return": asset_rs.quantize(Decimal("0.0001")) if asset_rs is not None else None,
            "bench_rs_return": bench_rs.quantize(Decimal("0.0001")) if bench_rs is not None else None,
            "universe_rs_rank": eval_input.universe_rs_rank,
        }

    def evaluate_entry(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[bool, list[RuleCheck]]:
        p = self._params
        curr_close = bars[-1].close
        sma50 = indicators["sma_50"]
        sma200 = indicators["sma_200"]
        roc63 = indicators["roc_63"]
        rsi14 = indicators["rsi_14"]
        rel_vol = indicators["rel_volume"]
        asset_rs = indicators["asset_rs_return"]
        bench_rs = indicators["bench_rs_return"]
        rs_rank = indicators["universe_rs_rank"]

        score = 0
        trend_ok = isinstance(sma50, Decimal) and isinstance(sma200, Decimal) and curr_close > sma50 > sma200
        if trend_ok:
            score += 30
        mom_ok = (
            isinstance(roc63, Decimal)
            and isinstance(rsi14, Decimal)
            and roc63 > Decimal("0")
            and Decimal("50") <= rsi14 <= Decimal("80")
        )
        if mom_ok:
            score += 25
        vol_ok = isinstance(rel_vol, Decimal) and rel_vol >= p.min_rel_volume
        if vol_ok:
            score += 20

        rs_available = isinstance(rs_rank, Decimal) or (
            isinstance(asset_rs, Decimal) and isinstance(bench_rs, Decimal)
        )
        rs_ok = False
        if isinstance(rs_rank, Decimal):
            rs_ok = rs_rank >= p.min_rs_rank
        elif isinstance(asset_rs, Decimal) and isinstance(bench_rs, Decimal):
            rs_ok = asset_rs >= bench_rs
        if rs_ok:
            score += 25

        score_ok = score >= p.min_composite_score and (rs_available or not p.require_relative_strength)
        checks = [
            RuleCheck(
                code="factor_trend_30",
                description="Trend factor (30 pts): close > SMA(50) > SMA(200)",
                passed=trend_ok,
                observed=f"close={curr_close}, sma50={sma50}, sma200={sma200}",
                threshold="close > SMA50 > SMA200",
                status="PASS" if trend_ok else "FAIL",
            ),
            RuleCheck(
                code="factor_momentum_25",
                description="Momentum factor (25 pts): ROC(63) > 0 and RSI(14) in [50, 80]",
                passed=mom_ok,
                observed=f"roc63={roc63}, rsi={rsi14}",
                threshold="roc63 > 0 and 50 <= rsi <= 80",
                status="PASS" if mom_ok else "FAIL",
            ),
            RuleCheck(
                code="factor_volume_20",
                description=f"Volume factor (20 pts): RelVol(20) >= {p.min_rel_volume}",
                passed=vol_ok,
                observed=str(rel_vol),
                threshold=f">= {p.min_rel_volume}",
                status="PASS" if vol_ok else "FAIL",
            ),
            RuleCheck(
                code="factor_relative_strength_25",
                description="Relative Strength factor (25 pts) vs benchmark or peer rank",
                passed=(rs_ok if rs_available else not p.require_relative_strength),
                observed=(
                    f"rank={rs_rank}, asset_rs={asset_rs}, bench_rs={bench_rs}"
                    if rs_available
                    else "Unavailable benchmark or peer RS"
                ),
                threshold=f"rank >= {p.min_rs_rank} or excess RS >= 0",
                status="PASS" if rs_ok else ("UNAVAILABLE_DATA" if not rs_available else "FAIL"),
            ),
            RuleCheck(
                code="multifactor_composite_score",
                description=f"Composite factor score >= {p.min_composite_score}/100",
                passed=score_ok,
                observed=f"{score}/100",
                threshold=f">= {p.min_composite_score}/100",
                status="PASS" if score_ok else "FAIL",
            ),
        ]
        return score_ok, checks

    def evaluate_exit(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        curr_close = bars[-1].close
        sma50 = indicators["sma_50"]
        stop_hit = (
            eval_input.open_stop_price is not None and curr_close <= eval_input.open_stop_price
        )
        below_50 = isinstance(sma50, Decimal) and curr_close < sma50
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
                threshold=f"< {sma50}",
                category="exit_rule",
                status="PASS" if below_50 else "FAIL",
            ),
        ]
        return stop_hit or below_50, checks

    def compute_stop_loss(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],  # noqa: ARG002
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[Decimal | None, Decimal | None, str]:
        stop_px = price(bars[-1].close * (Decimal("1") - self._params.max_stop_fraction))
        return stop_px, None, f"Multi-factor protective stop {self._params.max_stop_fraction:.1%} below entry"


RESEARCH_STRATEGY_BUILDERS = {
    "quant_momentum": lambda overrides=None: QuantMomentumStrategy(
        QuantMomentumParameters(**overrides) if overrides else None
    ),
    "minervini": lambda overrides=None: MinerviniTrendTemplateStrategy(
        MinerviniParameters(**overrides) if overrides else None
    ),
    "quant_mean_reversion": lambda overrides=None: QuantMeanReversionStrategy(
        QuantMeanReversionParameters(**overrides) if overrides else None
    ),
    "weinstein": lambda overrides=None: WeinsteinStageAnalysisStrategy(
        WeinsteinParameters(**overrides) if overrides else None
    ),
    "sample_sma_volume": lambda _overrides=None: SampleSmaVolumeStrategy(),
    "oneil": lambda overrides=None: ONeilCanSlimStrategy(
        ONeilParameters(**overrides) if overrides else None
    ),
    "quant_multifactor": lambda overrides=None: QuantMultiFactorStrategy(
        QuantMultiFactorParameters(**overrides) if overrides else None
    ),
}


def is_research_strategy_implemented(code: str) -> bool:
    return code.strip().lower() in RESEARCH_STRATEGY_BUILDERS


def get_research_strategy(
    code: str, *, param_overrides: dict[str, object] | None = None
) -> BaseStrategy:
    key = code.strip().lower()
    builder = RESEARCH_STRATEGY_BUILDERS.get(key)
    if builder is None:
        raise ValueError(f"Unknown or unimplemented research strategy: {code!r}")
    return builder(param_overrides)


def list_research_strategy_metadata() -> list[StrategyMetadata]:
    return [builder(None).metadata for builder in RESEARCH_STRATEGY_BUILDERS.values()]
