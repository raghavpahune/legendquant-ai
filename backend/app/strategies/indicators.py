"""Indicator math on decimals. Windows use only the bars passed in."""

from decimal import Decimal


def simple_moving_average(values: list[Decimal], period: int) -> Decimal | None:
    if period <= 0 or len(values) < period:
        return None
    window = values[-period:]
    return sum(window, Decimal("0")) / Decimal(period)
