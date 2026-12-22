"""Focused tests for Phase 4G-2 Step 1A exchange calendar domain contract and exceptions."""

from datetime import date, datetime, time, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from app.market_data.calendar import (
    CANONICAL_MARKET_TIMEZONE,
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    CalendarMode,
    CalendarSnapshot,
    CalendarVersionIdentity,
    CoverageStatus,
    ExchangeCalendarPort,
    ExchangeCoverageMetadata,
    ExchangeCoverageSummary,
    ExchangeSessionOverride,
    RegistryNoActiveVersionError,
    RegistryUnavailableError,
    ResolvedExchangeSession,
    SessionType,
    SessionWindow,
    SessionWindowType,
    SessionWindowUnverifiedError,
    SyntheticCalendarIsolationError,
    SyntheticSampleCalendarAdapter,
    UnverifiedCalendarHorizonError,
    VerificationStatus,
    VersionedExchangeCalendar,
    canonicalize_timezone_name,
    create_fail_closed_unverified_calendar,
    is_indian_session_time,
    missing_exchange_sessions,
    normalize_market_datetime,
    normalize_market_timestamp,
)
from app.market_data.quality import parse_timestamp
from app.market_data.sample import load_sample_bars
from app.services import exceptions as service_exceptions


def _complete_coverage(
    exchange: str,
    year: int,
    *,
    circular_id: str,
    end_date: date | None = None,
) -> ExchangeCoverageMetadata:
    return ExchangeCoverageMetadata(
        exchange=exchange,
        year=year,
        coverage_status=CoverageStatus.COMPLETE,
        coverage_start_date=date(year, 1, 1),
        coverage_end_date=end_date or date(year, 12, 31),
        annual_circular_id=circular_id,
        annual_source_url=f"https://example.invalid/{exchange.lower()}/{circular_id}",
        annual_source_sha256="0" * 64,
        verified_by="audit_fixture",
        verified_at=datetime(2026, 12, 20, 7, 0, tzinfo=timezone.utc),
    )


def _version_id(seq: int, tag: str) -> CalendarVersionIdentity:
    return CalendarVersionIdentity(
        version_seq=seq,
        version_tag=tag,
        calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        manifest_sha256=f"{seq:064x}",
    )


def test_domain_exceptions_hierarchy_and_deterministic_payloads() -> None:
    err_horizon = UnverifiedCalendarHorizonError(
        "Date exceeds verified horizon",
        exchange="BSE",
        session_date=date(2027, 1, 4),
        coverage_end_date=date(2026, 12, 31),
        version_seq=2,
        version_tag="cal-v2",
        coverage_status=CoverageStatus.COMPLETE,
        calendar_mode=CalendarMode.VERIFIED_REGISTRY,
    )
    assert isinstance(err_horizon, CalendarCoverageError)
    assert isinstance(err_horizon, CalendarDomainError)
    assert not isinstance(err_horizon, ValueError)
    payload = err_horizon.to_payload()
    assert payload == {
        "error_code": "unverified_calendar_horizon",
        "message": "Date exceeds verified horizon",
        "exchange": "BSE",
        "session_date": "2027-01-04",
        "year": 2027,
        "version_seq": 2,
        "version_tag": "cal-v2",
        "coverage_status": "complete",
        "calendar_mode": "verified_registry",
        "details": {"coverage_end_date": "2026-12-31"},
    }

    no_ver = RegistryNoActiveVersionError("No active version")
    assert isinstance(no_ver, RegistryUnavailableError)
    assert isinstance(no_ver, CalendarDomainError)

    conc = CalendarConcurrencyError(
        "Concurrent activation mismatch",
        expected_version_seq=1,
        actual_version_seq=2,
    )
    assert conc.to_payload()["details"] == {
        "actual_version_seq": 2,
        "expected_version_seq": 1,
    }

    # Services package re-exports identical exception classes without HTTP coupling.
    for cls in (
        CalendarDomainError,
        CalendarCoverageError,
        UnverifiedCalendarHorizonError,
        SessionWindowUnverifiedError,
        RegistryUnavailableError,
        RegistryNoActiveVersionError,
        CalendarConcurrencyError,
        SyntheticCalendarIsolationError,
    ):
        assert getattr(service_exceptions, cls.__name__) is cls


def test_nse_bse_strict_exchange_separation() -> None:
    snap = CalendarSnapshot(
        version=_version_id(1, "cal-v1-bse-only"),
        coverage_by_exchange={
            "BSE": (_complete_coverage("BSE", 2024, circular_id="20231212-40"),),
            "NSE": (
                ExchangeCoverageMetadata(
                    exchange="NSE",
                    year=2024,
                    coverage_status=CoverageStatus.UNVERIFIED,
                    notes="Primary circular pending verification",
                ),
            ),
        },
        overrides={
            ("BSE", date(2024, 5, 20)): ExchangeSessionOverride(
                override_id="ovr-bse-20240520",
                exchange="BSE",
                session_date=date(2024, 5, 20),
                session_type=SessionType.CLOSED_HOLIDAY,
                is_open=False,
                verification_status=VerificationStatus.VERIFIED,
                circular_id="2024-ELECTION-BSE-TEST",
            )
        },
    )
    cal = VersionedExchangeCalendar(snapshots={1: snap}, active_version_seq=1)
    assert isinstance(cal, ExchangeCalendarPort)

    # BSE 2024 resolves cleanly via BSE schedule/override, while NSE 2024 fails closed independently.
    assert cal.is_trading_day("BSE", date(2024, 5, 20)) is False
    assert cal.is_trading_day("BSE", date(2024, 5, 21)) is True
    assert cal.get_coverage_summary("BSE").max_verified_year == 2024
    assert cal.get_coverage_summary("NSE").max_verified_year is None

    with pytest.raises(CalendarCoverageError) as exc_info:
        cal.resolve_session("NSE", date(2024, 5, 21))
    assert exc_info.value.exchange == "NSE"
    assert exc_info.value.coverage_status == "unverified"

    with pytest.raises(SyntheticCalendarIsolationError):
        cal.resolve_session("SAMPLE", date(2024, 5, 21))

    # Even when BOTH exchanges are COMPLETE, BSE-only closure must NOT leak into NSE.
    both_snap = CalendarSnapshot(
        version=_version_id(2, "cal-v2-disagree"),
        coverage_by_exchange={
            "BSE": (_complete_coverage("BSE", 2024, circular_id="BSE-2024"),),
            "NSE": (_complete_coverage("NSE", 2024, circular_id="NSE-2024"),),
        },
        overrides={
            ("BSE", date(2024, 5, 20)): ExchangeSessionOverride(
                override_id="ovr-bse-only",
                exchange="BSE",
                session_date=date(2024, 5, 20),
                session_type=SessionType.CLOSED_HOLIDAY,
                is_open=False,
                verification_status=VerificationStatus.VERIFIED,
                circular_id="BSE-CIR",
            )
        },
    )
    both_cal = VersionedExchangeCalendar(snapshots={2: both_snap}, active_version_seq=2)
    assert both_cal.is_trading_day("BSE", date(2024, 5, 20)) is False
    assert both_cal.is_trading_day("NSE", date(2024, 5, 20)) is True


