"""Tests for OHLC validation, timezone normalization, and series quality checks."""

from datetime import date
from decimal import Decimal

import pytest

from app.market_data.quality import (
    duplicate_timestamps,
    missing_weekdays,
    out_of_order,
    series_issues,
    validate_ohlc,
)
from tests.conftest import make_bar


def test_validate_ohlc_accepts_valid_bar() -> None:
    assert (
        validate_ohlc(
            Decimal("100"),
            Decimal("105"),
            Decimal("99"),
            Decimal("102"),
            1000,
        )
        == "ok"
    )


@pytest.mark.parametrize(
    ("open_", "high", "low", "close", "volume"),
    [
        (Decimal("NaN"), Decimal("101"), Decimal("99"), Decimal("100"), 100),
        (Decimal("sNaN"), Decimal("101"), Decimal("99"), Decimal("100"), 100),
        (Decimal("Infinity"), Decimal("Infinity"), Decimal("99"), Decimal("100"), 100),
        (Decimal("100"), Decimal("101"), Decimal("-Infinity"), Decimal("100"), 100),
        (Decimal("0"), Decimal("101"), Decimal("99"), Decimal("100"), 100),
        (Decimal("-10"), Decimal("101"), Decimal("-10"), Decimal("100"), 100),
        (Decimal("100"), Decimal("98"), Decimal("99"), Decimal("100"), 100),
        (Decimal("102"), Decimal("101"), Decimal("99"), Decimal("100"), 100),
        (Decimal("100"), Decimal("101"), Decimal("99"), Decimal("98"), 100),
        (Decimal("100"), Decimal("101"), Decimal("99"), Decimal("100"), -1),
        (None, Decimal("101"), Decimal("99"), Decimal("100"), 100),
        (Decimal("100"), Decimal("101"), Decimal("99"), Decimal("100"), None),
        (Decimal("100"), Decimal("101"), Decimal("99"), Decimal("100"), True),
    ],
)
def test_validate_ohlc_rejects_invalid_values_without_crashing(
    open_, high, low, close, volume
) -> None:
    assert validate_ohlc(open_, high, low, close, volume) != "ok"


def test_timestamp_comparison_normalizes_timezones_and_detects_equivalents() -> None:
    # 09:15+05:30 == 03:45+00:00 (equivalent instant -> duplicate!)
    # 05:00+00:00 == 10:30+05:30 (later than 09:15+05:30 despite smaller local hour!)
    times_ordered = [
        "2024-01-01T09:15:00+05:30",
        "2024-01-01T05:00:00+00:00",
    ]
    assert out_of_order(times_ordered) is False

    times_unordered = [
        "2024-01-01T05:00:00+00:00",
        "2024-01-01T09:15:00+05:30",
    ]
    assert out_of_order(times_unordered) is True

    dups = duplicate_timestamps(
        [
            "2024-01-01T09:15:00+05:30",
            "2024-01-01T03:45:00+00:00",
        ]
    )
    assert len(dups) == 1


def test_series_issues_rejects_empty_mixed_instruments_and_bad_timestamps() -> None:
    assert series_issues([]) != []

    mixed_symbol = [
        make_bar("2024-01-01T09:15:00+05:30", symbol="AAA"),
        make_bar("2024-01-02T09:15:00+05:30", symbol="BBB"),
    ]
    assert any("symbol" in issue for issue in series_issues(mixed_symbol))

    mixed_exchange = [
        make_bar("2024-01-01T09:15:00+05:30", exchange="NSE"),
        make_bar("2024-01-02T09:15:00+05:30", exchange="BSE"),
    ]
    assert any("exchange" in issue for issue in series_issues(mixed_exchange))

    mixed_tf = [
        make_bar("2024-01-01T09:15:00+05:30", timeframe="1d"),
        make_bar("2024-01-02T09:15:00+05:30", timeframe="5m"),
    ]
    assert any("timeframe" in issue for issue in series_issues(mixed_tf))

    bad_ts = [make_bar("not-a-timestamp"), make_bar("2024-01-02T09:15:00")]
    assert any("timestamp" in issue for issue in series_issues(bad_ts))


def test_series_issues_respects_exchange_holidays_and_detects_missing_sessions() -> None:
    # 2024-01-25 (Thu), 2024-01-26 (Fri - Republic Day holiday), 2024-01-29 (Mon)
    bars = [
        make_bar("2024-01-25T09:15:00+05:30", exchange="NSE"),
        make_bar("2024-01-29T09:15:00+05:30", exchange="NSE"),
    ]
    # Without holiday calendar, Jan 26 is missing
    assert missing_weekdays([b.bar_time for b in bars]) == ["2024-01-26"]
    assert any("missing" in issue for issue in series_issues(bars))

    # With Jan 26 declared as an exchange holiday, no session is missing
    assert (
        missing_weekdays([b.bar_time for b in bars], holidays={date(2024, 1, 26)}) == []
    )
    assert series_issues(bars, holidays={date(2024, 1, 26)}) == []


def test_series_issues_catches_unflagged_nan_bar() -> None:
    bad_bar = make_bar(
        "2024-01-01T09:15:00+05:30",
        open_=Decimal("NaN"),
        quality_status="ok",
    )
    assert series_issues([bad_bar]) != []
