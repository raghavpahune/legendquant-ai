"""Load the checked-in fictional sample file. This is not a market feed."""

import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from app.market_data.bars import Bar
from app.market_data.quality import validate_ohlc


def _parse_csv_decimal(raw: str | None, field_name: str) -> Decimal:
    if raw is None or not raw.strip():
        raise ValueError(f"Sample row is missing {field_name}")
    try:
        return Decimal(raw.strip())
    except InvalidOperation as exc:
        raise ValueError(f"Invalid decimal for {field_name}: {raw!r}") from exc


def _parse_csv_int(raw: str | None, field_name: str) -> int:
    if raw is None or not raw.strip():
        raise ValueError(f"Sample row is missing {field_name}")
    try:
        return int(raw.strip())
    except ValueError as exc:
        raise ValueError(f"Invalid integer for {field_name}: {raw!r}") from exc


def load_sample_bars(path: Path) -> list[Bar]:
    if not path.exists():
        raise FileNotFoundError(f"Sample file not found: {path}")
    bars: list[Bar] = []
    with path.open(newline="", encoding="utf-8") as handle:
        reader = csv.DictReader(handle)
        required = {
            "symbol",
            "exchange",
            "timeframe",
            "bar_time",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "source",
        }
        if reader.fieldnames is None or not required.issubset(set(reader.fieldnames)):
            raise ValueError("Sample file is missing required columns")
        for row in reader:
            if row["source"] != "sample_file":
                raise ValueError("Sample loader refused a row whose source is not sample_file")
            open_ = _parse_csv_decimal(row.get("open"), "open")
            high = _parse_csv_decimal(row.get("high"), "high")
            low = _parse_csv_decimal(row.get("low"), "low")
            close = _parse_csv_decimal(row.get("close"), "close")
            volume = _parse_csv_int(row.get("volume"), "volume")
            bars.append(
                Bar(
                    symbol=(row.get("symbol") or "").strip(),
                    exchange=(row.get("exchange") or "").strip(),
                    timeframe=(row.get("timeframe") or "").strip(),
                    bar_time=(row.get("bar_time") or "").strip(),
                    open=open_,
                    high=high,
                    low=low,
                    close=close,
                    volume=volume,
                    source=row["source"],
                    quality_status=validate_ohlc(open_, high, low, close, volume),
                )
            )
    if not bars:
        raise ValueError("Sample file has no bars")
    return bars


def bars_to_frame(bars: list[Bar]):
    """Optional pandas view for research. The simulator does not use this frame."""
    import pandas as pd

    return pd.DataFrame(
        [
            {
                "symbol": bar.symbol,
                "bar_time": bar.bar_time,
                "open": bar.open,
                "high": bar.high,
                "low": bar.low,
                "close": bar.close,
                "volume": bar.volume,
                "source": bar.source,
                "quality_status": bar.quality_status,
            }
            for bar in bars
        ]
    )