def test_multiple_session_windows_and_split_dr_session() -> None:
    dr_windows = (
        SessionWindow(1, SessionWindowType.BLOCK_DEAL, time(8, 45), time(9, 0), session_site="PR"),
        SessionWindow(2, SessionWindowType.PRE_OPEN, time(9, 0), time(9, 15), session_site="PR"),
        SessionWindow(3, SessionWindowType.NORMAL, time(9, 15), time(10, 0), session_site="PR"),
        SessionWindow(4, SessionWindowType.PRE_OPEN, time(11, 15), time(11, 30), session_site="DR"),
        SessionWindow(5, SessionWindowType.NORMAL, time(11, 30), time(12, 30), session_site="DR"),
        SessionWindow(6, SessionWindowType.CLOSING, time(12, 30), time(12, 40), session_site="DR"),
        SessionWindow(7, SessionWindowType.POST_CLOSE, time(12, 40), time(12, 50), session_site="DR"),
    )
    snap = CalendarSnapshot(
        version=_version_id(1, "cal-v1-dr"),
        coverage_by_exchange={
            "BSE": (_complete_coverage("BSE", 2024, circular_id="20231212-40"),),
        },
        overrides={
            ("BSE", date(2024, 5, 18)): ExchangeSessionOverride(
                override_id="ovr-bse-20240518",
                exchange="BSE",
                session_date=date(2024, 5, 18),
                session_type=SessionType.SPECIAL_WEEKEND,
                is_open=True,
                windows=dr_windows,
                verification_status=VerificationStatus.VERIFIED,
                circular_id="20240507-18",
            )
        },
    )
    cal = VersionedExchangeCalendar(snapshots={1: snap}, active_version_seq=1)
    sess = cal.resolve_session("BSE", date(2024, 5, 18), require_verified_windows=True)

    assert sess.is_open is True
    assert sess.is_trading_day is True
    assert sess.session_type == SessionType.SPECIAL_WEEKEND
    assert sess.is_split_session is True
    assert len(sess.normal_windows) == 2
    assert sess.session_open_ist == time(9, 15)
    assert sess.session_close_ist == time(12, 30)

    # Inside PR normal window & DR normal window -> True; inside PR->DR switchover gap -> False!
    assert cal.is_timestamp_in_session("BSE", "2024-05-18T09:30:00+05:30", timeframe="5m") is True
    assert cal.is_timestamp_in_session("BSE", "2024-05-18T10:45:00+05:30", timeframe="5m") is False
    assert cal.is_timestamp_in_session("BSE", "2024-05-18T12:00:00+05:30", timeframe="5m") is True

    # Overlapping normal windows must fail validation cleanly.
    with pytest.raises(ValueError, match="Overlapping"):
        ExchangeSessionOverride(
            override_id="ovr-overlap",
            exchange="BSE",
            session_date=date(2024, 5, 18),
            session_type=SessionType.SPECIAL_WEEKEND,
            is_open=True,
            windows=(
                SessionWindow(1, SessionWindowType.NORMAL, time(9, 15), time(11, 0)),
                SessionWindow(2, SessionWindowType.NORMAL, time(10, 45), time(12, 0)),
            ),
            verification_status=VerificationStatus.VERIFIED,
        )


def test_closed_sessions_and_weekend_special_vs_weekend_closed() -> None:
    snap = CalendarSnapshot(
        version=_version_id(1, "cal-v1-closed-weekend"),
        coverage_by_exchange={
            "BSE": (
                _complete_coverage("BSE", 2025, circular_id="20241213-30-TEST"),
                _complete_coverage("BSE", 2026, circular_id="20251212-8-TEST"),
            ),
        },
        overrides={
            ("BSE", date(2026, 1, 15)): ExchangeSessionOverride(
                override_id="ovr-bse-20260115",
                exchange="BSE",
                session_date=date(2026, 1, 15),
                session_type=SessionType.CLOSED_HOLIDAY,
                is_open=False,
                windows=(),
                verification_status=VerificationStatus.VERIFIED,
                circular_id="20260112-8",
            ),
            ("BSE", date(2025, 2, 1)): ExchangeSessionOverride(
                override_id="ovr-bse-20250201",
                exchange="BSE",
                session_date=date(2025, 2, 1),
                session_type=SessionType.SPECIAL_WEEKEND,
                is_open=True,
                windows=(SessionWindow(1, SessionWindowType.NORMAL, time(9, 15), time(15, 30)),),
                verification_status=VerificationStatus.VERIFIED,
                circular_id="BUDGET-2025-TEST",
            ),
        },
    )
    cal = VersionedExchangeCalendar(snapshots={1: snap}, active_version_seq=1)

    closed = cal.resolve_session("BSE", date(2026, 1, 15))
    assert closed.is_open is False
    assert closed.session_type == SessionType.CLOSED_HOLIDAY
    assert closed.windows == ()
    assert closed.session_open_ist is None
    assert cal.is_timestamp_in_session("BSE", "2026-01-15T10:00:00+05:30", timeframe="1d") is False

    wk_closed = cal.resolve_session("BSE", date(2026, 1, 17))
    assert wk_closed.is_open is False
    assert wk_closed.session_type == SessionType.WEEKEND_CLOSED

    wk_special = cal.resolve_session("BSE", date(2025, 2, 1))
    assert wk_special.is_open is True
    assert wk_special.session_type == SessionType.SPECIAL_WEEKEND
    assert cal.is_trading_day("BSE", date(2025, 2, 1)) is True

    with pytest.raises(ValueError, match="Closed sessions"):
        ExchangeSessionOverride(
            override_id="bad-closed",
            exchange="BSE",
            session_date=date(2026, 1, 15),
            session_type=SessionType.CLOSED_HOLIDAY,
            is_open=False,
            windows=(SessionWindow(1, SessionWindowType.NORMAL, time(9, 15), time(15, 30)),),
            verification_status=VerificationStatus.VERIFIED,
        )


def test_muhurat_sessions_and_explicit_unverified_window_handling() -> None:
    snap = CalendarSnapshot(
        version=_version_id(1, "cal-v1-muhurat"),
        coverage_by_exchange={
            "BSE": (
                _complete_coverage("BSE", 2023, circular_id="2022-ANNUAL-TEST"),
                _complete_coverage("BSE", 2025, circular_id="2024-ANNUAL-TEST"),
                ExchangeCoverageMetadata(
                    exchange="BSE",
                    year=2026,
                    coverage_status=CoverageStatus.PARTIAL,
                    coverage_start_date=date(2026, 1, 1),
                    coverage_end_date=date(2026, 12, 31),
                    annual_circular_id="20251212-8",
                ),
            ),
        },
        overrides={
            ("BSE", date(2023, 11, 12)): ExchangeSessionOverride(
                override_id="ovr-bse-20231112",
                exchange="BSE",
                session_date=date(2023, 11, 12),
                session_type=SessionType.MUHURAT,
                is_open=True,
                windows=(
                    SessionWindow(1, SessionWindowType.PRE_OPEN, time(18, 0), time(18, 15)),
                    SessionWindow(2, SessionWindowType.NORMAL, time(18, 15), time(19, 15)),
                    SessionWindow(3, SessionWindowType.CLOSING, time(19, 15), time(19, 25)),
                    SessionWindow(4, SessionWindowType.POST_CLOSE, time(19, 25), time(19, 35)),
                ),
                verification_status=VerificationStatus.VERIFIED,
                circular_id="20231027-40",
            ),
            ("BSE", date(2025, 10, 21)): ExchangeSessionOverride(
                override_id="ovr-bse-20251021",
                exchange="BSE",
                session_date=date(2025, 10, 21),
                session_type=SessionType.MUHURAT,
                is_open=True,
                windows=(
                    SessionWindow(1, SessionWindowType.PRE_OPEN, time(13, 30), time(13, 45)),
                    SessionWindow(2, SessionWindowType.NORMAL, time(13, 45), time(14, 45)),
                    SessionWindow(3, SessionWindowType.CLOSING, time(14, 45), time(14, 55)),
                    SessionWindow(4, SessionWindowType.POST_CLOSE, time(14, 55), time(15, 5)),
                ),
                verification_status=VerificationStatus.VERIFIED,
                circular_id="20250922-21",
            ),
            ("BSE", date(2026, 11, 8)): ExchangeSessionOverride(
                override_id="ovr-bse-20261108",
                exchange="BSE",
                session_date=date(2026, 11, 8),
                session_type=SessionType.UNVERIFIED_WINDOW,
                is_open=True,
                windows=(),
                verification_status=VerificationStatus.UNVERIFIED,
                circular_id="20251212-8",
            ),
        },
    )
    cal = VersionedExchangeCalendar(snapshots={1: snap}, active_version_seq=1)

    muh_2023 = cal.resolve_session("BSE", date(2023, 11, 12), require_verified_windows=True)
    assert muh_2023.session_type == SessionType.MUHURAT
    assert muh_2023.session_open_ist == time(18, 15)
    assert muh_2023.session_close_ist == time(19, 15)
    assert cal.is_timestamp_in_session("BSE", "2023-11-12T18:30:00+05:30", timeframe="5m") is True

    muh_2025 = cal.resolve_session("BSE", date(2025, 10, 21), require_verified_windows=True)
    assert muh_2025.session_type == SessionType.MUHURAT
    assert muh_2025.session_open_ist == time(13, 45)
    assert muh_2025.session_close_ist == time(14, 45)
    assert cal.is_timestamp_in_session("BSE", "2025-10-21T14:00:00+05:30", timeframe="5m") is True
    assert cal.is_timestamp_in_session("BSE", "2025-10-21T18:30:00+05:30", timeframe="5m") is False

    # 2026-11-08: explicit unverified-window inspection works cleanly while verified windows fail closed.
    muh_2026_meta = cal.resolve_session("BSE", date(2026, 11, 8), require_verified_windows=False)
    assert muh_2026_meta.session_type == SessionType.UNVERIFIED_WINDOW
    assert muh_2026_meta.verification_status == VerificationStatus.UNVERIFIED
    assert muh_2026_meta.coverage_status == CoverageStatus.PARTIAL
    assert muh_2026_meta.is_unverified_window is True

    with pytest.raises(SessionWindowUnverifiedError):
        muh_2026_meta.assert_windows_verified()
    with pytest.raises(SessionWindowUnverifiedError):
        cal.resolve_session("BSE", date(2026, 11, 8), require_verified_windows=True)
    with pytest.raises(SessionWindowUnverifiedError):
        cal.is_timestamp_in_session("BSE", "2026-11-08T14:30:00+05:30", timeframe="5m")
    with pytest.raises(SessionWindowUnverifiedError):
        cal.is_trading_day("BSE", date(2026, 11, 8))


