"""Demo transaction schedule.

DEMO_V1 is a synthetic fee and slippage assumption for software checks.
It is not the current NSE, BSE, STT, stamp duty, SEBI, or GST rate card.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.core.money import to_decimal


@dataclass(frozen=True)
class CostSchedule:
    code: str
    slippage_bps: Decimal
    fee_bps: Decimal
    note: str

    def __post_init__(self) -> None:
        slip = to_decimal(self.slippage_bps, name="slippage_bps")
        fee = to_decimal(self.fee_bps, name="fee_bps")
        if slip < 0:
            raise ValueError(f"slippage_bps cannot be negative: {slip}")
        if fee < 0:
            raise ValueError(f"fee_bps cannot be negative: {fee}")


DEMO_V1 = CostSchedule(
    code="DEMO_V1",
    slippage_bps=Decimal("5"),
    fee_bps=Decimal("5"),
    note=(
        "Synthetic schedule for software verification. "
        "Not a statutory NSE/BSE rate card."
    ),
)
