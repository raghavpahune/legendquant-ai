"""Experimental sample rule.

This is not a published system and it is not an implementation of Minervini,
O'Neil, Weinstein, or any other named investor. A long signal requires the
close to cross above its simple moving average and volume to exceed its own
simple moving average. The exit used by the simulator is separate: a protective
stop, or a later close back under the average.
"""

from collections import deque
from collections.abc import Sequence
from decimal import Decimal

from app.market_data.bars import Bar
from app.strategies.indicators import simple_moving_average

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