def test_coverage_status_invariants_and_summary_metrics() -> None:
    # COMPLETE requires circular_id and date boundaries.
    with pytest.raises(ValueError, match="annual_circular_id"):
        ExchangeCoverageMetadata(
            exchange="BSE",
            year=2026,
            coverage_status=CoverageStatus.COMPLETE,
            coverage_start_date=date(2026, 1, 1),
            coverage_end_date=date(2026, 12, 31),
        )
    with pytest.raises(ValueError, match="coverage_start_date"):
        ExchangeCoverageMetadata(
            exchange="BSE",
            year=2026,
            coverage_status=CoverageStatus.COMPLETE,
            annual_circular_id="20251212-8",
        )

    # COMPLETE coverage snapshot cannot hold an UNVERIFIED_WINDOW override.
    with pytest.raises(ValueError, match="cannot contain unverified override"):
        CalendarSnapshot(
            version=_version_id(1, "bad-complete-2026"),
            coverage_by_exchange={
                "BSE": (_complete_coverage("BSE", 2026, circular_id="20251212-8"),)
            },
            overrides={
                ("BSE", date(2026, 11, 8)): ExchangeSessionOverride(
                    override_id="ovr-bad",
                    exchange="BSE",
                    session_date=date(2026, 11, 8),
                    session_type=SessionType.UNVERIFIED_WINDOW,
                    is_open=True,
                    verification_status=VerificationStatus.UNVERIFIED,
                )
            },
        )

    summary = ExchangeCoverageSummary(
        exchange="BSE",
        version=_version_id(2, "cal-v2"),
        yearly_coverage=(
            _complete_coverage("BSE", 2024, circular_id="20231212-40"),
            ExchangeCoverageMetadata(
                exchange="BSE",
                year=2026,
                coverage_status=CoverageStatus.PARTIAL,
                coverage_start_date=date(2026, 1, 1),
                coverage_end_date=date(2026, 12, 31),
                annual_circular_id="20251212-8",
            ),
        ),
    )
    assert summary.max_verified_year == 2024
    assert summary.max_partial_year == 2026
    assert summary.coverage_start_date == date(2024, 1, 1)
    assert summary.coverage_end_date == date(2024, 12, 31)


def test_historical_version_selection_and_unverified_horizon() -> None:
    snap_v1 = CalendarSnapshot(
        version=_version_id(1, "cal-v1"),
        coverage_by_exchange={
            "BSE": (_complete_coverage("BSE", 2024, circular_id="20231212-40"),),
        },
    )
    snap_v2 = CalendarSnapshot(
        version=_version_id(2, "cal-v2"),
        coverage_by_exchange={
            "BSE": (
                _complete_coverage("BSE", 2024, circular_id="20231212-40"),
                _complete_coverage(
                    "BSE",
                    2026,
                    circular_id="20251212-8-CERTIFIED",
                    end_date=date(2026, 12, 25),
                ),
            ),
        },
        overrides={
            ("BSE", date(2024, 5, 20)): ExchangeSessionOverride(
                override_id="ovr-v2-election",
                exchange="BSE",
                session_date=date(2024, 5, 20),
                session_type=SessionType.CLOSED_HOLIDAY,
                is_open=False,
                verification_status=VerificationStatus.VERIFIED,
                circular_id="ELECTION-ADDENDUM",
            )
        },
    )
    cal = VersionedExchangeCalendar(snapshots={1: snap_v1, 2: snap_v2}, active_version_seq=2)

    # Pinning historical v1 reproduces v1's schedule even while active_version_seq == 2.
    res_v1 = cal.resolve_session("BSE", date(2024, 5, 20), version_seq=1)
    res_v2 = cal.resolve_session("BSE", date(2024, 5, 20))
    assert res_v1.is_open is True
    assert res_v1.calendar_version.version_seq == 1
    assert res_v1.calendar_version.version_tag == "cal-v1"
    assert res_v2.is_open is False
    assert res_v2.calendar_version.version_seq == 2
    assert res_v2.calendar_version.version_tag == "cal-v2"

    # Unknown historical version or dates beyond coverage cliff (2026-12-25 / 2027+) fail closed.
    with pytest.raises(RegistryNoActiveVersionError):
        cal.resolve_session("BSE", date(2024, 5, 20), version_seq=999)

    with pytest.raises(UnverifiedCalendarHorizonError) as cliff_err:
        cal.resolve_session("BSE", date(2026, 12, 28))
    assert cliff_err.value.coverage_end_date == date(2026, 12, 25)

    with pytest.raises(UnverifiedCalendarHorizonError) as future_err:
        cal.resolve_session("BSE", date(2027, 1, 4))
    assert future_err.value.year == 2027


def test_no_silent_weekday_fallback_for_real_exchanges() -> None:
    # Default unseeded calendar has zero active version and never falls back to Mon-Fri.
    unseeded = create_fail_closed_unverified_calendar()
    with pytest.raises(RegistryNoActiveVersionError):
        unseeded.is_trading_day("NSE", date(2026, 3, 3))
    with pytest.raises(RegistryNoActiveVersionError):
        unseeded.is_trading_day("BSE", date(2026, 3, 3))

    # Partial 2026 coverage MUST fail closed on unoverridden weekday (e.g. 2026-03-03 Holi).
    partial_snap = CalendarSnapshot(
        version=_version_id(1, "cal-v1-partial-2026"),
        coverage_by_exchange={
            "BSE": (
                ExchangeCoverageMetadata(
                    exchange="BSE",
                    year=2026,
                    coverage_status=CoverageStatus.PARTIAL,
                    coverage_start_date=date(2026, 1, 1),
                    coverage_end_date=date(2026, 12, 31),
                    annual_circular_id="20251212-8",
                ),
            ),
        },
    )
    partial_cal = VersionedExchangeCalendar(snapshots={1: partial_snap}, active_version_seq=1)
    with pytest.raises(CalendarCoverageError) as partial_err:
        partial_cal.is_trading_day("BSE", date(2026, 3, 3))
    assert partial_err.value.coverage_status == "partial"

    with pytest.raises(CalendarCoverageError):
        partial_cal.resolve_session_range("BSE", date(2026, 3, 2), date(2026, 3, 6))


