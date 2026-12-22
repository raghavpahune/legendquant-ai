"""NSE/BSE exchange session calendar domain contract, fail-closed exceptions, and IST helpers.

Architectural rules enforced by this module:
- `NSE` and `BSE` are strictly separate exchanges with independent schedules and coverage.
- Canonical market timezone is `Asia/Kolkata` (`Asia/Calcutta` canonicalizes to `Asia/Kolkata`).
- Real exchanges (`NSE`, `BSE`) fail closed unless covered by an explicitly verified schedule;
  no silent Mon-Fri weekday fallback is permitted when coverage is `unverified` or `partial`.
- `SAMPLE` synthetic fixtures use `SyntheticSampleCalendarAdapter` strictly isolated from real data.
"""

from abc import ABC, abstractmethod
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from enum import Enum
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.market_data.quality import MARKET_TZ, parse_timestamp

INDIAN_EQUITY_EXCHANGES = frozenset({"NSE", "BSE"})
SUPPORTED_EXCHANGES = frozenset({"NSE", "BSE", "SAMPLE"})
CANONICAL_MARKET_TIMEZONE = "Asia/Kolkata"
LEGACY_TIMEZONE_ALIASES: dict[str, str] = {
    "asia/calcutta": CANONICAL_MARKET_TIMEZONE,
    "asia/kolkata": CANONICAL_MARKET_TIMEZONE,
    "ist": CANONICAL_MARKET_TIMEZONE,
}
NSE_BSE_SESSION_OPEN = time(9, 15)
NSE_BSE_SESSION_CLOSE = time(15, 30)


class SessionType(str, Enum):
    NORMAL = "normal"
    CLOSED_HOLIDAY = "closed_holiday"
    WEEKEND_CLOSED = "weekend_closed"
    SPECIAL_WEEKEND = "special_weekend"
    MUHURAT = "muhurat"
    SYNTHETIC_WEEKDAY = "synthetic_weekday"
    UNVERIFIED_WINDOW = "unverified_window"


class SessionWindowType(str, Enum):
    BLOCK_DEAL = "block_deal"
    PRE_OPEN = "pre_open"
    NORMAL = "normal"
    CLOSING = "closing"
    POST_CLOSE = "post_close"


class CoverageStatus(str, Enum):
    UNVERIFIED = "unverified"
    PARTIAL = "partial"
    COMPLETE = "complete"


class VerificationStatus(str, Enum):
    VERIFIED = "verified"
    UNVERIFIED = "unverified"


class CalendarMode(str, Enum):
    VERIFIED_REGISTRY = "verified_registry"
    SYNTHETIC_SAMPLE = "synthetic_sample"
    LEGACY_PRE_0007 = "legacy_pre_0007"


