"""Bar and series validation. These checks never invent or mutate missing prices."""

from collections.abc import Iterable
from datetime import date, datetime, timedelta, timezone, tzinfo
from decimal import Decimal
import math
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.market_data.bars import Bar


def _resolve_market_tz() -> tzinfo:
    try:
        return ZoneInfo("Asia/Kolkata")
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


MARKET_TZ = _resolve_market_tz()


def parse_timestamp(raw: str) -> datetime:
    """Parse an ISO-8601 timestamp with timezone offset and normalize to Asia/Kolkata."""
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("timestamp must be a non-empty string")
    parsed = datetime.fromisoformat(raw.strip())
    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(f"timestamp must include timezone offset: {raw!r}")
    return parsed.astimezone(MARKET_TZ)


def _check_price_value(value: object) -> tuple[Decimal | None, str | None]:
    if value is None:
        return None, "missing_value"
    if isinstance(value, bool):
        return None, "invalid_price_type"
    if isinstance(value, float):
        if not math.isfinite(value):
            return None, "non_finite_price"
        return None, "invalid_price_type"
    if isinstance(value, Decimal):
        if not value.is_finite():
            return None, "non_finite_price"
        return value, None
    if isinstance(value, int):
        return Decimal(value), None
    return None, "invalid_price_type"


def validate_ohlc(open_: object, high: object, low: object, close: object, volume: object) -> str:
    """Validate OHLC prices and volume without crashing on NaN, Infinity, None, or bad types."""
    if volume is None:
        return "missing_value"

    parsed_prices: list[Decimal] = []
    for raw_price in (open_, high, low, close):
        dec_price, err = _check_price_value(raw_price)
        if err is not None or dec_price is None:
            return err or "invalid_price_type"
        parsed_prices.append(dec_price)

    if isinstance(volume, bool) or not isinstance(volume, int):
        return "invalid_volume"
    if volume < 0:
        return "negative_volume"

    o, h, l, c = parsed_prices
    if min(o, h, l, c) <= 0:
        return "non_positive_price"
    if h < l:
        return "high_below_low"
    if c > h or c < l or o > h or o < l:
        return "price_outside_range"
    return "ok"


def duplicate_timestamps(bar_times: list[str]) -> list[str]:
    """Return raw timestamps whose normalized UTC instant appears more than once."""
    seen: set[datetime] = set()
    dup_instants: set[datetime] = set()
    duplicates: list[str] = []
    for bar_time in bar_times:
        try:
            instant = parse_timestamp(bar_time).astimezone(timezone.utc)
        except ValueError:
            continue
        if instant in seen and instant not in dup_instants:
            duplicates.append(bar_time)
            dup_instants.add(instant)
        seen.add(instant)
    return duplicates


def out_of_order(bar_times: list[str]) -> bool:
    """Return True if parsed timestamps are not monotonically non-decreasing in UTC."""
    try:
        instants = [parse_timestamp(item).astimezone(timezone.utc) for item in bar_times]
    except ValueError:
        return True
    return instants != sorted(instants)


def invalid_timestamps(bar_times: list[str]) -> list[str]:
    """Return timestamps that fail timezone-aware ISO-8601 parsing."""
    bad: list[str] = []
    for item in bar_times:
        try:
            parse_timestamp(item)
        except ValueError:
            bad.append(item)
    return bad


def missing_weekdays(
    bar_times: list[str],
    *,
    holidays: Iterable[date] | None = None,
) -> list[str]:
    """Weekday dates in Asia/Kolkata missing between first and last bar, excluding holidays."""
    if len(bar_times) < 2:
        return []
    holiday_dates = set(holidays or ())
    dates = [parse_timestamp(item).date() for item in bar_times]
    present = set(dates)
    cursor = min(dates)
    end = max(dates)
    missing: list[str] = []
    while cursor <= end:
        if cursor.weekday() < 5 and cursor not in present and cursor not in holiday_dates:
            missing.append(cursor.isoformat())
        cursor += timedelta(days=1)
    return missing


def series_issues(
    bars: list[Bar],
    *,
    holidays: Iterable[date] | None = None,
    check_missing_sessions: bool = True,
) -> list[str]:
    """Validate structural, temporal, instrument, and OHLC integrity of a bar series."""
    if not bars:
        return ["empty bar series"]

    issues: list[str] = []

    symbols = {bar.symbol.strip() for bar in bars}
    exchanges = {bar.exchange.strip() for bar in bars}
    timeframes = {bar.timeframe.strip() for bar in bars}
    if "" in symbols or len(symbols) > 1:
        issues.append(f"inconsistent or missing symbol in series: {sorted(symbols)}")
    if "" in exchanges or len(exchanges) > 1:
        issues.append(f"inconsistent or missing exchange in series: {sorted(exchanges)}")
    if "" in timeframes or len(timeframes) > 1:
        issues.append(f"inconsistent or missing timeframe in series: {sorted(timeframes)}")

    times = [bar.bar_time for bar in bars]
    bad_ts = invalid_timestamps(times)
    if bad_ts:
        issues.append(f"invalid timestamps: {', '.join(bad_ts)}")
    else:
        duplicates = duplicate_timestamps(times)
        if duplicates:
            issues.append(f"duplicate timestamps: {', '.join(duplicates)}")
        if out_of_order(times):
            issues.append("bars are out of order")
        if check_missing_sessions:
            missing = missing_weekdays(times, holidays=holidays)
            if missing:
                issues.append(f"missing trading sessions: {', '.join(missing)}")

    bad_bars = [
        bar.bar_time
        for bar in bars
        if bar.quality_status != "ok"
        or validate_ohlc(bar.open, bar.high, bar.low, bar.close, bar.volume) != "ok"
    ]
    if bad_bars:
        issues.append(f"invalid bars: {', '.join(bad_bars)}")

    return issues