def test_synthetic_sample_adapter_isolation_and_fixture_compatibility(
    sample_csv_path: Path,
) -> None:
    sample_cal = SyntheticSampleCalendarAdapter(closed_dates={date(2024, 12, 31)})
    assert sample_cal.get_version_identity().calendar_mode == CalendarMode.SYNTHETIC_SAMPLE

    # Must strictly reject real exchanges and real-registry version numbers.
    for real_exch in ("NSE", "BSE", "nse", "bse", "NSE_EQ", "BOM", ""):
        with pytest.raises(SyntheticCalendarIsolationError):
            sample_cal.resolve_session(real_exch, date(2024, 1, 22))
    with pytest.raises(SyntheticCalendarIsolationError):
        sample_cal.is_trading_day("NSE", date(2024, 1, 22))
    with pytest.raises(SyntheticCalendarIsolationError):
        sample_cal.resolve_session("SAMPLE", date(2024, 1, 22), version_seq=1)
    with pytest.raises(SyntheticCalendarIsolationError):
        sample_cal.get_coverage_summary("NSE")
    with pytest.raises(SyntheticCalendarIsolationError):
        sample_cal.resolve_session_range("BSE", date(2024, 1, 22), date(2024, 1, 24))

    # Compatibility with existing frozen SAMPLE CSV fixture (26 weekdays, including Jan 22 & Jan 26).
    bars = load_sample_bars(sample_csv_path)
    observed = [parse_timestamp(bar.bar_time).date() for bar in bars]
    missing = sample_cal.missing_trading_sessions(
        "SAMPLE",
        observed,
        start_date=min(observed),
        end_date=max(observed),
    )
    assert missing == []
    assert sample_cal.is_trading_day("SAMPLE", date(2024, 1, 22)) is True
    assert sample_cal.is_trading_day("SAMPLE", date(2024, 1, 26)) is True
    assert sample_cal.is_trading_day("SAMPLE", date(2024, 1, 27)) is False
    assert sample_cal.is_trading_day("SAMPLE", date(2024, 12, 31)) is False


def test_timezone_canonicalization_and_naive_rejection() -> None:
    assert canonicalize_timezone_name("Asia/Calcutta") == CANONICAL_MARKET_TIMEZONE
    assert canonicalize_timezone_name("asia/calcutta") == "Asia/Kolkata"
    assert canonicalize_timezone_name("Asia/Kolkata") == "Asia/Kolkata"
    assert canonicalize_timezone_name("IST") == "Asia/Kolkata"
    with pytest.raises(ValueError):
        canonicalize_timezone_name("")
    with pytest.raises(ValueError):
        canonicalize_timezone_name("Mars/Olympus_Mons")

    calcutta_dt = datetime(2024, 5, 18, 9, 15, tzinfo=ZoneInfo("Asia/Calcutta"))
    normalized = normalize_market_datetime(calcutta_dt)
    assert isinstance(normalized.tzinfo, ZoneInfo)
    assert normalized.tzinfo.key == "Asia/Kolkata"
    assert normalized.hour == 9 and normalized.minute == 15

    utc_norm = normalize_market_datetime("2024-05-18T03:45:00+00:00")
    assert utc_norm.hour == 9 and utc_norm.minute == 15

    # Timezone-naive inputs fail closed unless source_timezone / opt-in is specified.
    with pytest.raises(ValueError, match="naive"):
        normalize_market_datetime(datetime(2024, 5, 18, 9, 15))
    with pytest.raises(ValueError):
        normalize_market_datetime("2024-05-18 09:15:00")

    assumed = normalize_market_datetime(
        "2024-05-18 09:15:00",
        source_timezone="Asia/Calcutta",
    )
    assert assumed.tzinfo == ZoneInfo("Asia/Kolkata")
    assert normalize_market_timestamp("2024-01-20", is_daily=True) == "2024-01-20T09:15:00+05:30"

    # ResolvedExchangeSession canonicalizes Asia/Calcutta -> Asia/Kolkata cleanly.
    sess = ResolvedExchangeSession(
        exchange="BSE",
        session_date=date(2024, 5, 18),
        is_open=True,
        session_type=SessionType.SPECIAL_WEEKEND,
        windows=(SessionWindow(1, SessionWindowType.NORMAL, time(9, 15), time(10, 0)),),
        calendar_version=_version_id(1, "cal-v1"),
        coverage_status=CoverageStatus.COMPLETE,
        verification_status=VerificationStatus.VERIFIED,
        timezone_name="Asia/Calcutta",
    )
    assert sess.timezone_name == "Asia/Kolkata"


def test_aud_maj_01_unverified_window_and_partial_coverage_fail_closed_uniformly() -> None:
    """AUD-MAJ-01 regression: daily/weekly/range/missing queries must fail closed on unverified sessions."""
    snap = CalendarSnapshot(
        version=_version_id(1, "cal-v1-aud-maj-01"),
        coverage_by_exchange={
            "BSE": (
                _complete_coverage("BSE", 2023, circular_id="2022-COMPLETE"),
                ExchangeCoverageMetadata(
                    exchange="BSE",
                    year=2024,
                    coverage_status=CoverageStatus.PARTIAL,
                    coverage_start_date=date(2024, 1, 1),
                    coverage_end_date=date(2024, 12, 31),
                    annual_circular_id="20231212-40",
                ),
                ExchangeCoverageMetadata(
                    exchange="BSE",
                    year=2025,
                    coverage_status=CoverageStatus.UNVERIFIED,
                ),
                ExchangeCoverageMetadata(
                    exchange="BSE",
                    year=2026,
                    coverage_status=CoverageStatus.PARTIAL,
                    coverage_start_date=date(2026, 1, 1),
                    coverage_end_date=date(2026, 12, 31),
                    annual_circular_id="20251212-8",
                ),
            ),
        },
        overrides={
            ("BSE", date(2023, 11, 12)): ExchangeSessionOverride(
                override_id="ovr-bse-20231112",
                exchange="BSE",
                session_date=date(2023, 11, 12),
                session_type=SessionType.MUHURAT,
                is_open=True,
                windows=(SessionWindow(1, SessionWindowType.NORMAL, time(18, 15), time(19, 15)),),
                verification_status=VerificationStatus.VERIFIED,
                circular_id="20231027-40",
            ),
            ("BSE", date(2023, 1, 26)): ExchangeSessionOverride(
                override_id="ovr-bse-20230126",
                exchange="BSE",
                session_date=date(2023, 1, 26),
                session_type=SessionType.CLOSED_HOLIDAY,
                is_open=False,
                verification_status=VerificationStatus.VERIFIED,
                circular_id="2022-COMPLETE",
            ),
            ("BSE", date(2024, 11, 1)): ExchangeSessionOverride(
                override_id="ovr-bse-20241101",
                exchange="BSE",
                session_date=date(2024, 11, 1),
                session_type=SessionType.UNVERIFIED_WINDOW,
                is_open=True,
                verification_status=VerificationStatus.UNVERIFIED,
                circular_id="20231212-40",
            ),
            ("BSE", date(2025, 10, 21)): ExchangeSessionOverride(
                override_id="ovr-bse-20251021",
                exchange="BSE",
                session_date=date(2025, 10, 21),
                session_type=SessionType.UNVERIFIED_WINDOW,
                is_open=True,
                verification_status=VerificationStatus.UNVERIFIED,
                circular_id="2025-UNVER",
            ),
            ("BSE", date(2026, 11, 8)): ExchangeSessionOverride(
                override_id="ovr-bse-20261108",
                exchange="BSE",
                session_date=date(2026, 11, 8),
                session_type=SessionType.UNVERIFIED_WINDOW,
                is_open=True,
                verification_status=VerificationStatus.UNVERIFIED,
                circular_id="20251212-8",
            ),
        },
    )
    cal = VersionedExchangeCalendar(snapshots={1: snap}, active_version_seq=1)

    # 1, 2, 3: BSE 2024-11-01 & 2026-11-08 reject daily, weekly, and intraday timestamps uniformly.
    for iso_day in ("2024-11-01", "2026-11-08"):
        day_obj = date.fromisoformat(iso_day)
        for tf, ts in (
            ("1d", f"{iso_day}T09:15:00+05:30"),
            (" 1D ", f"{iso_day}T23:59:59+05:30"),
            ("1d", f"{iso_day}T03:45:00Z"),
            ("1w", f"{iso_day}T09:15:00+05:30"),
            ("5m", f"{iso_day}T18:15:00+05:30"),
        ):
            with pytest.raises(SessionWindowUnverifiedError):
                cal.is_timestamp_in_session("BSE", ts, timeframe=tf)
            with pytest.raises(SessionWindowUnverifiedError):
                is_indian_session_time(ts, exchange="BSE", timeframe=tf, calendar=cal)

        # 4, 7, 8: Range default, missing_trading_sessions, and missing_exchange_sessions (1 vs 2+ ts) fail closed.
        with pytest.raises(SessionWindowUnverifiedError):
            cal.resolve_session_range("BSE", day_obj, day_obj)
        with pytest.raises(SessionWindowUnverifiedError):
            cal.missing_trading_sessions("BSE", [], start_date=day_obj, end_date=day_obj)
        with pytest.raises(SessionWindowUnverifiedError):
            cal.missing_trading_sessions("BSE", [day_obj], start_date=day_obj, end_date=day_obj)
        with pytest.raises(SessionWindowUnverifiedError):
            missing_exchange_sessions([f"{iso_day}T09:15:00+05:30"], exchange="BSE", timeframe="1d", calendar=cal)
        with pytest.raises(SessionWindowUnverifiedError):
            missing_exchange_sessions(
                [f"{iso_day}T09:15:00+05:30", f"{iso_day}T15:00:00+05:30"],
                exchange="BSE",
                timeframe="1d",
                calendar=cal,
            )
        with pytest.raises(SessionWindowUnverifiedError):
            missing_exchange_sessions([f"{iso_day}T18:15:00+05:30"], exchange="BSE", timeframe="5m", calendar=cal)

    # Without a calendar port, real exchanges always fail closed even on empty or non-1d inputs.
    with pytest.raises(CalendarCoverageError):
        missing_exchange_sessions(["2024-11-01T09:15:00+05:30"], exchange="BSE", timeframe="5m")
    with pytest.raises(CalendarCoverageError):
        missing_exchange_sessions([], exchange="NSE", timeframe="1d")

    # 5, 6: Explicit inspection mode preserves UNVERIFIED_WINDOW inspection and never claims COMPLETE.
    inspect_sess = cal.resolve_session("BSE", date(2026, 11, 8), require_verified_windows=False)
    assert inspect_sess.coverage_status == CoverageStatus.PARTIAL
    assert inspect_sess.is_unverified_window is True

    partial_range = cal.resolve_session_range(
        "BSE",
        date(2026, 11, 8),
        date(2026, 11, 8),
        require_verified_windows=False,
    )
    assert partial_range.coverage_status == CoverageStatus.PARTIAL
    assert "unverified_session_windows_in_range" in partial_range.warnings
    assert "incomplete_calendar_coverage:partial" in partial_range.warnings

    unverified_range = cal.resolve_session_range(
        "BSE",
        date(2025, 10, 21),
        date(2025, 10, 21),
        require_verified_windows=False,
    )
    assert unverified_range.coverage_status == CoverageStatus.UNVERIFIED
    assert "unverified_session_windows_in_range" in unverified_range.warnings
    assert "incomplete_calendar_coverage:unverified" in unverified_range.warnings

    # 9, 10: Verified COMPLETE historical Muhurat, closed holiday, and normal sessions continue working.
    assert cal.is_timestamp_in_session("BSE", "2023-11-12T09:15:00+05:30", timeframe="1d") is True
    assert cal.is_timestamp_in_session("BSE", "2023-11-12T09:15:00+05:30", timeframe="1w") is True
    assert cal.is_timestamp_in_session("BSE", "2023-11-12T18:30:00+05:30", timeframe="5m") is True
    assert cal.is_timestamp_in_session("BSE", "2023-11-12T10:00:00+05:30", timeframe="5m") is False
    assert cal.is_timestamp_in_session("BSE", "2023-01-26T10:00:00+05:30", timeframe="1d") is False
    complete_range = cal.resolve_session_range("BSE", date(2023, 1, 25), date(2023, 1, 27))
    assert complete_range.coverage_status == CoverageStatus.COMPLETE
    assert complete_range.warnings == ()
    assert complete_range.trading_dates == frozenset({date(2023, 1, 25), date(2023, 1, 27)})
    assert cal.missing_trading_sessions(
        "BSE", [date(2023, 1, 25)], start_date=date(2023, 1, 25), end_date=date(2023, 1, 27)
    ) == [date(2023, 1, 27)]
    assert (
        missing_exchange_sessions(
            ["2023-11-12T18:30:00+05:30"],
            exchange="BSE",
            timeframe="5m",
            calendar=cal,
        )
        == []
    )