class CalendarDomainError(Exception):
    """Base error for exchange calendar domain, coverage, isolation, and registry failures."""

    error_code: str = "calendar_domain_error"

    def __init__(
        self,
        message: str,
        *,
        error_code: str | None = None,
        exchange: str | None = None,
        session_date: date | None = None,
        year: int | None = None,
        version_seq: int | None = None,
        version_tag: str | None = None,
        coverage_status: CoverageStatus | str | None = None,
        calendar_mode: CalendarMode | str | None = None,
        details: Mapping[str, object] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        if error_code is not None:
            self.error_code = error_code
        self.exchange = exchange
        self.session_date = session_date
        self.year = year if year is not None else (session_date.year if session_date else None)
        self.version_seq = version_seq
        self.version_tag = version_tag
        self.coverage_status = (
            coverage_status.value
            if isinstance(coverage_status, CoverageStatus)
            else coverage_status
        )
        self.calendar_mode = (
            calendar_mode.value if isinstance(calendar_mode, CalendarMode) else calendar_mode
        )
        self.details: dict[str, object] = (
            {str(k): v for k, v in sorted(details.items())} if details else {}
        )

    def to_payload(self) -> dict[str, object]:
        """Return a deterministic, JSON-friendly error payload without HTTP coupling."""
        return {
            "error_code": self.error_code,
            "message": self.message,
            "exchange": self.exchange,
            "session_date": self.session_date.isoformat() if self.session_date else None,
            "year": self.year,
            "version_seq": self.version_seq,
            "version_tag": self.version_tag,
            "coverage_status": self.coverage_status,
            "calendar_mode": self.calendar_mode,
            "details": dict(self.details),
        }


class CalendarCoverageError(CalendarDomainError):
    """Raised fail-closed when exchange calendar coverage is unverified, partial, or missing."""

    error_code: str = "calendar_coverage_incomplete"


class UnverifiedCalendarHorizonError(CalendarCoverageError):
    """Raised fail-closed for dates outside verified exchange calendar coverage horizon."""

    error_code: str = "unverified_calendar_horizon"

    def __init__(
        self,
        message: str,
        *,
        coverage_end_date: date | None = None,
        **kwargs: object,
    ) -> None:
        details = dict(kwargs.pop("details", None) or {})
        if coverage_end_date is not None:
            details["coverage_end_date"] = coverage_end_date.isoformat()
        super().__init__(message, details=details, **kwargs)
        self.coverage_end_date = coverage_end_date


class SessionWindowUnverifiedError(CalendarDomainError):
    """Raised fail-closed when a special/Muhurat session exists but its intraday windows are unverified."""

    error_code: str = "session_window_unverified"


class RegistryUnavailableError(CalendarDomainError):
    """Raised fail-closed when the backing calendar registry or database is unavailable."""

    error_code: str = "calendar_registry_unavailable"


class RegistryNoActiveVersionError(RegistryUnavailableError):
    """Raised fail-closed when no active calendar registry version is configured or matched."""

    error_code: str = "calendar_no_active_version"


class CalendarConcurrencyError(CalendarDomainError):
    """Raised when optimistic concurrency control detects a competing calendar version update."""

    error_code: str = "calendar_concurrency_conflict"

    def __init__(
        self,
        message: str,
        *,
        expected_version_seq: int | None = None,
        actual_version_seq: int | None = None,
        **kwargs: object,
    ) -> None:
        details = dict(kwargs.pop("details", None) or {})
        details["expected_version_seq"] = expected_version_seq
        details["actual_version_seq"] = actual_version_seq
        super().__init__(message, details=details, **kwargs)
        self.expected_version_seq = expected_version_seq
        self.actual_version_seq = actual_version_seq


class SyntheticCalendarIsolationError(CalendarDomainError):
    """Raised when synthetic SAMPLE and real exchange calendars are mixed or misapplied."""

    error_code: str = "synthetic_calendar_isolation_violation"


def canonicalize_timezone_name(tz_name: str | None) -> str:
    """Normalize market timezone labels (notably Asia/Calcutta -> Asia/Kolkata)."""
    if not isinstance(tz_name, str) or not tz_name.strip():
        raise ValueError("Timezone name must be a non-empty string")
    cleaned = tz_name.strip()
    alias = LEGACY_TIMEZONE_ALIASES.get(cleaned.lower())
    if alias is not None:
        return alias
    try:
        zi = ZoneInfo(cleaned)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unsupported or unknown timezone name: {tz_name!r}") from exc
    return LEGACY_TIMEZONE_ALIASES.get(zi.key.lower(), zi.key)


def normalize_exchange_code(exchange: str) -> str:
    """Canonicalize an exchange identifier to one of NSE, BSE, or SAMPLE."""
    raw = (exchange or "").strip().upper()
    if raw in {"NSE", "NSE_EQ", "NFO"}:
        return "NSE"
    if raw in {"BSE", "BOM", "BSE_EQ", "BFO"}:
        return "BSE"
    if raw == "SAMPLE":
        return "SAMPLE"
    raise ValueError(f"Unsupported exchange '{exchange}' (expected one of NSE, BSE, SAMPLE)")


def _require_real_exchange(exchange: str, *, session_date: date | None = None) -> str:
    resolved = normalize_exchange_code(exchange)
    if resolved == "SAMPLE":
        raise SyntheticCalendarIsolationError(
            "Real exchange calendar cannot resolve synthetic 'SAMPLE' exchange; "
            "use SyntheticSampleCalendarAdapter.",
            exchange="SAMPLE",
            session_date=session_date,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    return resolved


@dataclass(frozen=True)
class CalendarVersionIdentity:
    version_seq: int | None
    version_tag: str
    calendar_mode: CalendarMode
    manifest_sha256: str | None = None

    def __post_init__(self) -> None:
        mode = CalendarMode(self.calendar_mode)
        object.__setattr__(self, "calendar_mode", mode)
        tag = (self.version_tag or "").strip()
        if not tag:
            raise ValueError("version_tag must be a non-empty string")
        object.__setattr__(self, "version_tag", tag)
        if mode == CalendarMode.VERIFIED_REGISTRY:
            if self.version_seq is None or self.version_seq < 1:
                raise ValueError(
                    "verified_registry CalendarVersionIdentity requires positive integer version_seq"
                )
        elif self.version_seq is not None and self.version_seq < 1:
            raise ValueError("version_seq, when provided, must be >= 1")


@dataclass(frozen=True)
class SessionWindow:
    window_seq: int
    window_type: SessionWindowType
    open_time_ist: time
    close_time_ist: time
    session_site: str | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        if self.window_seq < 1:
            raise ValueError("window_seq must be >= 1")
        wtype = SessionWindowType(self.window_type)
        object.__setattr__(self, "window_type", wtype)
        open_clean = self.open_time_ist.replace(tzinfo=None)
        close_clean = self.close_time_ist.replace(tzinfo=None)
        object.__setattr__(self, "open_time_ist", open_clean)
        object.__setattr__(self, "close_time_ist", close_clean)
        if open_clean >= close_clean:
            raise ValueError(
                f"SessionWindow open_time_ist ({open_clean}) must precede close_time_ist ({close_clean})"
            )
        if self.session_site is not None:
            cleaned_site = self.session_site.strip().upper() or None
            object.__setattr__(self, "session_site", cleaned_site)

    def to_kolkata_interval(self, session_date: date) -> tuple[datetime, datetime]:
        return (
            datetime.combine(session_date, self.open_time_ist, tzinfo=MARKET_TZ),
            datetime.combine(session_date, self.close_time_ist, tzinfo=MARKET_TZ),
        )

    def to_utc_interval(self, session_date: date) -> tuple[datetime, datetime]:
        start_ist, end_ist = self.to_kolkata_interval(session_date)
        return start_ist.astimezone(timezone.utc), end_ist.astimezone(timezone.utc)

    def contains(self, instant: datetime, session_date: date) -> bool:
        if instant.tzinfo is None or instant.utcoffset() is None:
            raise ValueError("instant must be timezone-aware")
        start_ist, end_ist = self.to_kolkata_interval(session_date)
        normalized = instant.astimezone(MARKET_TZ)
        return start_ist <= normalized <= end_ist


def _validate_session_windows(
    windows: tuple[SessionWindow, ...],
    *,
    is_open: bool,
    verification_status: VerificationStatus,
) -> None:
    seqs = [w.window_seq for w in windows]
    if len(seqs) != len(set(seqs)):
        raise ValueError("Duplicate window_seq values inside session windows")
    if seqs != sorted(seqs):
        raise ValueError("Session windows must be ordered by ascending window_seq")

    if not is_open:
        if windows:
            raise ValueError("Closed sessions cannot declare intraday trading windows")
        return

    normal_windows = sorted(
        (w for w in windows if w.window_type == SessionWindowType.NORMAL),
        key=lambda w: w.open_time_ist,
    )
    for prev, nxt in zip(normal_windows, normal_windows[1:]):
        if nxt.open_time_ist < prev.close_time_ist:
            raise ValueError(
                f"Overlapping normal windows: {prev.open_time_ist}-{prev.close_time_ist} "
                f"and {nxt.open_time_ist}-{nxt.close_time_ist}"
            )
    if verification_status == VerificationStatus.VERIFIED and not normal_windows:
        raise ValueError("Verified open session must include at least one 'normal' trading window")


@dataclass(frozen=True)
class ExchangeSessionOverride:
    override_id: str
    exchange: str
    session_date: date
    session_type: SessionType
    is_open: bool
    windows: tuple[SessionWindow, ...] = ()
    verification_status: VerificationStatus = VerificationStatus.UNVERIFIED
    circular_id: str | None = None
    source_url: str | None = None
    source_publication_date: date | None = None
    source_sha256: str | None = None
    supersedes_override_id: str | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        oid = (self.override_id or "").strip()
        if not oid:
            raise ValueError("override_id must be a non-empty string")
        object.__setattr__(self, "override_id", oid)
        exch = _require_real_exchange(self.exchange, session_date=self.session_date)
        object.__setattr__(self, "exchange", exch)
        stype = SessionType(self.session_type)
        vstatus = VerificationStatus(self.verification_status)
        object.__setattr__(self, "session_type", stype)
        object.__setattr__(self, "verification_status", vstatus)
        win_tuple = tuple(self.windows)
        object.__setattr__(self, "windows", win_tuple)
        if self.supersedes_override_id is not None and self.supersedes_override_id == oid:
            raise ValueError("Override cannot supersede itself")
        if stype == SessionType.SYNTHETIC_WEEKDAY:
            raise SyntheticCalendarIsolationError(
                "Real exchange override cannot use SYNTHETIC_WEEKDAY session_type",
                exchange=exch,
                session_date=self.session_date,
            )
        if stype == SessionType.UNVERIFIED_WINDOW:
            if vstatus != VerificationStatus.UNVERIFIED:
                raise ValueError("UNVERIFIED_WINDOW override must have verification_status='unverified'")
            if not self.is_open:
                raise ValueError("UNVERIFIED_WINDOW override must have is_open=True")
        _validate_session_windows(win_tuple, is_open=self.is_open, verification_status=vstatus)


@dataclass(frozen=True)
class ExchangeCoverageMetadata:
    exchange: str
    year: int
    coverage_status: CoverageStatus
    coverage_start_date: date | None = None
    coverage_end_date: date | None = None
    annual_circular_id: str | None = None
    annual_source_url: str | None = None
    annual_source_sha256: str | None = None
    verified_by: str | None = None
    verified_at: datetime | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        exch = normalize_exchange_code(self.exchange)
        object.__setattr__(self, "exchange", exch)
        status = CoverageStatus(self.coverage_status)
        object.__setattr__(self, "coverage_status", status)
        if self.year < 1990 or self.year > 2100:
            raise ValueError(f"Unsupported calendar coverage year: {self.year}")
        if self.coverage_start_date is not None and self.coverage_start_date.year != self.year:
            raise ValueError("coverage_start_date must fall within coverage year")
        if self.coverage_end_date is not None and self.coverage_end_date.year != self.year:
            raise ValueError("coverage_end_date must fall within coverage year")
        if (
            self.coverage_start_date is not None
            and self.coverage_end_date is not None
            and self.coverage_start_date > self.coverage_end_date
        ):
            raise ValueError("coverage_start_date cannot exceed coverage_end_date")
        if (self.coverage_start_date is None) != (self.coverage_end_date is None):
            raise ValueError("coverage_start_date and coverage_end_date must both be set or both None")
        if status == CoverageStatus.COMPLETE:
            if self.coverage_start_date is None or self.coverage_end_date is None:
                raise ValueError("COMPLETE coverage requires non-null coverage_start_date and coverage_end_date")
            if exch in INDIAN_EQUITY_EXCHANGES and not (self.annual_circular_id or "").strip():
                raise ValueError(
                    f"COMPLETE coverage for real exchange {exch} ({self.year}) requires annual_circular_id"
                )
        if self.verified_at is not None:
            if self.verified_at.tzinfo is None or self.verified_at.utcoffset() is None:
                raise ValueError("verified_at must be timezone-aware")

    @property
    def is_complete(self) -> bool:
        return self.coverage_status == CoverageStatus.COMPLETE

    def covers_date(self, target_date: date) -> bool:
        if self.coverage_start_date is None or self.coverage_end_date is None:
            return False
        return self.coverage_start_date <= target_date <= self.coverage_end_date


@dataclass(frozen=True)
class ExchangeCoverageSummary:
    exchange: str
    version: CalendarVersionIdentity
    yearly_coverage: tuple[ExchangeCoverageMetadata, ...]

    def __post_init__(self) -> None:
        exch = normalize_exchange_code(self.exchange)
        object.__setattr__(self, "exchange", exch)
        seen_years: set[int] = set()
        for item in self.yearly_coverage:
            if item.exchange != exch:
                raise ValueError(
                    f"ExchangeCoverageSummary for '{exch}' cannot contain record for '{item.exchange}'"
                )
            if item.year in seen_years:
                raise ValueError(f"Duplicate year {item.year} in ExchangeCoverageSummary for '{exch}'")
            seen_years.add(item.year)

    @property
    def max_verified_year(self) -> int | None:
        complete_years = [c.year for c in self.yearly_coverage if c.is_complete]
        return max(complete_years) if complete_years else None

    @property
    def max_partial_year(self) -> int | None:
        partial_or_complete = [
            c.year
            for c in self.yearly_coverage
            if c.coverage_status in {CoverageStatus.PARTIAL, CoverageStatus.COMPLETE}
        ]
        return max(partial_or_complete) if partial_or_complete else None

    @property
    def coverage_start_date(self) -> date | None:
        starts = [c.coverage_start_date for c in self.yearly_coverage if c.is_complete and c.coverage_start_date]
        return min(starts) if starts else None

    @property
    def coverage_end_date(self) -> date | None:
        ends = [c.coverage_end_date for c in self.yearly_coverage if c.is_complete and c.coverage_end_date]
        return max(ends) if ends else None


@dataclass(frozen=True)
class ResolvedExchangeSession:
    exchange: str
    session_date: date
    is_open: bool
    session_type: SessionType
    windows: tuple[SessionWindow, ...]
    calendar_version: CalendarVersionIdentity
    coverage_status: CoverageStatus
    verification_status: VerificationStatus = VerificationStatus.VERIFIED
    timezone_name: str = CANONICAL_MARKET_TIMEZONE
    override_id: str | None = None
    circular_id: str | None = None
    source_url: str | None = None
    notes: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "exchange", normalize_exchange_code(self.exchange))
        stype = SessionType(self.session_type)
        cstatus = CoverageStatus(self.coverage_status)
        vstatus = VerificationStatus(self.verification_status)
        object.__setattr__(self, "session_type", stype)
        object.__setattr__(self, "coverage_status", cstatus)
        object.__setattr__(self, "verification_status", vstatus)
        object.__setattr__(self, "timezone_name", canonicalize_timezone_name(self.timezone_name))
        win_tuple = tuple(self.windows)
        object.__setattr__(self, "windows", win_tuple)
        if stype == SessionType.UNVERIFIED_WINDOW and vstatus != VerificationStatus.UNVERIFIED:
            raise ValueError("UNVERIFIED_WINDOW session must have verification_status='unverified'")
        _validate_session_windows(win_tuple, is_open=self.is_open, verification_status=vstatus)

    @property
    def is_trading_day(self) -> bool:
        return self.is_open

    @property
    def normal_windows(self) -> tuple[SessionWindow, ...]:
        return tuple(w for w in self.windows if w.window_type == SessionWindowType.NORMAL)

    @property
    def session_open_ist(self) -> time | None:
        normals = self.normal_windows
        return min((w.open_time_ist for w in normals), default=None)

    @property
    def session_close_ist(self) -> time | None:
        normals = self.normal_windows
        return max((w.close_time_ist for w in normals), default=None)

    @property
    def is_split_session(self) -> bool:
        return len(self.normal_windows) > 1

    @property
    def is_unverified_window(self) -> bool:
        return self.session_type == SessionType.UNVERIFIED_WINDOW or (
            self.is_open and self.verification_status != VerificationStatus.VERIFIED
        )

    def assert_windows_verified(self) -> None:
        if self.is_unverified_window:
            raise SessionWindowUnverifiedError(
                f"Session {self.exchange} on {self.session_date.isoformat()} exists but its intraday "
                f"trading windows remain unverified.",
                exchange=self.exchange,
                session_date=self.session_date,
                version_seq=self.calendar_version.version_seq,
                version_tag=self.calendar_version.version_tag,
                coverage_status=self.coverage_status,
                calendar_mode=self.calendar_version.calendar_mode,
            )

    def assert_complete_coverage(self) -> None:
        """Fail closed unless this resolved session belongs to COMPLETE verified coverage."""
        if self.coverage_status != CoverageStatus.COMPLETE:
            raise CalendarCoverageError(
                f"Exchange {self.exchange} coverage for {self.session_date.year} is "
                f"'{self.coverage_status.value}', not 'complete'.",
                exchange=self.exchange,
                session_date=self.session_date,
                version_seq=self.calendar_version.version_seq,
                version_tag=self.calendar_version.version_tag,
                coverage_status=self.coverage_status,
                calendar_mode=self.calendar_version.calendar_mode,
            )


@dataclass(frozen=True)
class CalendarResolutionResult:
    session: ResolvedExchangeSession
    resolution_source: str
    warnings: tuple[str, ...] = ()


@dataclass(frozen=True)
class SessionRangeResolution:
    exchange: str
    start_date: date
    end_date: date
    calendar_version: CalendarVersionIdentity
    coverage_status: CoverageStatus
    sessions: tuple[ResolvedExchangeSession, ...]
    trading_dates: frozenset[date]
    closed_dates: frozenset[date]
    warnings: tuple[str, ...] = ()

    def session_for(self, session_date: date) -> ResolvedExchangeSession | None:
        for sess in self.sessions:
            if sess.session_date == session_date:
                return sess
        return None

    def missing_trading_dates(self, observed_dates: Iterable[date]) -> list[date]:
        observed = set(observed_dates)
        return sorted(d for d in self.trading_dates if d not in observed)


@dataclass(frozen=True)
class CalendarSnapshot:
    """Immutable domain snapshot of one versioned NSE/BSE calendar registry state."""

    version: CalendarVersionIdentity
    coverage_by_exchange: Mapping[str, tuple[ExchangeCoverageMetadata, ...]]
    overrides: Mapping[tuple[str, date], ExchangeSessionOverride] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.version.calendar_mode != CalendarMode.VERIFIED_REGISTRY:
            raise ValueError("CalendarSnapshot requires CalendarMode.VERIFIED_REGISTRY")

        normalized_cov: dict[str, tuple[ExchangeCoverageMetadata, ...]] = {}
        complete_years: set[tuple[str, int]] = set()
        for raw_exch, items in self.coverage_by_exchange.items():
            exch = _require_real_exchange(raw_exch)
            cov_tuple = tuple(sorted(items, key=lambda c: c.year))
            for item in cov_tuple:
                if item.exchange != exch:
                    raise ValueError(f"Coverage mismatch: key '{exch}' contains '{item.exchange}'")
                if item.is_complete:
                    complete_years.add((exch, item.year))
            normalized_cov[exch] = cov_tuple
        object.__setattr__(self, "coverage_by_exchange", normalized_cov)

        normalized_ovr: dict[tuple[str, date], ExchangeSessionOverride] = {}
        for (raw_exch, dt), ovr in self.overrides.items():
            exch = _require_real_exchange(raw_exch, session_date=dt)
            if ovr.exchange != exch or ovr.session_date != dt:
                raise ValueError(
                    f"Override key ({raw_exch}, {dt}) disagrees with override ({ovr.exchange}, {ovr.session_date})"
                )
            if (exch, dt.year) in complete_years and (
                ovr.verification_status != VerificationStatus.VERIFIED
                or ovr.session_type == SessionType.UNVERIFIED_WINDOW
            ):
                raise ValueError(
                    f"COMPLETE calendar coverage for {exch} {dt.year} cannot contain unverified override on {dt.isoformat()}"
                )
            normalized_ovr[(exch, dt)] = ovr
        object.__setattr__(self, "overrides", normalized_ovr)


class ExchangeCalendarPort(ABC):
    """Authoritative port for exchange-specific session lookup, coverage queries, and range scans."""

    @abstractmethod
    def get_version_identity(self, *, version_seq: int | None = None) -> CalendarVersionIdentity:
        """Return the resolved active or requested historical calendar version identity."""

    @abstractmethod
    def get_coverage_summary(
        self,
        exchange: str,
        *,
        version_seq: int | None = None,
    ) -> ExchangeCoverageSummary:
        """Return per-exchange verified coverage metadata."""

    @abstractmethod
    def resolve_session(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = False,
    ) -> ResolvedExchangeSession:
        """Resolve an exchange session fail-closed for the given local Asia/Kolkata date."""

    @abstractmethod
    def resolve_session_with_metadata(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = False,
    ) -> CalendarResolutionResult:
        """Resolve session together with audit source and non-silent warnings."""

    @abstractmethod
    def resolve_session_range(
        self,
        exchange: str,
        start_date: date,
        end_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = True,
    ) -> SessionRangeResolution:
        """Resolve every calendar date across [start_date, end_date] inclusive."""

    @abstractmethod
    def is_trading_day(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
    ) -> bool:
        """Return True iff the exchange is open for trading on session_date under verified coverage."""

    def missing_trading_sessions(
        self,
        exchange: str,
        observed_dates: Iterable[date],
        *,
        start_date: date,
        end_date: date,
        version_seq: int | None = None,
    ) -> list[date]:
        resolved_range = self.resolve_session_range(
            exchange,
            start_date,
            end_date,
            version_seq=version_seq,
            require_verified_windows=True,
        )
        for sess in resolved_range.sessions:
            sess.assert_windows_verified()
            sess.assert_complete_coverage()
        if resolved_range.coverage_status != CoverageStatus.COMPLETE:
            raise CalendarCoverageError(
                f"Exchange {resolved_range.exchange} coverage for range "
                f"{start_date.isoformat()}..{end_date.isoformat()} is "
                f"'{resolved_range.coverage_status.value}', not 'complete'.",
                exchange=resolved_range.exchange,
                session_date=start_date,
                version_seq=resolved_range.calendar_version.version_seq,
                version_tag=resolved_range.calendar_version.version_tag,
                coverage_status=resolved_range.coverage_status,
                calendar_mode=resolved_range.calendar_version.calendar_mode,
            )
        return resolved_range.missing_trading_dates(observed_dates)

    def is_timestamp_in_session(
        self,
        exchange: str,
        raw_ts: str | datetime,
        *,
        timeframe: str = "1d",
        version_seq: int | None = None,
    ) -> bool:
        ist_dt = normalize_market_datetime(raw_ts)
        tf = timeframe.strip().lower()
        require_windows = tf not in {"1d", "1w"}
        session = self.resolve_session(
            exchange,
            ist_dt.date(),
            version_seq=version_seq,
            require_verified_windows=True,
        )
        session.assert_windows_verified()
        session.assert_complete_coverage()
        if not session.is_open:
            return False
        if not require_windows:
            return True
        return any(w.contains(ist_dt, ist_dt.date()) for w in session.normal_windows)


class VersionedExchangeCalendar(ExchangeCalendarPort):
    """Fail-closed domain implementation for NSE and BSE backed by immutable snapshots.

    Never performs a silent weekday fallback when exchange coverage is unverified, partial,
    out of horizon, or missing an active snapshot version.
    """

    def __init__(
        self,
        *,
        snapshots: Mapping[int, CalendarSnapshot] | None = None,
        active_version_seq: int | None = None,
    ) -> None:
        self._snapshots: dict[int, CalendarSnapshot] = dict(snapshots or {})
        self._active_version_seq = active_version_seq
        if active_version_seq is not None and active_version_seq not in self._snapshots:
            raise RegistryNoActiveVersionError(
                f"Active calendar version_seq={active_version_seq} is missing from snapshot store.",
                version_seq=active_version_seq,
                calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            )

    def _select_snapshot(self, *, version_seq: int | None = None) -> CalendarSnapshot:
        target_seq = self._active_version_seq if version_seq is None else version_seq
        if target_seq is None:
            raise RegistryNoActiveVersionError(
                "No active real-exchange calendar version is loaded; failing closed.",
                calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            )
        snap = self._snapshots.get(target_seq)
        if snap is None:
            raise RegistryNoActiveVersionError(
                f"Requested calendar version_seq={target_seq} is not present in registry.",
                error_code="calendar_version_not_found",
                version_seq=target_seq,
                calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            )
        return snap

    def get_version_identity(self, *, version_seq: int | None = None) -> CalendarVersionIdentity:
        return self._select_snapshot(version_seq=version_seq).version

    def get_coverage_summary(
        self,
        exchange: str,
        *,
        version_seq: int | None = None,
    ) -> ExchangeCoverageSummary:
        exch = _require_real_exchange(exchange)
        snap = self._select_snapshot(version_seq=version_seq)
        cov = snap.coverage_by_exchange.get(exch, ())
        return ExchangeCoverageSummary(exchange=exch, version=snap.version, yearly_coverage=cov)

    def resolve_session_with_metadata(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = False,
    ) -> CalendarResolutionResult:
        exch = _require_real_exchange(exchange, session_date=session_date)
        snap = self._select_snapshot(version_seq=version_seq)
        ver = snap.version
        cov_items = snap.coverage_by_exchange.get(exch, ())
        cov_by_year = {c.year: c for c in cov_items}
        year_cov = cov_by_year.get(session_date.year)

        override = snap.overrides.get((exch, session_date))
        if (
            override is not None
            and override.session_type == SessionType.UNVERIFIED_WINDOW
        ):
            resolved_unverified = ResolvedExchangeSession(
                exchange=exch,
                session_date=session_date,
                is_open=override.is_open,
                session_type=override.session_type,
                windows=override.windows,
                calendar_version=ver,
                coverage_status=year_cov.coverage_status if year_cov else CoverageStatus.UNVERIFIED,
                verification_status=override.verification_status,
                timezone_name=CANONICAL_MARKET_TIMEZONE,
                override_id=override.override_id,
                circular_id=override.circular_id,
                source_url=override.source_url,
                notes=override.notes,
            )
            if require_verified_windows:
                resolved_unverified.assert_windows_verified()
            return CalendarResolutionResult(
                session=resolved_unverified,
                resolution_source="override_unverified_window",
                warnings=("unverified_session_windows",),
            )

        if year_cov is None:
            complete_ends = [
                c.coverage_end_date for c in cov_items if c.is_complete and c.coverage_end_date
            ]
            max_end = max(complete_ends) if complete_ends else None
            if max_end is not None and session_date > max_end:
                raise UnverifiedCalendarHorizonError(
                    f"Date {session_date.isoformat()} exceeds verified {exch} coverage horizon "
                    f"({max_end.isoformat()}); future calendars require verified official circulars.",
                    exchange=exch,
                    session_date=session_date,
                    coverage_end_date=max_end,
                    version_seq=ver.version_seq,
                    version_tag=ver.version_tag,
                    coverage_status=CoverageStatus.UNVERIFIED,
                    calendar_mode=ver.calendar_mode,
                )
            raise CalendarCoverageError(
                f"No calendar coverage metadata exists for {exch} in year {session_date.year}; failing closed.",
                exchange=exch,
                session_date=session_date,
                version_seq=ver.version_seq,
                version_tag=ver.version_tag,
                coverage_status=CoverageStatus.UNVERIFIED,
                calendar_mode=ver.calendar_mode,
            )

        if year_cov.coverage_status != CoverageStatus.COMPLETE:
            raise CalendarCoverageError(
                f"Exchange {exch} coverage for {session_date.year} is '{year_cov.coverage_status.value}', "
                f"not 'complete'; refusing silent weekday fallback for {session_date.isoformat()}.",
                exchange=exch,
                session_date=session_date,
                version_seq=ver.version_seq,
                version_tag=ver.version_tag,
                coverage_status=year_cov.coverage_status,
                calendar_mode=ver.calendar_mode,
            )

        if not year_cov.covers_date(session_date):
            assert year_cov.coverage_end_date is not None
            if session_date > year_cov.coverage_end_date:
                raise UnverifiedCalendarHorizonError(
                    f"Date {session_date.isoformat()} exceeds verified {exch} coverage_end_date "
                    f"({year_cov.coverage_end_date.isoformat()}).",
                    exchange=exch,
                    session_date=session_date,
                    coverage_end_date=year_cov.coverage_end_date,
                    version_seq=ver.version_seq,
                    version_tag=ver.version_tag,
                    coverage_status=year_cov.coverage_status,
                    calendar_mode=ver.calendar_mode,
                )
            raise CalendarCoverageError(
                f"Date {session_date.isoformat()} precedes verified {exch} coverage_start_date "
                f"({year_cov.coverage_start_date.isoformat() if year_cov.coverage_start_date else 'None'}).",
                exchange=exch,
                session_date=session_date,
                version_seq=ver.version_seq,
                version_tag=ver.version_tag,
                coverage_status=year_cov.coverage_status,
                calendar_mode=ver.calendar_mode,
            )

        override = snap.overrides.get((exch, session_date))
        if override is not None:
            resolved = ResolvedExchangeSession(
                exchange=exch,
                session_date=session_date,
                is_open=override.is_open,
                session_type=override.session_type,
                windows=override.windows,
                calendar_version=ver,
                coverage_status=year_cov.coverage_status,
                verification_status=override.verification_status,
                timezone_name=CANONICAL_MARKET_TIMEZONE,
                override_id=override.override_id,
                circular_id=override.circular_id,
                source_url=override.source_url,
                notes=override.notes,
            )
            if require_verified_windows:
                resolved.assert_windows_verified()
            return CalendarResolutionResult(
                session=resolved,
                resolution_source="override_verified",
            )

        if session_date.weekday() >= 5:
            return CalendarResolutionResult(
                session=ResolvedExchangeSession(
                    exchange=exch,
                    session_date=session_date,
                    is_open=False,
                    session_type=SessionType.WEEKEND_CLOSED,
                    windows=(),
                    calendar_version=ver,
                    coverage_status=year_cov.coverage_status,
                    verification_status=VerificationStatus.VERIFIED,
                    timezone_name=CANONICAL_MARKET_TIMEZONE,
                    circular_id=year_cov.annual_circular_id,
                    source_url=year_cov.annual_source_url,
                ),
                resolution_source="annual_baseline_verified",
            )

        return CalendarResolutionResult(
            session=ResolvedExchangeSession(
                exchange=exch,
                session_date=session_date,
                is_open=True,
                session_type=SessionType.NORMAL,
                windows=(
                    SessionWindow(
                        window_seq=1,
                        window_type=SessionWindowType.NORMAL,
                        open_time_ist=NSE_BSE_SESSION_OPEN,
                        close_time_ist=NSE_BSE_SESSION_CLOSE,
                    ),
                ),
                calendar_version=ver,
                coverage_status=year_cov.coverage_status,
                verification_status=VerificationStatus.VERIFIED,
                timezone_name=CANONICAL_MARKET_TIMEZONE,
                circular_id=year_cov.annual_circular_id,
                source_url=year_cov.annual_source_url,
            ),
            resolution_source="annual_baseline_verified",
        )

    def resolve_session(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = False,
    ) -> ResolvedExchangeSession:
        return self.resolve_session_with_metadata(
            exchange,
            session_date,
            version_seq=version_seq,
            require_verified_windows=require_verified_windows,
        ).session

    def resolve_session_range(
        self,
        exchange: str,
        start_date: date,
        end_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = True,
    ) -> SessionRangeResolution:
        exch = _require_real_exchange(exchange, session_date=start_date)
        if start_date > end_date:
            raise ValueError(f"start_date ({start_date}) cannot exceed end_date ({end_date})")
        snap = self._select_snapshot(version_seq=version_seq)
        return _build_session_range_resolution(
            port=self,
            exchange=exch,
            start_date=start_date,
            end_date=end_date,
            version=snap.version,
            version_seq=snap.version.version_seq,
            require_verified_windows=require_verified_windows,
        )

    def is_trading_day(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
    ) -> bool:
        resolved = self.resolve_session(
            exchange,
            session_date,
            version_seq=version_seq,
            require_verified_windows=True,
        )
        resolved.assert_windows_verified()
        resolved.assert_complete_coverage()
        return resolved.is_open


def _derive_range_coverage(
    sessions: tuple[ResolvedExchangeSession, ...],
) -> tuple[CoverageStatus, tuple[str, ...]]:
    """Derive range coverage status and warnings honestly from resolved sessions."""
    has_unverified_window = any(s.is_unverified_window for s in sessions)
    all_complete = bool(sessions) and all(
        s.coverage_status == CoverageStatus.COMPLETE and not s.is_unverified_window
        for s in sessions
    )
    all_unverified = bool(sessions) and all(
        s.coverage_status == CoverageStatus.UNVERIFIED for s in sessions
    )
    if all_complete:
        derived_coverage = CoverageStatus.COMPLETE
    elif all_unverified:
        derived_coverage = CoverageStatus.UNVERIFIED
    else:
        derived_coverage = CoverageStatus.PARTIAL

    warnings: list[str] = []
    if has_unverified_window:
        warnings.append("unverified_session_windows_in_range")
    if derived_coverage != CoverageStatus.COMPLETE:
        warnings.append(f"incomplete_calendar_coverage:{derived_coverage.value}")
    return derived_coverage, tuple(warnings)


def _build_session_range_resolution(
    *,
    port: ExchangeCalendarPort,
    exchange: str,
    start_date: date,
    end_date: date,
    version: CalendarVersionIdentity,
    version_seq: int | None = None,
    require_verified_windows: bool = True,
) -> SessionRangeResolution:
    if start_date > end_date:
        raise ValueError(f"start_date ({start_date}) cannot exceed end_date ({end_date})")
    sessions: list[ResolvedExchangeSession] = []
    trading_dates: set[date] = set()
    closed_dates: set[date] = set()
    cursor = start_date
    while cursor <= end_date:
        resolved = port.resolve_session(
            exchange,
            cursor,
            version_seq=version_seq,
            require_verified_windows=require_verified_windows,
        )
        if require_verified_windows:
            resolved.assert_windows_verified()
            resolved.assert_complete_coverage()
        sessions.append(resolved)
        if resolved.is_open:
            trading_dates.add(cursor)
        else:
            closed_dates.add(cursor)
        cursor += timedelta(days=1)
    session_tuple = tuple(sessions)
    derived_coverage, warnings = _derive_range_coverage(session_tuple)
    return SessionRangeResolution(
        exchange=exchange,
        start_date=start_date,
        end_date=end_date,
        calendar_version=version,
        coverage_status=derived_coverage,
        sessions=session_tuple,
        trading_dates=frozenset(trading_dates),
        closed_dates=frozenset(closed_dates),
        warnings=warnings,
    )


def create_fail_closed_unverified_calendar() -> VersionedExchangeCalendar:
    """Return an unseeded real-exchange calendar domain object that fails closed on NSE/BSE."""
    return VersionedExchangeCalendar(snapshots={}, active_version_seq=None)


class SyntheticSampleCalendarAdapter(ExchangeCalendarPort):
    """Strictly isolated calendar adapter exclusively for exchange='SAMPLE' synthetic data.

    Rejects NSE/BSE and any non-SAMPLE exchange with `SyntheticCalendarIsolationError`
    so synthetic Mon-Fri fixture assumptions can never leak into real-market workflows.
    """

    def __init__(
        self,
        *,
        version_tag: str = "synthetic-sample-v1",
        closed_dates: Iterable[date] = (),
        open_weekend_dates: Iterable[date] = (),
        coverage_start_year: int = 2000,
        coverage_end_year: int = 2035,
    ) -> None:
        self._version = CalendarVersionIdentity(
            version_seq=None,
            version_tag=version_tag,
            calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
        )
        self._closed_dates = frozenset(closed_dates)
        self._open_weekend_dates = frozenset(open_weekend_dates)
        self._start_year = coverage_start_year
        self._end_year = coverage_end_year
        if self._start_year > self._end_year:
            raise ValueError("coverage_start_year cannot exceed coverage_end_year")

    def _require_sample_exchange(
        self,
        exchange: str,
        *,
        session_date: date | None = None,
    ) -> str:
        raw = (exchange or "").strip().upper()
        if raw != "SAMPLE":
            raise SyntheticCalendarIsolationError(
                f"SyntheticSampleCalendarAdapter accepts only exchange='SAMPLE', rejected {exchange!r}.",
                exchange=raw or None,
                session_date=session_date,
                version_tag=self._version.version_tag,
                calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
            )
        return "SAMPLE"

    def _check_version_seq(self, version_seq: int | None) -> None:
        if version_seq is not None:
            raise SyntheticCalendarIsolationError(
                f"SyntheticSampleCalendarAdapter does not resolve real registry version_seq={version_seq}.",
                exchange="SAMPLE",
                version_seq=version_seq,
                version_tag=self._version.version_tag,
                calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
            )

    def get_version_identity(self, *, version_seq: int | None = None) -> CalendarVersionIdentity:
        self._check_version_seq(version_seq)
        return self._version

    def get_coverage_summary(
        self,
        exchange: str,
        *,
        version_seq: int | None = None,
    ) -> ExchangeCoverageSummary:
        self._require_sample_exchange(exchange)
        self._check_version_seq(version_seq)
        yearly = tuple(
            ExchangeCoverageMetadata(
                exchange="SAMPLE",
                year=yr,
                coverage_status=CoverageStatus.COMPLETE,
                coverage_start_date=date(yr, 1, 1),
                coverage_end_date=date(yr, 12, 31),
                notes="Isolated synthetic SAMPLE calendar",
            )
            for yr in range(self._start_year, self._end_year + 1)
        )
        return ExchangeCoverageSummary(
            exchange="SAMPLE",
            version=self._version,
            yearly_coverage=yearly,
        )

    def resolve_session_with_metadata(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = False,
    ) -> CalendarResolutionResult:
        self._require_sample_exchange(exchange, session_date=session_date)
        self._check_version_seq(version_seq)
        if session_date in self._closed_dates:
            return CalendarResolutionResult(
                session=ResolvedExchangeSession(
                    exchange="SAMPLE",
                    session_date=session_date,
                    is_open=False,
                    session_type=SessionType.CLOSED_HOLIDAY,
                    windows=(),
                    calendar_version=self._version,
                    coverage_status=CoverageStatus.COMPLETE,
                    verification_status=VerificationStatus.VERIFIED,
                    timezone_name=CANONICAL_MARKET_TIMEZONE,
                    notes="Synthetic SAMPLE fixture closed date",
                ),
                resolution_source="synthetic_sample_rule",
            )
        is_weekend = session_date.weekday() >= 5
        if is_weekend and session_date not in self._open_weekend_dates:
            return CalendarResolutionResult(
                session=ResolvedExchangeSession(
                    exchange="SAMPLE",
                    session_date=session_date,
                    is_open=False,
                    session_type=SessionType.WEEKEND_CLOSED,
                    windows=(),
                    calendar_version=self._version,
                    coverage_status=CoverageStatus.COMPLETE,
                    verification_status=VerificationStatus.VERIFIED,
                    timezone_name=CANONICAL_MARKET_TIMEZONE,
                ),
                resolution_source="synthetic_sample_rule",
            )
        return CalendarResolutionResult(
            session=ResolvedExchangeSession(
                exchange="SAMPLE",
                session_date=session_date,
                is_open=True,
                session_type=SessionType.SYNTHETIC_WEEKDAY,
                windows=(
                    SessionWindow(
                        window_seq=1,
                        window_type=SessionWindowType.NORMAL,
                        open_time_ist=NSE_BSE_SESSION_OPEN,
                        close_time_ist=NSE_BSE_SESSION_CLOSE,
                    ),
                ),
                calendar_version=self._version,
                coverage_status=CoverageStatus.COMPLETE,
                verification_status=VerificationStatus.VERIFIED,
                timezone_name=CANONICAL_MARKET_TIMEZONE,
                notes="Synthetic SAMPLE Mon-Fri fixture session",
            ),
            resolution_source="synthetic_sample_rule",
        )

    def resolve_session(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = False,
    ) -> ResolvedExchangeSession:
        return self.resolve_session_with_metadata(
            exchange,
            session_date,
            version_seq=version_seq,
            require_verified_windows=require_verified_windows,
        ).session

    def resolve_session_range(
        self,
        exchange: str,
        start_date: date,
        end_date: date,
        *,
        version_seq: int | None = None,
        require_verified_windows: bool = True,
    ) -> SessionRangeResolution:
        self._require_sample_exchange(exchange, session_date=start_date)
        self._check_version_seq(version_seq)
        return _build_session_range_resolution(
            port=self,
            exchange="SAMPLE",
            start_date=start_date,
            end_date=end_date,
            version=self._version,
            version_seq=None,
            require_verified_windows=require_verified_windows,
        )

    def is_trading_day(
        self,
        exchange: str,
        session_date: date,
        *,
        version_seq: int | None = None,
    ) -> bool:
        return self.resolve_session(exchange, session_date, version_seq=version_seq).is_open


def normalize_market_datetime(
    raw: str | datetime,
    *,
    source_timezone: str | None = None,
    assume_market_tz_if_naive: bool = False,
    is_daily: bool = False,
) -> datetime:
    """Parse or normalize a market timestamp into a timezone-aware Asia/Kolkata datetime."""
    default_tz = (
        ZoneInfo(canonicalize_timezone_name(source_timezone))
        if source_timezone is not None
        else MARKET_TZ
    )
    if isinstance(raw, datetime):
        if raw.tzinfo is None or raw.utcoffset() is None:
            if not assume_market_tz_if_naive and source_timezone is None:
                raise ValueError(f"Timezone-naive datetime rejected without source_timezone: {raw!r}")
            return raw.replace(tzinfo=default_tz).astimezone(MARKET_TZ)
        return raw.astimezone(MARKET_TZ)

    if not isinstance(raw, str) or not raw.strip():
        raise ValueError("Timestamp must be a non-empty string")
    text = raw.strip()
    try:
        return parse_timestamp(text)
    except ValueError:
        pass

    if is_daily:
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%d-%b-%Y", "%Y/%m/%d"):
            try:
                parsed_date = datetime.strptime(text, fmt).date()
                return datetime.combine(parsed_date, NSE_BSE_SESSION_OPEN, tzinfo=default_tz).astimezone(
                    MARKET_TZ
                )
            except ValueError:
                continue

    if assume_market_tz_if_naive or source_timezone is not None:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
            try:
                naive = datetime.strptime(text, fmt)
                return naive.replace(tzinfo=default_tz).astimezone(MARKET_TZ)
            except ValueError:
                continue

    raise ValueError(f"Invalid or timezone-ambiguous market timestamp: {raw!r}")


# Retired legacy static holiday dictionary kept only so historical migration/test imports resolve cleanly.
# Real NSE/BSE runtime code must NEVER fall back to this constant; use VersionedExchangeCalendar instead.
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
    return normalize_market_datetime(
        raw,
        is_daily=is_daily,
        assume_market_tz_if_naive=True,
    ).isoformat()


def is_indian_session_time(
    bar_time: str,
    *,
    exchange: str,
    timeframe: str,
    calendar: ExchangeCalendarPort | None = None,
    version_seq: int | None = None,
) -> bool:
    """Verify bar timestamp against a pinned ExchangeCalendarPort (no unverified Mon-Fri fallback)."""
    exch = normalize_exchange_code(exchange)
    if calendar is not None:
        return calendar.is_timestamp_in_session(
            exch,
            bar_time,
            timeframe=timeframe,
            version_seq=version_seq,
        )
    if exch == "SAMPLE":
        return SyntheticSampleCalendarAdapter().is_timestamp_in_session(
            "SAMPLE",
            bar_time,
            timeframe=timeframe,
        )
    raise CalendarCoverageError(
        f"Real-exchange session time check for '{exch}' requires a verified ExchangeCalendarPort; "
        f"refusing unverified weekday or 09:15-15:30 assumption.",
        exchange=exch,
        calendar_mode=CalendarMode.VERIFIED_REGISTRY,
    )


def _validate_version_identity_contract(
    identity: object,
    *,
    role: str,
    exch: str,
    requested_version_seq: int | None,
) -> CalendarVersionIdentity:
    """Validate CalendarVersionIdentity contract invariants even for untrusted/mocked ports."""
    expected_mode = CalendarMode.SYNTHETIC_SAMPLE if exch == "SAMPLE" else CalendarMode.VERIFIED_REGISTRY
    if not isinstance(identity, CalendarVersionIdentity):
        raise CalendarCoverageError(
            f"Calendar returned invalid {role} type '{type(identity).__name__}' for '{exch}'.",
            exchange=exch,
            version_seq=requested_version_seq,
            calendar_mode=expected_mode,
            details={
                "role": role,
                "expected_type": "CalendarVersionIdentity",
                "actual_type": type(identity).__name__,
            },
        )
    if not isinstance(identity.calendar_mode, CalendarMode):
        raise CalendarCoverageError(
            f"Calendar {role} has invalid calendar_mode {identity.calendar_mode!r} for '{exch}'.",
            exchange=exch,
            version_seq=requested_version_seq,
            calendar_mode=expected_mode,
            details={"role": role, "calendar_mode": repr(identity.calendar_mode)},
        )
    if not isinstance(identity.version_tag, str) or not identity.version_tag.strip():
        raise CalendarCoverageError(
            f"Calendar {role} requires a non-empty string version_tag for '{exch}'.",
            exchange=exch,
            version_seq=requested_version_seq,
            calendar_mode=identity.calendar_mode,
            details={"role": role, "version_tag": repr(identity.version_tag)},
        )
    seq = identity.version_seq
    if seq is not None and (isinstance(seq, bool) or not isinstance(seq, int) or seq < 1):
        raise CalendarCoverageError(
            f"Calendar {role} has invalid version_seq {seq!r} for '{exch}'.",
            exchange=exch,
            version_seq=requested_version_seq,
            version_tag=identity.version_tag,
            calendar_mode=identity.calendar_mode,
            details={"role": role, "version_seq": repr(seq)},
        )
    if identity.calendar_mode == CalendarMode.VERIFIED_REGISTRY and seq is None:
        raise CalendarCoverageError(
            f"Calendar {role} in verified_registry mode requires integer version_seq >= 1 for '{exch}'.",
            exchange=exch,
            version_seq=requested_version_seq,
            version_tag=identity.version_tag,
            calendar_mode=identity.calendar_mode,
            details={"role": role},
        )
    if identity.manifest_sha256 is not None and not isinstance(identity.manifest_sha256, str):
        raise CalendarCoverageError(
            f"Calendar {role} has invalid manifest_sha256 type '{type(identity.manifest_sha256).__name__}'.",
            exchange=exch,
            version_seq=seq if seq is not None else requested_version_seq,
            version_tag=identity.version_tag,
            calendar_mode=identity.calendar_mode,
            details={"role": role},
        )
    return identity


def _validate_coverage_summary_contract(
    raw_summary: object,
    *,
    exch: str,
    requested_version_seq: int | None,
) -> tuple[ExchangeCoverageSummary, CalendarVersionIdentity]:
    """Validate ExchangeCoverageSummary type, exchange identity, version contract, and metadata tuple."""
    expected_mode = CalendarMode.SYNTHETIC_SAMPLE if exch == "SAMPLE" else CalendarMode.VERIFIED_REGISTRY
    if not isinstance(raw_summary, ExchangeCoverageSummary):
        raise CalendarCoverageError(
            f"Calendar returned invalid coverage summary type '{type(raw_summary).__name__}' for '{exch}'.",
            exchange=exch,
            version_seq=requested_version_seq,
            calendar_mode=expected_mode,
            details={
                "expected_type": "ExchangeCoverageSummary",
                "actual_type": type(raw_summary).__name__,
            },
        )

    version = _validate_version_identity_contract(
        getattr(raw_summary, "version", None),
        role="coverage_summary.version",
        exch=exch,
        requested_version_seq=requested_version_seq,
    )
    resolved_seq = version.version_seq if version.version_seq is not None else requested_version_seq

    raw_summary_exch = getattr(raw_summary, "exchange", None)
    if not isinstance(raw_summary_exch, str):
        raise CalendarCoverageError(
            f"Calendar coverage summary exchange must be a string, got '{type(raw_summary_exch).__name__}'.",
            exchange=exch,
            version_seq=resolved_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
            details={"expected_exchange": exch, "returned_exchange": repr(raw_summary_exch)},
        )
    try:
        summary_exch = normalize_exchange_code(raw_summary_exch)
    except (AttributeError, TypeError, ValueError) as exc:
        raise CalendarCoverageError(
            f"Calendar returned invalid coverage summary exchange {raw_summary_exch!r} for '{exch}'.",
            exchange=exch,
            version_seq=resolved_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
            details={"expected_exchange": exch, "returned_exchange": repr(raw_summary_exch)},
        ) from exc

    if (exch == "SAMPLE") != (summary_exch == "SAMPLE"):
        raise SyntheticCalendarIsolationError(
            f"Calendar coverage summary exchange '{summary_exch}' violates SAMPLE isolation for requested '{exch}'.",
            exchange=exch,
            version_seq=resolved_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
            details={"expected_exchange": exch, "returned_exchange": summary_exch},
        )
    if summary_exch != exch:
        raise CalendarCoverageError(
            f"Calendar coverage summary exchange '{summary_exch}' does not match requested exchange '{exch}'.",
            exchange=exch,
            version_seq=resolved_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
            details={"expected_exchange": exch, "returned_exchange": summary_exch},
        )

    yearly = getattr(raw_summary, "yearly_coverage", None)
    if not isinstance(yearly, tuple):
        raise CalendarCoverageError(
            f"Calendar coverage summary yearly_coverage for '{exch}' must be a tuple, "
            f"got '{type(yearly).__name__}'.",
            exchange=exch,
            version_seq=resolved_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
            details={"expected_type": "tuple", "actual_type": type(yearly).__name__},
        )

    seen_years: set[int] = set()
    for idx, item in enumerate(yearly):
        if not isinstance(item, ExchangeCoverageMetadata):
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] for '{exch}' has invalid type '{type(item).__name__}'.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "actual_type": type(item).__name__},
            )
        item_exch_raw = getattr(item, "exchange", None)
        if not isinstance(item_exch_raw, str):
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] exchange must be a string for '{exch}'.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "returned_exchange": repr(item_exch_raw)},
            )
        try:
            item_exch = normalize_exchange_code(item_exch_raw)
        except (AttributeError, TypeError, ValueError) as exc:
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] has invalid exchange {item_exch_raw!r} for '{exch}'.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "returned_exchange": repr(item_exch_raw)},
            ) from exc
        if item_exch != exch:
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] exchange '{item_exch}' does not match requested '{exch}'.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "expected_exchange": exch, "returned_exchange": item_exch},
            )
        yr = getattr(item, "year", None)
        if isinstance(yr, bool) or not isinstance(yr, int) or yr < 1990 or yr > 2100:
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] has invalid year {yr!r} for '{exch}'.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "year": repr(yr)},
            )
        if yr in seen_years:
            raise CalendarCoverageError(
                f"Calendar coverage summary for '{exch}' contains duplicate year {yr}.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"duplicate_year": yr},
            )
        seen_years.add(yr)
        if not isinstance(getattr(item, "coverage_status", None), CoverageStatus):
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] has invalid coverage_status {getattr(item, 'coverage_status', None)!r}.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "coverage_status": repr(getattr(item, "coverage_status", None))},
            )
        sdate = getattr(item, "coverage_start_date", None)
        edate = getattr(item, "coverage_end_date", None)
        if sdate is not None and (isinstance(sdate, datetime) or not isinstance(sdate, date) or sdate.year != yr):
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] has invalid coverage_start_date {sdate!r} for year {yr}.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "year": yr},
            )
        if edate is not None and (isinstance(edate, datetime) or not isinstance(edate, date) or edate.year != yr):
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] has invalid coverage_end_date {edate!r} for year {yr}.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "year": yr},
            )
        if sdate is not None and edate is not None and sdate > edate:
            raise CalendarCoverageError(
                f"Calendar yearly_coverage[{idx}] start date precedes end date for year {yr}.",
                exchange=exch,
                version_seq=resolved_seq,
                version_tag=version.version_tag,
                calendar_mode=version.calendar_mode,
                details={"index": idx, "year": yr},
            )

    return raw_summary, version


