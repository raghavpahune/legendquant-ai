"""Decimal helpers for prices and cash. Critical path rejects binary floats.

Rounding policy:
- Prices (`price`): quantized to 4 decimal places (`0.0001`) via `ROUND_HALF_UP`.
- Cash / P&L (`money`): quantized to 2 decimal places (`0.01`) via `ROUND_HALF_UP`.
- Share quantities (`floor_units`): rounded down via `ROUND_FLOOR` to non-negative integers.
"""

from decimal import Decimal, InvalidOperation, ROUND_FLOOR, ROUND_HALF_UP

PRICE = Decimal("0.0001")
MONEY = Decimal("0.01")


def to_decimal(value: object, *, name: str = "value") -> Decimal:
    """Convert an exact numeric input to a finite Decimal, rejecting floats and bools."""
    if isinstance(value, bool):
        raise TypeError(f"{name} cannot be a boolean")
    if isinstance(value, float):
        raise TypeError(f"{name} cannot be a binary float; pass Decimal, int, or str")
    if isinstance(value, Decimal):
        result = value
    elif isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"{name} cannot be empty")
        try:
            result = Decimal(stripped)
        except InvalidOperation as exc:
            raise ValueError(f"{name} is not a valid decimal: {value!r}") from exc
    else:
        raise TypeError(f"{name} must be Decimal, int, or str, got {type(value).__name__}")

    if not result.is_finite():
        raise ValueError(f"{name} must be finite, got {result!r}")
    return result


def price(value: Decimal | int | str) -> Decimal:
    """Validate and round a non-negative price to 4 decimal places (ROUND_HALF_UP)."""
    d = to_decimal(value, name="price")
    if d < 0:
        raise ValueError(f"price cannot be negative: {d}")
    return d.quantize(PRICE, rounding=ROUND_HALF_UP)


def money(value: Decimal | int | str, *, allow_negative: bool = True) -> Decimal:
    """Validate and round a cash or P&L amount to 2 decimal places (ROUND_HALF_UP)."""
    d = to_decimal(value, name="money")
    if not allow_negative and d < 0:
        raise ValueError(f"money amount cannot be negative: {d}")
    return d.quantize(MONEY, rounding=ROUND_HALF_UP)


def floor_units(amount: Decimal | int | str, distance: Decimal | int | str) -> int:
    """Floor units purchasable within budget; never returns negative counts."""
    budget = to_decimal(amount, name="amount")
    unit_distance = to_decimal(distance, name="distance")
    if budget <= 0 or unit_distance <= 0:
        return 0
    return int((budget / unit_distance).to_integral_value(rounding=ROUND_FLOOR))


def fee_cash(notional: Decimal | int | str, fee_bps: Decimal | int | str) -> Decimal:
    """Compute non-negative transaction fee in cash from notional and basis points."""
    gross_notional = to_decimal(notional, name="notional")
    bps = to_decimal(fee_bps, name="fee_bps")
    if gross_notional < 0:
        raise ValueError(f"notional cannot be negative: {gross_notional}")
    if bps < 0:
        raise ValueError(f"fee_bps cannot be negative: {bps}")
    return money(
        money(gross_notional, allow_negative=False) * bps / Decimal("10000"),
        allow_negative=False,
    )
