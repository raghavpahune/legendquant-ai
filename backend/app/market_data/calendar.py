"""NSE/BSE exchange session calendar, symbol normalization, and IST timestamp helpers."""

from collections.abc import Iterable
from datetime import date, datetime, time, timezone

from app.market_data.quality import MARKET_TZ, missing_weekdays, parse_timestamp

INDIAN_EQUITY_EXCHANGES = frozenset({"NSE", "BSE"})
SUPPORTED_EXCHANGES = frozenset({"NSE", "BSE", "SAMPLE"})
NSE_BSE_SESSION_OPEN = time(9, 15)
NSE_BSE_SESSION_CLOSE = time(15, 30)

# Selected major fixed/known NSE & BSE equity trading holidays (extensible via `holidays` arg).
KNOWN_NSE_BSE_HOLIDAYS: frozenset[date] = frozenset(
    {
        # 2024 major holidays
        date(2024, 1, 22),
        date(2024, 1, 26),
        date(2024, 3, 8),
        date(2024, 3, 25),
        date(2024, 3, 29),
        date(2024, 4, 11),
        date(2024, 4, 17),
        date(2024, 5, 1),
        date(2024, 6, 17),
        date(2024, 7, 17),
        date(2024, 8, 15),
        date(2024, 10, 2),
        date(2024, 11, 1),
        date(2024, 11, 15),
        date(2024, 12, 25),
        # 2025 major holidays
        date(2025, 2, 26),
        date(2025, 3, 14),
        date(2025, 3, 31),
        date(2025, 4, 10),
        date(2025, 4, 14),
        date(2025, 4, 18),
        date(2025, 5, 1),
        date(2025, 8, 15),
        date(2025, 8, 27),
        date(2025, 10, 2),
        date(2025, 10, 21),
        date(2025, 10, 22),
        date(2025, 11, 5),
        date(2025, 12, 25),
        # 2026 major fixed holidays
        date(2026, 1, 26),
        date(2026, 5, 1),
        date(2026, 10, 2),
        date(2026, 12, 25),
    }
)


def normalize_exchange_symbol(
    symbol: str, exchange: str | None = None
) -> tuple[str, str]:
    """Normalize NSE/BSE ticker notations (e.g. RELIANCE.NS, NSE:RELIANCE, 500325.BO)."""
    raw_sym = (symbol or "").strip().upper()
    raw_exch = (exchange or "").strip().upper()
    if not raw_sym:
        raise ValueError("symbol must be a non-empty string")

    inferred_exch = ""
    clean_sym = raw_sym

    if ":" in clean_sym:
        prefix, rest = clean_sym.split(":", 1)
        prefix = prefix.strip()
        clean_sym = rest.strip()
        if prefix in {"NSE", "NSE_EQ", "NFO"}:
            inferred_exch = "NSE"
        elif prefix in {"BSE", "BOM", "BSE_EQ", "BFO"}:
            inferred_exch = "BSE"
        elif prefix == "SAMPLE":
            inferred_exch = "SAMPLE"
        else:
            raise ValueError(f"Unsupported exchange prefix in symbol: {symbol!r}")

    if clean_sym.endswith(".NS"):
        clean_sym = clean_sym[:-3]
        inferred_exch = inferred_exch or "NSE"
    elif clean_sym.endswith(".BO"):
        clean_sym = clean_sym[:-3]
        inferred_exch = inferred_exch or "BSE"

    if clean_sym.endswith("-EQ"):
        clean_sym = clean_sym[:-3]
        inferred_exch = inferred_exch or "NSE"

    resolved_exch = raw_exch or inferred_exch
    if raw_exch and inferred_exch and raw_exch != inferred_exch:
        raise ValueError(
            f"Exchange conflict: symbol '{symbol}' implies '{inferred_exch}', got '{raw_exch}'"
        )
    if resolved_exch in {"BOM", "BSE_EQ"}:
        resolved_exch = "BSE"
    elif resolved_exch == "NSE_EQ":
        resolved_exch = "NSE"

    if resolved_exch not in SUPPORTED_EXCHANGES:
        raise ValueError(f"Unsupported exchange '{resolved_exch}' (expected one of NSE, BSE, SAMPLE)")
    if not clean_sym:
        raise ValueError(f"Normalized symbol cannot be empty for input {symbol!r}")
    return clean_sym, resolved_exch


def normalize_market_timestamp(
    raw: str | datetime,
    *,
    is_daily: bool = False,
) -> str:
    """Parse broker/CSV date or timestamp into timezone-aware Asia/Kolkata ISO-8601."""
    if isinstance(raw, datetime):
        dt = raw if raw.tzinfo is not None else raw.replace(tzinfo=MARKET_TZ)
        return dt.astimezone(MARKET_TZ).isoformat()

    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Timestamp must be a non-empty string")
    text = raw.strip()

    # Try strict ISO-8601 with explicit offset first (via existing quality parser)
    try:
        return parse_timestamp(text).isoformat()
    except ValueError:
        pass

    # Support bare EOD dates when parsing daily historical CSV/Bhavcopy files
    if is_daily:
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y", "%Y/%m/%d"):
            try:
                parsed_date = datetime.strptime(text, fmt).date()
                return datetime.combine(
                    parsed_date, NSE_BSE_SESSION_OPEN, tzinfo=MARKET_TZ
                ).isoformat()
            except ValueError:
                continue

    # Support naive broker datetime strings explicitly defined by Indian broker feeds as IST
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            naive = datetime.strptime(text, fmt)
            return naive.replace(tzinfo=MARKET_TZ).isoformat()
        except ValueError:
            continue

    raise ValueError(f"Invalid or timezone-ambiguous market timestamp: {raw!r}")


def is_indian_session_time(bar_time: str, *, exchange: str, timeframe: str) -> bool:
    """Verify intraday NSE/BSE bar timestamps sit within 09:15-15:30 Asia/Kolkata."""
    dt = parse_timestamp(bar_time)
    if dt.weekday() >= 5:
        return False
    if exchange in INDIAN_EQUITY_EXCHANGES and timeframe != "1d" and timeframe != "1w":
        t = dt.timetz().replace(tzinfo=None)
        return NSE_BSE_SESSION_OPEN <= t <= NSE_BSE_SESSION_CLOSE
    return True


def missing_exchange_sessions(
    bar_times: list[str],
    *,
    exchange: str,
    timeframe: str = "1d",
    holidays: Iterable[date] | None = None,
) -> list[str]:
    """Identify missing weekday sessions excluding exchange holidays (daily timeframe only)."""
    if timeframe != "1d":
        return []
    combined_holidays = set(holidays or ())
    if exchange in INDIAN_EQUITY_EXCHANGES:
        combined_holidays.update(KNOWN_NSE_BSE_HOLIDAYS)
    return missing_weekdays(bar_times, holidays=combined_holidays)


def to_utc_iso(bar_time: str) -> str:
    return parse_timestamp(bar_time).astimezone(timezone.utc).isoformat()
