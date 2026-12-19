"""Experimental sample rule.

This is not a published system and it is not an implementation of Minervini,
O'Neil, Weinstein, or any other named investor. A long signal requires the
close to cross above its simple moving average and volume to exceed its own
simple moving average. The exit used by the simulator is separate: a protective
stop, or a later close back under the average.
"""

from collections import deque
from collections.abc import Mapping, Sequence
from decimal import Decimal
from typing import Any

from app.core.money import price
from app.market_data.bars import Bar
from app.strategies.framework import (
    BaseStrategy,
    RuleCheck,
    StrategyClassification,
    StrategyEvaluationInput,
    StrategyMetadata,
)
from app.strategies.indicators import simple_moving_average, simple_moving_average_series

STRATEGY_CODE = "sample_sma_volume"
STRATEGY_NAME = "Sample SMA and volume cross"
PERIOD = 10


def _tail(bars: Sequence[Bar], count: int) -> Sequence[Bar]:
    if isinstance(bars, (list, tuple)):
        return bars[-count:]
    return list(deque(bars, maxlen=count))


def bullish_cross(bars: Sequence[Bar], period: int = PERIOD) -> bool:
    if period <= 0 or len(bars) < period + 1:
        return False
    window = _tail(bars, period + 1)
    closes = [bar.close for bar in window]
    volumes = [Decimal(bar.volume) for bar in window]
    previous_average = simple_moving_average(closes[:-1], period)
    current_average = simple_moving_average(closes, period)
    volume_average = simple_moving_average(volumes, period)
    if previous_average is None or current_average is None or volume_average is None:
        return False
    crossed = closes[-2] <= previous_average and closes[-1] > current_average
    return crossed and volumes[-1] > volume_average


def close_below_average(bars: Sequence[Bar], period: int = PERIOD) -> bool:
    if period <= 0 or len(bars) < period:
        return False
    window = _tail(bars, period)
    closes = [bar.close for bar in window]
    current_average = simple_moving_average(closes, period)
    if current_average is None:
        return False
    return closes[-1] < current_average


