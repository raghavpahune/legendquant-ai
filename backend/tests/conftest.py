"""Shared deterministic fixtures for Phase 1 unit tests."""

from decimal import Decimal
from pathlib import Path
import sys

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.execution.costs import CostSchedule
from app.market_data.bars import Bar
from app.risk.engine import RiskLimits


def make_bar(
    bar_time: str,
    open_: str | Decimal = "100",
    high: str | Decimal = "101",
    low: str | Decimal = "99",
    close: str | Decimal = "100",
    volume: int = 1000,
    *,
    symbol: str = "TEST",
    exchange: str = "SAMPLE",
    timeframe: str = "1d",
    source: str = "sample_file",
    quality_status: str = "ok",
) -> Bar:
    return Bar(
        symbol=symbol,
        exchange=exchange,
        timeframe=timeframe,
        bar_time=bar_time,
        open=Decimal(str(open_)) if isinstance(open_, str) else open_,
        high=Decimal(str(high)) if isinstance(high, str) else high,
        low=Decimal(str(low)) if isinstance(low, str) else low,
        close=Decimal(str(close)) if isinstance(close, str) else close,
        volume=volume,
        source=source,
        quality_status=quality_status,
    )


@pytest.fixture
def default_limits() -> RiskLimits:
    return RiskLimits.demo_defaults()


@pytest.fixture
def zero_costs() -> CostSchedule:
    return CostSchedule(
        code="ZERO",
        slippage_bps=Decimal("0"),
        fee_bps=Decimal("0"),
        note="Zero-cost deterministic test schedule",
    )


@pytest.fixture
def sample_csv_path() -> Path:
    return Path(__file__).resolve().parents[2] / "data" / "sample" / "lqdemo_daily.csv"