def _validate_missing_sessions_calendar(
    calendar: ExchangeCalendarPort,
    *,
    exch: str,
    raw_exchange: str,
    version_seq: int | None,
) -> ExchangeCoverageSummary:
    """Enforce exchange/calendar isolation and strict summary/version contracts before date checks."""
    if exch == "SAMPLE":
        if not isinstance(calendar, SyntheticSampleCalendarAdapter):
            raise SyntheticCalendarIsolationError(
                "Real or non-synthetic calendar cannot resolve synthetic 'SAMPLE' exchange; "
                "use SyntheticSampleCalendarAdapter.",
                exchange="SAMPLE",
                version_seq=version_seq,
                calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            )
    elif isinstance(calendar, SyntheticSampleCalendarAdapter):
        raise SyntheticCalendarIsolationError(
            f"SyntheticSampleCalendarAdapter accepts only exchange='SAMPLE', rejected {raw_exchange!r}.",
            exchange=exch,
            version_seq=version_seq,
            calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
        )

    if not (
        callable(getattr(calendar, "get_coverage_summary", None))
        and callable(getattr(calendar, "get_version_identity", None))
    ):
        raise CalendarCoverageError(
            f"Calendar object for '{exch}' does not implement required ExchangeCalendarPort methods.",
            exchange=exch,
            version_seq=version_seq,
            calendar_mode=CalendarMode.SYNTHETIC_SAMPLE if exch == "SAMPLE" else CalendarMode.VERIFIED_REGISTRY,
            details={"actual_type": type(calendar).__name__},
        )

    raw_summary = calendar.get_coverage_summary(exch, version_seq=version_seq)
    summary, version = _validate_coverage_summary_contract(
        raw_summary,
        exch=exch,
        requested_version_seq=version_seq,
    )

    if exch == "SAMPLE" and version.calendar_mode != CalendarMode.SYNTHETIC_SAMPLE:
        raise SyntheticCalendarIsolationError(
            "Synthetic 'SAMPLE' exchange requires a synthetic_sample calendar adapter.",
            exchange="SAMPLE",
            version_seq=version.version_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
        )
    if exch != "SAMPLE" and version.calendar_mode == CalendarMode.SYNTHETIC_SAMPLE:
        raise SyntheticCalendarIsolationError(
            f"Synthetic calendar adapter cannot be used for real exchange '{exch}'.",
            exchange=exch,
            version_seq=version.version_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
        )
    if exch != "SAMPLE" and version.calendar_mode != CalendarMode.VERIFIED_REGISTRY:
        raise CalendarCoverageError(
            f"Real exchange '{exch}' requires verified_registry calendar mode, "
            f"got '{version.calendar_mode.value}'.",
            exchange=exch,
            version_seq=version.version_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
        )

    if exch != "SAMPLE" and version_seq is not None and version.version_seq != version_seq:
        raise RegistryNoActiveVersionError(
            f"Calendar coverage summary version_seq={version.version_seq} does not match requested "
            f"version_seq={version_seq} for '{exch}'.",
            error_code="calendar_version_not_found",
            exchange=exch,
            version_seq=version_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
            details={
                "requested_version_seq": version_seq,
                "returned_version_seq": version.version_seq,
            },
        )

    raw_identity = calendar.get_version_identity(version_seq=version_seq)
    identity = _validate_version_identity_contract(
        raw_identity,
        role="get_version_identity()",
        exch=exch,
        requested_version_seq=version_seq,
    )
    if exch != "SAMPLE" and version_seq is not None and identity.version_seq != version_seq:
        raise RegistryNoActiveVersionError(
            f"Calendar version identity version_seq={identity.version_seq} does not match requested "
            f"version_seq={version_seq} for '{exch}'.",
            error_code="calendar_version_not_found",
            exchange=exch,
            version_seq=version_seq,
            version_tag=identity.version_tag,
            calendar_mode=identity.calendar_mode,
            details={
                "requested_version_seq": version_seq,
                "returned_version_seq": identity.version_seq,
            },
        )
    if identity != version:
        raise CalendarCoverageError(
            f"Calendar get_version_identity() ({identity.version_seq}/{identity.version_tag}) disagrees with "
            f"get_coverage_summary() ({version.version_seq}/{version.version_tag}) for '{exch}'.",
            exchange=exch,
            version_seq=version.version_seq if version.version_seq is not None else version_seq,
            version_tag=version.version_tag,
            calendar_mode=version.calendar_mode,
            details={
                "identity_version_seq": identity.version_seq,
                "identity_version_tag": identity.version_tag,
                "summary_version_seq": version.version_seq,
                "summary_version_tag": version.version_tag,
            },
        )
    return summary