def test_aud_maj_01_custom_port_incomplete_coverage_rejected_before_is_open() -> None:
    """Verify non-COMPLETE coverage raises CalendarCoverageError even when a port returns is_open=False."""

    class _PartialClosedStubPort(ExchangeCalendarPort):
        def get_version_identity(self, *, version_seq: int | None = None) -> CalendarVersionIdentity:
            return _version_id(77, "partial-stub-v77")

        def get_coverage_summary(self, exchange: str, *, version_seq: int | None = None) -> ExchangeCoverageSummary:
            return ExchangeCoverageSummary(
                exchange=exchange,
                version=_version_id(77, "partial-stub-v77"),
                yearly_coverage=(
                    ExchangeCoverageMetadata(
                        exchange=exchange,
                        year=2024,
                        coverage_status=CoverageStatus.PARTIAL,
                        coverage_start_date=date(2024, 1, 1),
                        coverage_end_date=date(2024, 12, 31),
                        annual_circular_id="PARTIAL-STUB",
                    ),
                ),
            )

        def resolve_session_with_metadata(self, exchange, session_date, *, version_seq=None, require_verified_windows=False):
            return CalendarResolutionResult(
                session=self.resolve_session(
                    exchange,
                    session_date,
                    version_seq=version_seq,
                    require_verified_windows=require_verified_windows,
                ),
                resolution_source="stub",
            )

        def resolve_session(self, exchange, session_date, *, version_seq=None, require_verified_windows=False):
            return ResolvedExchangeSession(
                exchange=exchange,
                session_date=session_date,
                is_open=False,
                session_type=SessionType.CLOSED_HOLIDAY,
                windows=(),
                calendar_version=_version_id(77, "partial-stub-v77"),
                coverage_status=CoverageStatus.PARTIAL,
                verification_status=VerificationStatus.VERIFIED,
            )

        def resolve_session_range(self, exchange, start_date, end_date, *, version_seq=None, require_verified_windows=True):
            return _build_session_range_resolution(
                port=self,
                exchange=exchange,
                start_date=start_date,
                end_date=end_date,
                version=_version_id(77, "partial-stub-v77"),
                version_seq=version_seq,
                require_verified_windows=require_verified_windows,
            )

        def is_trading_day(self, exchange, session_date, *, version_seq=None) -> bool:
            sess = self.resolve_session(exchange, session_date, version_seq=version_seq, require_verified_windows=True)
            sess.assert_windows_verified()
            sess.assert_complete_coverage()
            return sess.is_open

    from decimal import Decimal
    from app.market_data.bars import Bar
    from app.market_data.calendar import CalendarResolutionResult, _build_session_range_resolution
    from app.services.calendar_registry import PinnedExchangeCalendar
    from app.services.market_data import validate_series_calendar

    stub = _PartialClosedStubPort()
    with pytest.raises(CalendarCoverageError):
        stub.is_timestamp_in_session("BSE", "2024-05-20T10:00:00+05:30", timeframe="1d")
    with pytest.raises(CalendarCoverageError):
        stub.resolve_session_range("BSE", date(2024, 5, 20), date(2024, 5, 20))
    with pytest.raises(CalendarCoverageError):
        stub.missing_trading_sessions("BSE", [], start_date=date(2024, 5, 20), end_date=date(2024, 5, 20))
    with pytest.raises(CalendarCoverageError):
        missing_exchange_sessions(["2024-05-20T09:15:00+05:30"], exchange="BSE", timeframe="1d", calendar=stub)
    pinned_stub = PinnedExchangeCalendar(
        exchange="BSE",
        version_seq=77,
        version_tag="partial-stub-v77",
        calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        calendar=stub,
    )
    stub_bar = Bar(
        symbol="SENSEX",
        exchange="BSE",
        timeframe="1d",
        bar_time="2024-05-20T09:15:00+05:30",
        open=Decimal("70000"),
        high=Decimal("70100"),
        low=Decimal("69900"),
        close=Decimal("70050"),
        volume=100,
        source="csv",
        quality_status="ok",
    )
    with pytest.raises(CalendarCoverageError):
        validate_series_calendar(
            None,
            [stub_bar],
            exchange="BSE",
            timeframe="1d",
            calendar_binding=pinned_stub,
        )
    insp = stub.resolve_session_range(
        "BSE", date(2024, 5, 20), date(2024, 5, 20), require_verified_windows=False
    )
    assert insp.coverage_status == CoverageStatus.PARTIAL
    assert "incomplete_calendar_coverage:partial" in insp.warnings


