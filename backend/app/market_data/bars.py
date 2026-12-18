"""In-memory bar used by research and the paper simulator."""

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class Bar:
    symbol: str
    exchange: str
    timeframe: str
    bar_time: str
    open: Decimal
    high: Decimal
    low: Decimal
    close: Decimal
    volume: int
    source: str
    quality_status: str
