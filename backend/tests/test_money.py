"""Tests for Decimal-only monetary precision and boundary validation."""

from decimal import Decimal

import pytest

from app.core.money import fee_cash, floor_units, money, price


def test_price_and_money_rounding_rules() -> None:
    assert price(Decimal("100.12345")) == Decimal("100.1235")
    assert price(Decimal("100.12344")) == Decimal("100.1234")
    assert money(Decimal("12.345")) == Decimal("12.35")
    assert money(Decimal("12.344")) == Decimal("12.34")
    assert money(Decimal("-12.345")) == Decimal("-12.35")


@pytest.mark.parametrize("bad_value", [0.1, 100.5, True, False])
def test_money_and_price_reject_floats_and_booleans(bad_value) -> None:
    with pytest.raises(TypeError):
        price(bad_value)  # type: ignore[arg-type]
    with pytest.raises(TypeError):
        money(bad_value)  # type: ignore[arg-type]


@pytest.mark.parametrize(
    "bad_decimal",
    [Decimal("NaN"), Decimal("sNaN"), Decimal("Infinity"), Decimal("-Infinity")],
)
def test_money_and_price_reject_non_finite_decimals(bad_decimal: Decimal) -> None:
    with pytest.raises(ValueError):
        price(bad_decimal)
    with pytest.raises(ValueError):
        money(bad_decimal)


def test_price_and_non_negative_money_reject_negative_values() -> None:
    with pytest.raises(ValueError):
        price(Decimal("-0.01"))
    with pytest.raises(ValueError):
        money(Decimal("-1.00"), allow_negative=False)


def test_floor_units_prevents_negative_or_invalid_results() -> None:
    assert floor_units(Decimal("10000"), Decimal("2.2011")) == 4543
    assert floor_units(Decimal("0"), Decimal("2")) == 0
    assert floor_units(Decimal("-500"), Decimal("2")) == 0
    assert floor_units(Decimal("500"), Decimal("0")) == 0
    assert floor_units(Decimal("500"), Decimal("-2")) == 0
    with pytest.raises(TypeError):
        floor_units(100.0, Decimal("2"))  # type: ignore[arg-type]


def test_fee_cash_precision_and_negative_guards() -> None:
    assert fee_cash(Decimal("499979.865"), Decimal("5")) == Decimal("249.99")
    with pytest.raises(ValueError):
        fee_cash(Decimal("-100"), Decimal("5"))
    with pytest.raises(ValueError):
        fee_cash(Decimal("100"), Decimal("-1"))
    with pytest.raises(TypeError):
        fee_cash(100.0, Decimal("5"))  # type: ignore[arg-type]