def test_aud_maj_01_round2_missing_exchange_sessions_empty_input_and_isolation() -> None:
    """Round 2 regression: empty bar_times must not bypass calendar identity, isolation, or verified coverage."""

    class _UnverifiedCustomPort(ExchangeCalendarPort):
        def __init__(self, *, mode: CalendarMode = CalendarMode.VERIFIED_REGISTRY, status: CoverageStatus | None = CoverageStatus.UNVERIFIED) -> None:
            self._mode = mode
            self._status = status

        def get_version_identity(self, *, version_seq: int | None = None) -> CalendarVersionIdentity:
            return CalendarVersionIdentity(
                version_seq=88 if self._mode == CalendarMode.VERIFIED_REGISTRY else None,
                version_tag="custom-unverified-v88",
                calendar_mode=self._mode,
                manifest_sha256=("e" * 64) if self._mode == CalendarMode.VERIFIED_REGISTRY else None,
            )

        def get_coverage_summary(self, exchange: str, *, version_seq: int | None = None) -> ExchangeCoverageSummary:
            yearly = (
                (
                    ExchangeCoverageMetadata(
                        exchange=exchange,
                        year=2024,
                        coverage_status=self._status,
                        annual_circular_id=None,
                    ),
                )
                if self._status is not None
                else ()
            )
            return ExchangeCoverageSummary(
                exchange=exchange,
                version=self.get_version_identity(version_seq=version_seq),
                yearly_coverage=yearly,
            )

        def resolve_session_with_metadata(self, exchange, session_date, *, version_seq=None, require_verified_windows=False):
            raise AssertionError("Empty-input check should fail before fabricating session dates")

        def resolve_session(self, exchange, session_date, *, version_seq=None, require_verified_windows=False):
            raise AssertionError("Empty-input check should fail before fabricating session dates")

        def resolve_session_range(self, exchange, start_date, end_date, *, version_seq=None, require_verified_windows=True):
            raise AssertionError("Empty-input check should fail before fabricating session ranges")

        def is_trading_day(self, exchange, session_date, *, version_seq=None) -> bool:
            raise AssertionError("Empty-input check should fail before fabricating trading days")

    unseeded = create_fail_closed_unverified_calendar()
    sample_adapter = SyntheticSampleCalendarAdapter(closed_dates={date(2024, 1, 26)})
    custom_unver = _UnverifiedCustomPort(status=CoverageStatus.UNVERIFIED)
    custom_partial = _UnverifiedCustomPort(status=CoverageStatus.PARTIAL)
    custom_empty = _UnverifiedCustomPort(status=None)
    custom_legacy = _UnverifiedCustomPort(mode=CalendarMode.LEGACY_PRE_0007, status=CoverageStatus.UNVERIFIED)

    nse_bse_snap = CalendarSnapshot(
        version=_version_id(10, "nse-verified-and-unver"),
        coverage_by_exchange={
            "NSE": (
                _complete_coverage("NSE", 2024, circular_id="NSE-2024-COMPLETE"),
                ExchangeCoverageMetadata(
                    exchange="NSE",
                    year=2025,
                    coverage_status=CoverageStatus.UNVERIFIED,
                ),
            ),
            "BSE": (
                ExchangeCoverageMetadata(
                    exchange="BSE",
                    year=2024,
                    coverage_status=CoverageStatus.PARTIAL,
                    coverage_start_date=date(2024, 1, 1),
                    coverage_end_date=date(2024, 12, 31),
                    annual_circular_id="20231212-40",
                ),
            ),
        },
        overrides={
            ("NSE", date(2024, 1, 26)): ExchangeSessionOverride(
                override_id="ovr-nse-hol-2024",
                exchange="NSE",
                session_date=date(2024, 1, 26),
                session_type=SessionType.CLOSED_HOLIDAY,
                is_open=False,
                verification_status=VerificationStatus.VERIFIED,
                circular_id="NSE-2024-COMPLETE",
            ),
            ("NSE", date(2025, 10, 21)): ExchangeSessionOverride(
                override_id="ovr-nse-unver-2025",
                exchange="NSE",
                session_date=date(2025, 10, 21),
                session_type=SessionType.UNVERIFIED_WINDOW,
                is_open=True,
                verification_status=VerificationStatus.UNVERIFIED,
                circular_id="NSE-2025-UNVER",
            ),
        },
    )
    mixed_cal = VersionedExchangeCalendar(snapshots={10: nse_bse_snap}, active_version_seq=10)

    nse_only_unverified = VersionedExchangeCalendar(
        snapshots={
            1: CalendarSnapshot(
                version=_version_id(1, "cal-v1-unverified-nse"),
                coverage_by_exchange={
                    "NSE": (
                        ExchangeCoverageMetadata(exchange="NSE", year=2024, coverage_status=CoverageStatus.UNVERIFIED),
                        ExchangeCoverageMetadata(exchange="NSE", year=2025, coverage_status=CoverageStatus.UNVERIFIED),
                    )
                },
            )
        },
        active_version_seq=1,
    )

    # A. Empty-input fail-closed checks
    for tf in ("1d", "5m"):
        with pytest.raises(CalendarCoverageError, match="no complete verified coverage") as nse_err:
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=nse_only_unverified)
        assert nse_err.value.coverage_status == "unverified"
        assert nse_err.value.error_code == "calendar_coverage_incomplete"

        with pytest.raises(CalendarCoverageError, match="no complete verified coverage") as bse_err:
            missing_exchange_sessions([], exchange="BSE", timeframe=tf, calendar=mixed_cal)
        assert bse_err.value.coverage_status == "partial"

        with pytest.raises(RegistryNoActiveVersionError):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=unseeded)

        with pytest.raises(CalendarCoverageError, match="no complete verified coverage"):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=custom_unver)
        with pytest.raises(CalendarCoverageError, match="no complete verified coverage"):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=custom_partial)
        with pytest.raises(CalendarCoverageError, match="no complete verified coverage"):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=custom_empty)
        with pytest.raises(CalendarCoverageError, match="verified_registry calendar mode"):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=custom_legacy)

        # Compatible, verified calendar + empty timestamps returns []
        assert missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=mixed_cal) == []
        assert missing_exchange_sessions([], exchange="SAMPLE", timeframe=tf, calendar=sample_adapter) == []
        assert missing_exchange_sessions([], exchange="SAMPLE", timeframe=tf) == []

        # Missing calendar on real exchange fails closed across timeframes
        with pytest.raises(CalendarCoverageError, match="requires a verified ExchangeCalendarPort"):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf)

        # C. Isolation parity across empty & non-empty inputs
        with pytest.raises(SyntheticCalendarIsolationError, match="exchange='SAMPLE'"):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=sample_adapter)
        with pytest.raises(SyntheticCalendarIsolationError, match="exchange='SAMPLE'"):
            missing_exchange_sessions([], exchange="BSE", timeframe=tf, calendar=sample_adapter)
        for real_or_unver in (unseeded, nse_only_unverified, mixed_cal, custom_unver, custom_legacy):
            with pytest.raises(SyntheticCalendarIsolationError, match="SAMPLE"):
                missing_exchange_sessions([], exchange="SAMPLE", timeframe=tf, calendar=real_or_unver)

    # Unknown version_seq on empty verified calendar fails closed
    with pytest.raises(RegistryNoActiveVersionError):
        missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=mixed_cal, version_seq=999)
    with pytest.raises(SyntheticCalendarIsolationError):
        missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d", version_seq=1)
    with pytest.raises(SyntheticCalendarIsolationError):
        missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d", calendar=sample_adapter, version_seq=1)

    # B & C. Non-empty regression & isolation consistency
    assert (
        missing_exchange_sessions(
            ["2024-01-25T09:15:00+05:30", "2024-01-29T09:15:00+05:30"],
            exchange="NSE",
            timeframe="1d",
            calendar=mixed_cal,
        )
        == []
    )
    assert missing_exchange_sessions(
        ["2024-01-24T09:15:00+05:30", "2024-01-29T09:15:00+05:30"],
        exchange="NSE",
        timeframe="1d",
        calendar=mixed_cal,
    ) == ["2024-01-25"]

    with pytest.raises(CalendarCoverageError) as inc_err:
        missing_exchange_sessions(
            ["2025-10-20T09:15:00+05:30"],
            exchange="NSE",
            timeframe="1d",
            calendar=mixed_cal,
        )
    assert inc_err.value.coverage_status == "unverified"

    with pytest.raises(SessionWindowUnverifiedError) as win_err:
        missing_exchange_sessions(
            ["2025-10-21T18:15:00+05:30"],
            exchange="NSE",
            timeframe="5m",
            calendar=mixed_cal,
        )
    assert win_err.value.error_code == "session_window_unverified"

    with pytest.raises(CalendarCoverageError):
        missing_exchange_sessions(
            ["2024-01-25T10:15:00+05:30"],
            exchange="BSE",
            timeframe="5m",
            calendar=mixed_cal,
        )

    assert (
        missing_exchange_sessions(
            ["2024-01-25T09:15:00+05:30", "2024-01-29T09:15:00+05:30"],
            exchange="SAMPLE",
            timeframe="1d",
            calendar=sample_adapter,
        )
        == []
    )
    assert missing_exchange_sessions(
        ["2024-01-25T09:15:00+05:30", "2024-01-29T09:15:00+05:30"],
        exchange="SAMPLE",
        timeframe="1d",
        holidays={date(2024, 1, 26)},
    ) == []
    with pytest.raises(CalendarCoverageError):
        missing_exchange_sessions(["2024-01-25T09:15:00+05:30"], exchange="NSE", timeframe="1d")
    with pytest.raises(SyntheticCalendarIsolationError):
        missing_exchange_sessions(["2024-01-25T09:15:00+05:30"], exchange="NSE", timeframe="1d", calendar=sample_adapter)
    with pytest.raises(SyntheticCalendarIsolationError):
        missing_exchange_sessions(["2024-01-25T09:15:00+05:30"], exchange="SAMPLE", timeframe="1d", calendar=unseeded)


