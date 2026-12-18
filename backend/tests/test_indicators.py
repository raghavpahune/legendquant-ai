"""Tests for decimal indicator calculations."""

from decimal import Decimal

from app.strategies.indicators import simple_moving_average


def test_simple_moving_average_exact_decimal() -> None:
    values = [Decimal("100"), Decimal("102"), Decimal("104")]
    assert simple_moving_average(values, 3) == Decimal("102")
    assert simple_moving_average(values, 2) == Decimal("103")


def test_simple_moving_average_edge_cases() -> None:
    assert simple_moving_average([Decimal("100")], 2) is None
    assert simple_moving_average([Decimal("100")], 0) is None
    assert simple_moving_average([Decimal("100")], -3) is None