class SampleSmaVolumeStrategy(BaseStrategy):
    """Framework adapter preserving the Phase 1-3 experimental SMA/volume rule."""

    def __init__(
        self,
        *,
        period: int = PERIOD,
        stop_fraction: Decimal = Decimal("0.02"),
    ) -> None:
        if period <= 0:
            raise ValueError("period must be >= 1")
        if not (Decimal("0") < stop_fraction < Decimal("1")):
            raise ValueError("stop_fraction must be in (0, 1)")
        self._period = period
        self._stop_fraction = stop_fraction

    @property
    def metadata(self) -> StrategyMetadata:
        return StrategyMetadata(
            code=STRATEGY_CODE,
            name=STRATEGY_NAME,
            version="1.0.0",
            origin="Internal Experimental Baseline (Not a named investor)",
            classification=StrategyClassification.EXPERIMENTAL,
            status="experimental",
            required_bars=self._period + 1,
            published_methodology="None — internal vertical-slice experimental fixture rule.",
            algorithmic_interpretation=(
                f"Requires previous close <= SMA({self._period})[t-1], current close > "
                f"SMA({self._period})[t], and volume > {self._period}-bar average volume."
            ),
            required_data=("Daily or intraday chronological OHLCV bars",),
            configurable_parameters={
                "period": {"default": str(PERIOD), "description": "SMA lookback window"},
                "stop_fraction": {"default": "0.02", "description": "Fixed stop fraction"},
            },
            entry_conditions_summary=f"Close crosses above SMA({self._period}) on above-average volume.",
            exit_conditions_summary=f"Close falls below SMA({self._period}) or protective stop hit.",
            stop_loss_logic=f"Fixed percentage stop {self._stop_fraction} below entry close.",
            risk_profile="Experimental baseline fixture; not research-validated.",
            known_limitations=(
                "Synthetic fixture baseline only; not based on published institutional research.",
                "Short 10-bar window creates frequent whipsaws in range-bound markets.",
            ),
            research_category="Volume-Based",
            required_indicators=(f"SMA({self._period})", f"Volume SMA({self._period})"),
            risk_rules_summary=f"Fixed {self._stop_fraction:.1%} stop below entry; exit on close below SMA({self._period}).",
        )

    def precompute_series(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar] = (),  # noqa: ARG002
        *,
        precomputed_benchmark: Mapping[str, Any] | None = None,  # noqa: ARG002
    ) -> list[dict[str, Decimal | int | str | None]]:
        n = len(bars)
        closes = [b.close for b in bars]
        volumes = [Decimal(b.volume) for b in bars]
        sma_s = simple_moving_average_series(closes, self._period)
        vol_s = simple_moving_average_series(volumes, self._period)
        q2 = Decimal("0.01")
        out: list[dict[str, Decimal | int | str | None]] = [{} for _ in range(n)]
        for i in range(1, n):
            prev_sma = sma_s[i - 1]
            curr_sma = sma_s[i]
            avg_vol = vol_s[i]
            out[i] = {
                "close": closes[i],
                "prev_close": closes[i - 1],
                "prev_sma": price(prev_sma) if prev_sma is not None else None,
                "sma": price(curr_sma) if curr_sma is not None else None,
                "volume": bars[i].volume,
                "avg_volume": avg_vol.quantize(q2) if avg_vol is not None else None,
            }
        return out

    def compute_indicators(
        self,
        bars: Sequence[Bar],
        benchmark_bars: Sequence[Bar],  # noqa: ARG002
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> dict[str, Decimal | int | str | None]:
        closes = [b.close for b in bars[-(self._period + 1) :]]
        volumes = [Decimal(b.volume) for b in bars[-self._period :]]
        prev_sma = simple_moving_average(closes[:-1], self._period)
        curr_sma = simple_moving_average(closes, self._period)
        avg_vol = simple_moving_average(volumes, self._period)
        return {
            "close": bars[-1].close,
            "prev_close": closes[-2],
            "prev_sma": price(prev_sma) if prev_sma is not None else None,
            "sma": price(curr_sma) if curr_sma is not None else None,
            "volume": bars[-1].volume,
            "avg_volume": avg_vol.quantize(Decimal("0.01")) if avg_vol is not None else None,
        }

    def evaluate_entry(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[bool, list[RuleCheck]]:
        prev_close = indicators["prev_close"]
        curr_close = indicators["close"]
        prev_sma = indicators["prev_sma"]
        curr_sma = indicators["sma"]
        vol = bars[-1].volume
        avg_vol = indicators["avg_volume"]

        assert isinstance(prev_close, Decimal)
        assert isinstance(curr_close, Decimal)
        assert isinstance(prev_sma, Decimal)
        assert isinstance(curr_sma, Decimal)
        assert isinstance(avg_vol, Decimal)

        crossed = prev_close <= prev_sma and curr_close > curr_sma
        vol_ok = Decimal(vol) > avg_vol
        checks = [
            RuleCheck(
                code="sma_bullish_cross",
                description=f"Close crosses above SMA({self._period})",
                passed=crossed,
                observed=f"prev={prev_close} (SMA={prev_sma}), curr={curr_close} (SMA={curr_sma})",
                threshold="prev <= prev_SMA and curr > curr_SMA",
                status="PASS" if crossed else "FAIL",
            ),
            RuleCheck(
                code="volume_above_average",
                description=f"Volume exceeds {self._period}-bar average",
                passed=vol_ok,
                observed=str(vol),
                threshold=f"> {avg_vol}",
                status="PASS" if vol_ok else "FAIL",
            ),
        ]
        return crossed and vol_ok, checks

    def evaluate_exit(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],
        eval_input: StrategyEvaluationInput,
    ) -> tuple[bool, list[RuleCheck]]:
        curr_close = bars[-1].close
        curr_sma = indicators["sma"]
        assert isinstance(curr_sma, Decimal)
        stop_hit = (
            eval_input.open_stop_price is not None
            and curr_close <= eval_input.open_stop_price
        )
        below_sma = curr_close < curr_sma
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
                code="close_below_sma",
                description=f"Close fell below SMA({self._period})",
                passed=below_sma,
                observed=str(curr_close),
                threshold=f"< {curr_sma}",
                category="exit_rule",
                status="PASS" if below_sma else "FAIL",
            ),
        ]
        return stop_hit or below_sma, checks

    def compute_stop_loss(
        self,
        bars: Sequence[Bar],
        indicators: dict[str, Decimal | int | str | None],  # noqa: ARG002
        eval_input: StrategyEvaluationInput,  # noqa: ARG002
    ) -> tuple[Decimal | None, Decimal | None, str]:
        stop_px = price(bars[-1].close * (Decimal("1") - self._stop_fraction))
        return stop_px, None, f"Experimental fixed {self._stop_fraction:.2%} stop below close"