def test_aud_maj_01_round3_custom_port_summary_and_version_contract() -> None:
    """Round 3: custom ExchangeCalendarPort instances cannot bypass empty/non-empty validation via bad summaries."""
    from types import SimpleNamespace

    v42 = CalendarVersionIdentity(
        version_seq=42,
        version_tag="custom-nse-v42",
        calendar_mode=CalendarMode.VERIFIED_REGISTRY,
    )
    complete_nse_cov = _complete_coverage("NSE", 2024, circular_id="NSE-2024-CUSTOM")
    complete_bse_cov = _complete_coverage("BSE", 2024, circular_id="BSE-2024-CUSTOM")

    class _ConfigurableCustomPort(ExchangeCalendarPort):
        def __init__(self, *, identity_fn, summary_fn) -> None:
            self._identity_fn = identity_fn
            self._summary_fn = summary_fn

        def get_version_identity(self, *, version_seq: int | None = None):
            return self._identity_fn(version_seq)

        def get_coverage_summary(self, exchange: str, *, version_seq: int | None = None):
            return self._summary_fn(exchange, version_seq)

        def resolve_session(self, exchange, session_date, *, version_seq=None, require_verified_windows=False):
            return self.resolve_session_with_metadata(
                exchange,
                session_date,
                version_seq=version_seq,
                require_verified_windows=require_verified_windows,
            ).session

        def resolve_session_with_metadata(self, exchange, session_date, *, version_seq=None, require_verified_windows=False):
            raise AssertionError("Date-level session resolution should not succeed on rejected port contracts")

        def resolve_session_range(self, exchange, start_date, end_date, *, version_seq=None, require_verified_windows=True):
            raise AssertionError("Range resolution should not succeed on rejected port contracts")

        def is_trading_day(self, exchange, session_date, *, version_seq=None):
            return False

    non_empty_bar = ["2024-01-25T09:15:00+05:30"]

    # Case 1: Summary exchange mismatch (NSE request receiving BSE summary, plus SAMPLE boundary)
    bse_summary_port = _ConfigurableCustomPort(
        identity_fn=lambda version_seq: v42,
        summary_fn=lambda exch, version_seq: ExchangeCoverageSummary(
            exchange="BSE",
            version=v42,
            yearly_coverage=(complete_bse_cov,),
        ),
    )
    for tf in ("1d", "5m"):
        for bars in ([], non_empty_bar):
            with pytest.raises(CalendarCoverageError) as exc_info:
                missing_exchange_sessions(bars, exchange="NSE", timeframe=tf, calendar=bse_summary_port)
            assert exc_info.value.details.get("expected_exchange") == "NSE"
            assert exc_info.value.details.get("returned_exchange") == "BSE"

    sample_summary_port = _ConfigurableCustomPort(
        identity_fn=lambda version_seq: v42,
        summary_fn=lambda exch, version_seq: ExchangeCoverageSummary(
            exchange="SAMPLE",
            version=v42,
            yearly_coverage=(_complete_coverage("SAMPLE", 2024, circular_id="SAMPLE-FAKE"),),
        ),
    )
    for tf in ("1d", "5m"):
        with pytest.raises(SyntheticCalendarIsolationError):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=sample_summary_port)

    # Case 2: Version identity mismatch (version_seq=999 -> 42, and summary vs get_version_identity disagreement)
    pinned_v42_port = _ConfigurableCustomPort(
        identity_fn=lambda version_seq: v42,
        summary_fn=lambda exch, version_seq: ExchangeCoverageSummary(
            exchange=exch,
            version=v42,
            yearly_coverage=(complete_nse_cov,),
        ),
    )
    for tf in ("1d", "5m"):
        for bars in ([], non_empty_bar):
            with pytest.raises(RegistryNoActiveVersionError) as exc_info:
                missing_exchange_sessions(
                    bars,
                    exchange="NSE",
                    timeframe=tf,
                    calendar=pinned_v42_port,
                    version_seq=999,
                )
            assert exc_info.value.error_code == "calendar_version_not_found"
            assert exc_info.value.details.get("requested_version_seq") == 999
            assert exc_info.value.details.get("returned_version_seq") == 42

    disagreeing_port = _ConfigurableCustomPort(
        identity_fn=lambda version_seq: CalendarVersionIdentity(
            version_seq=42,
            version_tag="other-tag",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        ),
        summary_fn=lambda exch, version_seq: ExchangeCoverageSummary(
            exchange=exch,
            version=v42,
            yearly_coverage=(complete_nse_cov,),
        ),
    )
    for tf in ("1d", "5m"):
        with pytest.raises(CalendarCoverageError) as exc_info:
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=disagreeing_port, version_seq=42)
        assert exc_info.value.details.get("identity_version_tag") == "other-tag"
        assert exc_info.value.details.get("summary_version_tag") == "custom-nse-v42"

    mismatched_ident_seq_port = _ConfigurableCustomPort(
        identity_fn=lambda version_seq: CalendarVersionIdentity(
            version_seq=77,
            version_tag="custom-nse-v77",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        ),
        summary_fn=lambda exch, version_seq: ExchangeCoverageSummary(
            exchange=exch,
            version=v42,
            yearly_coverage=(complete_nse_cov,),
        ),
    )
    with pytest.raises(RegistryNoActiveVersionError) as exc_info:
        missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=mismatched_ident_seq_port, version_seq=42)
    assert exc_info.value.error_code == "calendar_version_not_found"

    # Case 3: get_coverage_summary() -> None, get_version_identity() -> None, non-port calendar object
    none_summary_port = _ConfigurableCustomPort(
        identity_fn=lambda version_seq: v42,
        summary_fn=lambda exch, version_seq: None,
    )
    for tf in ("1d", "5m"):
        for bars in ([], non_empty_bar):
            with pytest.raises(CalendarCoverageError) as exc_info:
                missing_exchange_sessions(bars, exchange="NSE", timeframe=tf, calendar=none_summary_port)
            assert exc_info.value.details.get("actual_type") == "NoneType"

    none_ident_port = _ConfigurableCustomPort(
        identity_fn=lambda version_seq: None,
        summary_fn=lambda exch, version_seq: ExchangeCoverageSummary(
            exchange="NSE",
            version=v42,
            yearly_coverage=(complete_nse_cov,),
        ),
    )
    for tf in ("1d", "5m"):
        with pytest.raises(CalendarCoverageError) as exc_info:
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=none_ident_port)
        assert exc_info.value.details.get("actual_type") == "NoneType"

    with pytest.raises(CalendarCoverageError):
        missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar="not-a-calendar")  # type: ignore[arg-type]

    # Case 4: Duck-typed fake summary (SimpleNamespace) and bypassed/malformed ExchangeCoverageSummary
    duck_summary_port = _ConfigurableCustomPort(
        identity_fn=lambda version_seq: v42,
        summary_fn=lambda exch, version_seq: SimpleNamespace(
            exchange="NSE",
            version=v42,
            max_verified_year=2024,
            yearly_coverage=(complete_nse_cov,),
        ),
    )
    for tf in ("1d", "5m"):
        for bars in ([], non_empty_bar):
            with pytest.raises(CalendarCoverageError) as exc_info:
                missing_exchange_sessions(bars, exchange="NSE", timeframe=tf, calendar=duck_summary_port)
            assert exc_info.value.details.get("expected_type") == "ExchangeCoverageSummary"
            assert exc_info.value.details.get("actual_type") == "SimpleNamespace"

    def _corrupt_summary(*, exchange="NSE", version=v42, yearly_coverage=(complete_nse_cov,)):
        obj = object.__new__(ExchangeCoverageSummary)
        object.__setattr__(obj, "exchange", exchange)
        object.__setattr__(obj, "version", version)
        object.__setattr__(obj, "yearly_coverage", yearly_coverage)
        return obj

    corrupt_bool_version = object.__new__(CalendarVersionIdentity)
    object.__setattr__(corrupt_bool_version, "version_seq", True)
    object.__setattr__(corrupt_bool_version, "version_tag", "bad-bool")
    object.__setattr__(corrupt_bool_version, "calendar_mode", CalendarMode.VERIFIED_REGISTRY)
    object.__setattr__(corrupt_bool_version, "manifest_sha256", None)

    malformed_summaries = [
        _corrupt_summary(yearly_coverage=[complete_nse_cov]),  # list instead of tuple
        _corrupt_summary(yearly_coverage=(SimpleNamespace(exchange="NSE", year=2024, coverage_status=CoverageStatus.COMPLETE),)),
        _corrupt_summary(yearly_coverage=(complete_nse_cov, complete_nse_cov)),  # duplicate year
        _corrupt_summary(yearly_coverage=(complete_bse_cov,)),  # mismatched item exchange
        _corrupt_summary(version=corrupt_bool_version),  # bool version_seq
        _corrupt_summary(version=SimpleNamespace(version_seq=42, version_tag="ns", calendar_mode=CalendarMode.VERIFIED_REGISTRY)),
    ]
    for bad_summary in malformed_summaries:
        bad_port = _ConfigurableCustomPort(
            identity_fn=lambda version_seq, s=bad_summary: s.version,
            summary_fn=lambda exch, version_seq, s=bad_summary: s,
        )
        for tf in ("1d", "5m"):
            with pytest.raises(CalendarCoverageError):
                missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=bad_port)

    # Case 5: Valid custom COMPLETE port with matching exchange and requested version_seq=42 succeeds
    for tf in ("1d", "5m"):
        assert (
            missing_exchange_sessions(
                [],
                exchange="NSE",
                timeframe=tf,
                calendar=pinned_v42_port,
                version_seq=42,
            )
            == []
        )

    # Case 6 & Case 7 & Case 8 & Case 10: VersionedExchangeCalendar COMPLETE, PARTIAL, UNVERIFIED across 1d and 5m
    snapshot_complete = CalendarSnapshot(
        version=CalendarVersionIdentity(
            version_seq=10,
            version_tag="test-complete-v10",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        ),
        coverage_by_exchange={
            "NSE": (_complete_coverage("NSE", 2024, circular_id="NSE-2024-CIR"),),
            "BSE": (
                ExchangeCoverageMetadata(
                    exchange="BSE",
                    year=2024,
                    coverage_status=CoverageStatus.PARTIAL,
                    notes="Partial BSE test coverage",
                ),
            ),
        },
        overrides={
            ("NSE", date(2024, 1, 26)): ExchangeSessionOverride(
                override_id="test-nse-2024-rep-day",
                exchange="NSE",
                session_date=date(2024, 1, 26),
                session_type=SessionType.CLOSED_HOLIDAY,
                is_open=False,
                windows=(),
                verification_status=VerificationStatus.VERIFIED,
                circular_id="NSE-2024-CIR",
                notes="Republic Day holiday",
            )
        },
    )
    cal_complete = VersionedExchangeCalendar(snapshots={10: snapshot_complete}, active_version_seq=10)
    cal_unverified = VersionedExchangeCalendar(
        snapshots={
            1: CalendarSnapshot(
                version=CalendarVersionIdentity(
                    version_seq=1,
                    version_tag="test-unverified-v1",
                    calendar_mode=CalendarMode.VERIFIED_REGISTRY,
                ),
                coverage_by_exchange={
                    "NSE": (
                        ExchangeCoverageMetadata(
                            exchange="NSE",
                            year=2024,
                            coverage_status=CoverageStatus.UNVERIFIED,
                            notes="Unverified NSE test coverage",
                        ),
                    ),
                    "BSE": (
                        ExchangeCoverageMetadata(
                            exchange="BSE",
                            year=2024,
                            coverage_status=CoverageStatus.UNVERIFIED,
                            notes="Unverified BSE test coverage",
                        ),
                    ),
                },
            )
        },
        active_version_seq=1,
    )
    cal_unseeded = create_fail_closed_unverified_calendar()

    for tf in ("1d", "5m"):
        # Case 6: COMPLETE empty input
        assert missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=cal_complete) == []
        # Case 7: UNVERIFIED & PARTIAL empty input with exact error_code and coverage_status
        with pytest.raises(CalendarCoverageError) as unv_exc:
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=cal_unverified)
        assert unv_exc.value.error_code == "calendar_coverage_incomplete"
        assert unv_exc.value.coverage_status == CoverageStatus.UNVERIFIED

        with pytest.raises(RegistryNoActiveVersionError):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=cal_unseeded)

        with pytest.raises(CalendarCoverageError) as part_exc:
            missing_exchange_sessions([], exchange="BSE", timeframe=tf, calendar=cal_complete)
        assert part_exc.value.error_code == "calendar_coverage_incomplete"
        assert part_exc.value.coverage_status == CoverageStatus.PARTIAL

    # Case 9: Synthetic SAMPLE isolation (empty & non-empty & cross-contamination)
    sample_adapter = SyntheticSampleCalendarAdapter()
    for tf in ("1d", "5m"):
        assert missing_exchange_sessions([], exchange="SAMPLE", timeframe=tf, calendar=sample_adapter) == []
        with pytest.raises(SyntheticCalendarIsolationError):
            missing_exchange_sessions([], exchange="NSE", timeframe=tf, calendar=sample_adapter)
        with pytest.raises(SyntheticCalendarIsolationError):
            missing_exchange_sessions([], exchange="SAMPLE", timeframe=tf, calendar=cal_complete)
    assert (
        missing_exchange_sessions(
            ["2024-01-24T09:15:00+05:30", "2024-01-26T09:15:00+05:30"],
            exchange="SAMPLE",
            timeframe="1d",
            calendar=sample_adapter,
        )
        == ["2024-01-25"]
    )
    with pytest.raises(SyntheticCalendarIsolationError):
        missing_exchange_sessions(non_empty_bar, exchange="NSE", timeframe="1d", calendar=sample_adapter)
    with pytest.raises(SyntheticCalendarIsolationError):
        missing_exchange_sessions(non_empty_bar, exchange="SAMPLE", timeframe="1d", calendar=cal_complete)

    # Case 10: Non-empty COMPLETE NSE 1d missing-session detection works cleanly
    assert (
        missing_exchange_sessions(
            ["2024-01-24T09:15:00+05:30", "2024-01-29T09:15:00+05:30"],
            exchange="NSE",
            timeframe="1d",
            calendar=cal_complete,
        )
        == ["2024-01-25"]
    )
