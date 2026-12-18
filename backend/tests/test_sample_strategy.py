"""Tests for the experimental sample SMA+volume strategy."""

from decimal import Decimal

from app.strategies.sample_sma import PERIOD, bullish_cross, close_below_average
from tests.conftest import make_bar


def test_bullish_cross_requires_crossover_and_volume_above_average() -> None:
    bars = [
        make_bar(f"2024-01-{day:02d}T09:15:00+05:30", close="100", volume=1000)
        for day in range(1, PERIOD + 1)
    ]
    # Not enough bars yet (needs PERIOD + 1)
    assert bullish_cross(bars) is False

    # Close crosses above SMA, volume does NOT exceed average -> False
    no_vol_spike = bars + [
        make_bar("2024-01-11T09:15:00+05:30", close="110", volume=1000)
    ]
    assert bullish_cross(no_vol_spike) is False

    # Close crosses above SMA AND volume exceeds average -> True
    valid_cross = bars + [
        make_bar("2024-01-11T09:15:00+05:30", close="110", volume=2000)
    ]
    assert bullish_cross(valid_cross) is True

    # Already above SMA on both bars (not a fresh cross) -> False
    already_above = valid_cross + [
        make_bar("2024-01-12T09:15:00+05:30", close="112", volume=5000)
    ]
    assert bullish_cross(already_above) is False


def test_close_below_average() -> None:
    bars = [
        make_bar(f"2024-01-{day:02d}T09:15:00+05:30", close="100", volume=1000)
        for day in range(1, PERIOD)
    ]
    assert close_below_average(bars) is False

    at_avg = bars + [make_bar("2024-01-10T09:15:00+05:30", close="100")]
    assert close_below_average(at_avg) is False

    below_avg = bars + [make_bar("2024-01-10T09:15:00+05:30", close=Decimal("99.9"))]
    assert close_below_average(below_avg) is True