def missing_exchange_sessions(
    bar_times: list[str],
    *,
    exchange: str,
    timeframe: str = "1d",
    holidays: Iterable[date] | None = None,
    calendar: ExchangeCalendarPort | None = None,
    version_seq: int | None = None,
) -> list[str]:
    """Identify missing exchange trading sessions via ExchangeCalendarPort (fail-closed for NSE/BSE)."""
    exch = normalize_exchange_code(exchange)
    tf = timeframe.strip().lower()
    observed_dates = [normalize_market_datetime(ts).date() for ts in bar_times]
    if calendar is not None:
        summary = _validate_missing_sessions_calendar(
            calendar,
            exch=exch,
            raw_exchange=exchange,
            version_seq=version_seq,
        )
        if not observed_dates:
            if summary.max_verified_year is None:
                if not summary.yearly_coverage or all(
                    c.coverage_status == CoverageStatus.UNVERIFIED for c in summary.yearly_coverage
                ):
                    derived_status = CoverageStatus.UNVERIFIED
                else:
                    derived_status = CoverageStatus.PARTIAL
                raise CalendarCoverageError(
                    f"Exchange {exch} calendar has no complete verified coverage; "
                    f"refusing empty-input missing-session check (status='{derived_status.value}').",
                    exchange=exch,
                    version_seq=summary.version.version_seq,
                    version_tag=summary.version.version_tag,
                    coverage_status=derived_status,
                    calendar_mode=summary.version.calendar_mode,
                )
            return []
        if tf != "1d":
            for dt in sorted(set(observed_dates)):
                resolved = calendar.resolve_session(
                    exch,
                    dt,
                    version_seq=version_seq,
                    require_verified_windows=True,
                )
                resolved.assert_windows_verified()
                resolved.assert_complete_coverage()
            return []
        missing = calendar.missing_trading_sessions(
            exch,
            observed_dates,
            start_date=min(observed_dates),
            end_date=max(observed_dates),
            version_seq=version_seq,
        )
        return [d.isoformat() for d in missing]

    if exch == "SAMPLE":
        sample_cal = SyntheticSampleCalendarAdapter(closed_dates=holidays or ())
        sample_cal.get_coverage_summary("SAMPLE", version_seq=version_seq)
        if tf != "1d" or not observed_dates:
            return []
        missing = sample_cal.missing_trading_sessions(
            "SAMPLE",
            observed_dates,
            start_date=min(observed_dates),
            end_date=max(observed_dates),
        )
        return [d.isoformat() for d in missing]

    raise CalendarCoverageError(
        f"Real-exchange missing-session check for '{exch}' requires a verified ExchangeCalendarPort; "
        f"refusing static weekday or KNOWN_NSE_BSE_HOLIDAYS fallback.",
        exchange=exch,
        calendar_mode=CalendarMode.VERIFIED_REGISTRY,
    )


def to_utc_iso(bar_time: str) -> str:
    return parse_timestamp(bar_time).astimezone(timezone.utc).isoformat()
