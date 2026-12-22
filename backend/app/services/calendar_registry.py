"""Persistent versioned NSE/BSE exchange calendar registry service and immutable snapshot cache."""

from collections import OrderedDict
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time, timezone
import hashlib
import json
from pathlib import Path
from threading import RLock
from uuid import uuid4

from sqlalchemy import func, select, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.database.session import immediate_session_scope
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    CalendarMode,
    CalendarSnapshot,
    CalendarVersionIdentity,
    CoverageStatus,
    ExchangeCalendarPort,
    ExchangeCoverageMetadata,
    ExchangeSessionOverride as DomainExchangeSessionOverride,
    INDIAN_EQUITY_EXCHANGES,
    RegistryNoActiveVersionError,
    RegistryUnavailableError,
    SessionType,
    SessionWindow,
    SessionWindowType,
    SyntheticCalendarIsolationError,
    SyntheticSampleCalendarAdapter,
    VerificationStatus,
    VersionedExchangeCalendar,
    normalize_exchange_code,
)
from app.models.tables import (
    CalendarRegistryAuditLog,
    CalendarRegistryState,
    CalendarRegistryVersion,
    CalendarSessionOverride,
    CalendarSessionWindow,
    CalendarVersionOverride,
    ExchangeCalendarCoverage,
)

_UNSET = object()
_PG_CALENDAR_LOCK_KEY = 724047201


@dataclass(frozen=True)
class OverrideWindowInput:
    window_seq: int
    window_type: SessionWindowType | str
    open_time_ist: time | str
    close_time_ist: time | str
    session_site: str | None = None
    verification_status: VerificationStatus | str = VerificationStatus.VERIFIED
    notes: str = ""


@dataclass(frozen=True)
class SessionOverrideInput:
    exchange: str
    session_date: date
    session_type: SessionType | str
    is_open: bool
    verification_status: VerificationStatus | str = VerificationStatus.UNVERIFIED
    windows: Sequence[OverrideWindowInput] = ()
    circular_id: str | None = None
    source_url: str | None = None
    source_publication_date: date | None = None
    source_sha256: str | None = None
    evidence_notes: str = ""
    verified_by: str | None = None
    verified_at: datetime | None = None
    supersedes_override_id: str | None = None
    change_reason: str = ""


@dataclass(frozen=True)
class CoverageRecordInput:
    exchange: str
    year: int
    coverage_status: CoverageStatus | str
    coverage_start_date: date | None = None
    coverage_end_date: date | None = None
    annual_circular_id: str | None = None
    annual_source_url: str | None = None
    annual_source_sha256: str | None = None
    verified_by: str | None = None
    verified_at: datetime | None = None
    notes: str = ""


def _parse_ist_time_str(raw: time | str) -> tuple[time, str]:
    if isinstance(raw, time):
        t = raw.replace(tzinfo=None, microsecond=0)
        return t, t.strftime("%H:%M:%S")
    if not isinstance(raw, str) or not raw.strip():
        raise ValueError(f"Invalid IST time string: {raw!r}")
    cleaned = raw.strip()
    fmt = "%H:%M:%S" if len(cleaned) == 8 else "%H:%M"
    t = datetime.strptime(cleaned, fmt).time().replace(microsecond=0)
    return t, t.strftime("%H:%M:%S")


def _iso_utc_or_none(dt: datetime | None) -> str | None:
    if dt is None:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        return dt.replace(tzinfo=timezone.utc).isoformat()
    return dt.astimezone(timezone.utc).isoformat()


def _normalize_verified_at(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if dt.tzinfo is None or dt.utcoffset() is None:
        raise ValueError("verified_at must be timezone-aware")
    return dt.astimezone(timezone.utc)


def compute_calendar_manifest_sha256(
    *,
    coverage: Sequence[CoverageRecordInput | ExchangeCoverageMetadata | dict[str, object]],
    overrides: Sequence[SessionOverrideInput | DomainExchangeSessionOverride | dict[str, object]],
) -> str:
    """Compute canonical deterministic SHA-256 over coverage items, overrides, and windows."""
    cov_norm: list[dict[str, object]] = []
    for c in coverage:
        if isinstance(c, dict):
            sdate = c.get("coverage_start_date")
            edate = c.get("coverage_end_date")
            vat = c.get("verified_at")
            cov_norm.append(
                {
                    "exchange": str(c["exchange"]).upper(),
                    "year": int(c["year"]),
                    "coverage_status": str(c["coverage_status"]).lower(),
                    "coverage_start_date": (
                        sdate.isoformat() if isinstance(sdate, date) else (str(sdate) if sdate else None)
                    ),
                    "coverage_end_date": (
                        edate.isoformat() if isinstance(edate, date) else (str(edate) if edate else None)
                    ),
                    "annual_circular_id": c.get("annual_circular_id"),
                    "annual_source_url": c.get("annual_source_url"),
                    "annual_source_sha256": c.get("annual_source_sha256"),
                    "verified_by": c.get("verified_by"),
                    "verified_at": (
                        _iso_utc_or_none(vat) if isinstance(vat, datetime) else (str(vat) if vat else None)
                    ),
                }
            )
        else:
            cstatus = (
                c.coverage_status.value
                if isinstance(c.coverage_status, CoverageStatus)
                else str(c.coverage_status).lower()
            )
            cov_norm.append(
                {
                    "exchange": normalize_exchange_code(c.exchange),
                    "year": int(c.year),
                    "coverage_status": cstatus,
                    "coverage_start_date": (
                        c.coverage_start_date.isoformat() if c.coverage_start_date else None
                    ),
                    "coverage_end_date": (
                        c.coverage_end_date.isoformat() if c.coverage_end_date else None
                    ),
                    "annual_circular_id": c.annual_circular_id,
                    "annual_source_url": c.annual_source_url,
                    "annual_source_sha256": c.annual_source_sha256,
                    "verified_by": c.verified_by,
                    "verified_at": _iso_utc_or_none(c.verified_at),
                }
            )
    cov_norm.sort(key=lambda x: (str(x["exchange"]), int(x["year"])))

    ovr_norm: list[dict[str, object]] = []
    for o in overrides:
        if isinstance(o, dict):
            sdate = o["session_date"]
            pdate = o.get("source_publication_date")
            wins_norm = []
            for w in list(o.get("windows") or ()):
                wd = dict(w)
                _, open_s = _parse_ist_time_str(wd["open_time_ist"])
                _, close_s = _parse_ist_time_str(wd["close_time_ist"])
                wins_norm.append(
                    {
                        "window_seq": int(wd["window_seq"]),
                        "window_type": str(wd["window_type"]).lower(),
                        "open_time_ist": open_s,
                        "close_time_ist": close_s,
                        "session_site": wd.get("session_site"),
                        "verification_status": str(
                            wd.get("verification_status", o.get("verification_status", "verified"))
                        ).lower(),
                    }
                )
            wins_norm.sort(key=lambda w: int(w["window_seq"]))
            ovr_norm.append(
                {
                    "exchange": str(o["exchange"]).upper(),
                    "session_date": sdate.isoformat() if isinstance(sdate, date) else str(sdate),
                    "session_type": str(o["session_type"]).lower(),
                    "is_open": bool(o["is_open"]),
                    "verification_status": str(o["verification_status"]).lower(),
                    "circular_id": o.get("circular_id"),
                    "source_url": o.get("source_url"),
                    "source_publication_date": (
                        pdate.isoformat() if isinstance(pdate, date) else (str(pdate) if pdate else None)
                    ),
                    "source_sha256": o.get("source_sha256"),
                    "windows": wins_norm,
                }
            )
        else:
            stype = (
                o.session_type.value
                if isinstance(o.session_type, SessionType)
                else str(o.session_type).lower()
            )
            vstatus = (
                o.verification_status.value
                if isinstance(o.verification_status, VerificationStatus)
                else str(o.verification_status).lower()
            )
            wins_norm = []
            for w in o.windows:
                if isinstance(w, SessionWindow):
                    wtype = w.window_type.value
                    _, open_s = _parse_ist_time_str(w.open_time_ist)
                    _, close_s = _parse_ist_time_str(w.close_time_ist)
                    wsite = w.session_site
                    wvstatus = vstatus
                else:
                    wtype = (
                        w.window_type.value
                        if isinstance(w.window_type, SessionWindowType)
                        else str(w.window_type).lower()
                    )
                    _, open_s = _parse_ist_time_str(w.open_time_ist)
                    _, close_s = _parse_ist_time_str(w.close_time_ist)
                    wsite = w.session_site.strip().upper() if w.session_site else None
                    wvstatus = (
                        w.verification_status.value
                        if isinstance(w.verification_status, VerificationStatus)
                        else str(w.verification_status).lower()
                    )
                wins_norm.append(
                    {
                        "window_seq": int(w.window_seq),
                        "window_type": wtype,
                        "open_time_ist": open_s,
                        "close_time_ist": close_s,
                        "session_site": wsite,
                        "verification_status": wvstatus,
                    }
                )
            wins_norm.sort(key=lambda w: int(w["window_seq"]))
            ovr_norm.append(
                {
                    "exchange": normalize_exchange_code(o.exchange),
                    "session_date": o.session_date.isoformat(),
                    "session_type": stype,
                    "is_open": bool(o.is_open),
                    "verification_status": vstatus,
                    "circular_id": o.circular_id,
                    "source_url": o.source_url,
                    "source_publication_date": (
                        o.source_publication_date.isoformat()
                        if o.source_publication_date
                        else None
                    ),
                    "source_sha256": o.source_sha256,
                    "windows": wins_norm,
                }
            )
    ovr_norm.sort(key=lambda x: (str(x["exchange"]), str(x["session_date"])))

    canonical_payload = json.dumps(
        {"coverage": cov_norm, "overrides": ovr_norm},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()


def db_identity_key(bind_or_session: Engine | Connection | Session) -> str:
    """Compute a stable process-safe database identity key preventing cache cross-talk."""
    raw_bind = bind_or_session.get_bind() if isinstance(bind_or_session, Session) else bind_or_session
    engine = raw_bind.engine if isinstance(raw_bind, Connection) else raw_bind
    url = engine.url
    if url.drivername.startswith("sqlite"):
        db_name = (url.database or "").strip()
        if db_name in {"", ":memory:"} or db_name.startswith(":memory:"):
            return f"sqlite:memory:{id(engine)}"
        if db_name.startswith("file:"):
            return f"sqlite:{db_name}"
        return f"sqlite:{Path(db_name).resolve().as_posix()}"
    return url.render_as_string(hide_password=True)


class CalendarSnapshotCache:
    """Thread-safe bounded cache of immutable CalendarSnapshot objects keyed by (db_identity, version_seq)."""

    def __init__(self, maxsize: int = 32) -> None:
        if maxsize < 1:
            raise ValueError("CalendarSnapshotCache maxsize must be >= 1")
        self._maxsize = maxsize
        self._lock = RLock()
        self._items: OrderedDict[tuple[str, int], CalendarSnapshot] = OrderedDict()

    def get(self, db_identity: str, version_seq: int) -> CalendarSnapshot | None:
        key = (db_identity, version_seq)
        with self._lock:
            snap = self._items.get(key)
            if snap is not None:
                self._items.move_to_end(key)
            return snap

    def put(self, db_identity: str, version_seq: int, snapshot: CalendarSnapshot) -> None:
        key = (db_identity, version_seq)
        with self._lock:
            self._items[key] = snapshot
            self._items.move_to_end(key)
            while len(self._items) > self._maxsize:
                self._items.popitem(last=False)

    def invalidate(
        self,
        *,
        db_identity: str | None = None,
        version_seq: int | None = None,
    ) -> int:
        with self._lock:
            to_delete = [
                k
                for k in self._items
                if (db_identity is None or k[0] == db_identity)
                and (version_seq is None or k[1] == version_seq)
            ]
            for k in to_delete:
                del self._items[k]
            return len(to_delete)

    def size(self) -> int:
        with self._lock:
            return len(self._items)


DEFAULT_CALENDAR_SNAPSHOT_CACHE = CalendarSnapshotCache(maxsize=32)


def invalidate_calendar_cache(
    *,
    bind_or_session: Engine | Connection | Session | None = None,
    version_seq: int | None = None,
    cache: CalendarSnapshotCache = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
) -> int:
    db_id = db_identity_key(bind_or_session) if bind_or_session is not None else None
    return cache.invalidate(db_identity=db_id, version_seq=version_seq)


def _acquire_write_lock(session: Session) -> None:
    bind = session.get_bind()
    if getattr(bind.dialect, "name", "") == "postgresql":
        session.execute(text("SELECT pg_advisory_xact_lock(:key)"), {"key": _PG_CALENDAR_LOCK_KEY})
        session.execute(
            text("SELECT singleton_id FROM calendar_registry_state WHERE singleton_id = 1 FOR UPDATE")
        )


def _record_audit(
    session: Session,
    *,
    version_seq: int | None,
    actor: str,
    action: str,
    detail: str,
    payload: dict[str, object] | None = None,
) -> CalendarRegistryAuditLog:
    row = CalendarRegistryAuditLog(
        version_seq=version_seq,
        actor=actor.strip() or "system",
        action=action,
        detail=detail,
        payload_json=json.dumps(payload or {}, sort_keys=True, separators=(",", ":")),
    )
    session.add(row)
    return row


def _read_state_safe(session: Session) -> CalendarRegistryState | None:
    try:
        return session.get(CalendarRegistryState, 1)
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Calendar registry state lookup failed: {exc}",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        ) from exc


def get_calendar_registry_state(session: Session) -> CalendarRegistryState | None:
    """Return the active singleton state pointer safely (or None if not yet seeded)."""
    return _read_state_safe(session)


def get_active_calendar_version(session: Session) -> CalendarRegistryVersion:
    """Resolve the active CalendarRegistryVersion directly from the database (TTL=0, fail-closed)."""
    state = _read_state_safe(session)
    if state is None:
        raise RegistryNoActiveVersionError(
            "No active calendar registry version is configured in calendar_registry_state.",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    try:
        ver = session.get(CalendarRegistryVersion, state.active_version_seq)
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Calendar registry version lookup failed: {exc}",
            version_seq=state.active_version_seq,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        ) from exc
    if ver is None:
        raise RegistryNoActiveVersionError(
            f"Active calendar version_seq={state.active_version_seq} is missing from calendar_registry_versions.",
            version_seq=state.active_version_seq,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    return ver


def get_calendar_version(session: Session, version_seq: int) -> CalendarRegistryVersion:
    try:
        ver = session.get(CalendarRegistryVersion, version_seq)
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Calendar registry lookup failed for version_seq={version_seq}: {exc}",
            version_seq=version_seq,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        ) from exc
    if ver is None:
        raise RegistryNoActiveVersionError(
            f"Requested calendar version_seq={version_seq} does not exist.",
            error_code="calendar_version_not_found",
            version_seq=version_seq,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    return ver


def list_calendar_versions(
    session: Session,
    *,
    limit: int = 50,
) -> list[CalendarRegistryVersion]:
    try:
        return list(
            session.scalars(
                select(CalendarRegistryVersion)
                .order_by(CalendarRegistryVersion.version_seq.desc())
                .limit(limit)
            ).all()
        )
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Failed to list calendar versions: {exc}",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        ) from exc


def get_calendar_coverage(
    session: Session,
    *,
    version_seq: int | None = None,
    exchange: str | None = None,
) -> list[ExchangeCalendarCoverage]:
    target_ver = (
        get_active_calendar_version(session)
        if version_seq is None
        else get_calendar_version(session, version_seq)
    )
    stmt = select(ExchangeCalendarCoverage).where(
        ExchangeCalendarCoverage.version_seq == target_ver.version_seq
    )
    if exchange is not None:
        stmt = stmt.where(ExchangeCalendarCoverage.exchange == normalize_exchange_code(exchange))
    stmt = stmt.order_by(ExchangeCalendarCoverage.exchange.asc(), ExchangeCalendarCoverage.year.asc())
    try:
        return list(session.scalars(stmt).all())
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Failed to load exchange calendar coverage: {exc}",
            version_seq=target_ver.version_seq,
            version_tag=target_ver.version_tag,
        ) from exc


def list_calendar_audit_logs(
    session: Session,
    *,
    version_seq: int | None = None,
    limit: int = 100,
) -> list[CalendarRegistryAuditLog]:
    stmt = select(CalendarRegistryAuditLog)
    if version_seq is not None:
        stmt = stmt.where(CalendarRegistryAuditLog.version_seq == version_seq)
    stmt = stmt.order_by(CalendarRegistryAuditLog.created_at.desc()).limit(limit)
    try:
        return list(session.scalars(stmt).all())
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Failed to read calendar registry audit logs: {exc}",
            version_seq=version_seq,
        ) from exc


def load_calendar_snapshot(
    session: Session,
    *,
    version_seq: int | None = None,
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
    verify_manifest: bool = True,
) -> CalendarSnapshot:
    """Resolve active or historical CalendarSnapshot cleanly with TTL=0 active-version checks."""
    ver = (
        get_active_calendar_version(session)
        if version_seq is None
        else get_calendar_version(session, version_seq)
    )
    db_id = db_identity_key(session)
    if cache is not None:
        cached = cache.get(db_id, ver.version_seq)
        if cached is not None:
            return cached

    try:
        cov_rows = list(
            session.scalars(
                select(ExchangeCalendarCoverage)
                .where(ExchangeCalendarCoverage.version_seq == ver.version_seq)
                .order_by(
                    ExchangeCalendarCoverage.exchange.asc(),
                    ExchangeCalendarCoverage.year.asc(),
                )
            ).all()
        )
        ovr_rows = list(
            session.execute(
                select(CalendarVersionOverride, CalendarSessionOverride)
                .join(
                    CalendarSessionOverride,
                    CalendarVersionOverride.override_id == CalendarSessionOverride.id,
                )
                .where(CalendarVersionOverride.version_seq == ver.version_seq)
                .order_by(
                    CalendarSessionOverride.exchange.asc(),
                    CalendarSessionOverride.session_date.asc(),
                )
            ).all()
        )
        override_ids = [ovr.id for _link, ovr in ovr_rows]
        windows_by_override: dict[str, list[CalendarSessionWindow]] = {}
        if override_ids:
            win_rows = list(
                session.scalars(
                    select(CalendarSessionWindow)
                    .where(CalendarSessionWindow.override_id.in_(override_ids))
                    .order_by(
                        CalendarSessionWindow.override_id.asc(),
                        CalendarSessionWindow.window_seq.asc(),
                    )
                ).all()
            )
            for win in win_rows:
                windows_by_override.setdefault(win.override_id, []).append(win)
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Failed to materialize calendar snapshot version_seq={ver.version_seq}: {exc}",
            version_seq=ver.version_seq,
            version_tag=ver.version_tag,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        ) from exc

    coverage_by_exchange: dict[str, list[ExchangeCoverageMetadata]] = {}
    all_cov_meta: list[ExchangeCoverageMetadata] = []
    for row in cov_rows:
        meta = ExchangeCoverageMetadata(
            exchange=row.exchange,
            year=row.year,
            coverage_status=CoverageStatus(row.coverage_status),
            coverage_start_date=row.coverage_start_date,
            coverage_end_date=row.coverage_end_date,
            annual_circular_id=row.annual_circular_id,
            annual_source_url=row.annual_source_url,
            annual_source_sha256=row.annual_source_sha256,
            verified_by=row.verified_by,
            verified_at=row.verified_at,
            notes=row.notes,
        )
        coverage_by_exchange.setdefault(meta.exchange, []).append(meta)
        all_cov_meta.append(meta)

    overrides_map: dict[tuple[str, date], DomainExchangeSessionOverride] = {}
    all_ovr_domain: list[DomainExchangeSessionOverride] = []
    for link, ovr in ovr_rows:
        win_models = windows_by_override.get(ovr.id, [])
        domain_windows = tuple(
            SessionWindow(
                window_seq=w.window_seq,
                window_type=SessionWindowType(w.window_type),
                open_time_ist=_parse_ist_time_str(w.open_time_ist)[0],
                close_time_ist=_parse_ist_time_str(w.close_time_ist)[0],
                session_site=w.session_site,
                notes=w.notes,
            )
            for w in win_models
        )
        domain_ovr = DomainExchangeSessionOverride(
            override_id=ovr.id,
            exchange=ovr.exchange,
            session_date=ovr.session_date,
            session_type=SessionType(ovr.session_type),
            is_open=bool(ovr.is_open),
            windows=domain_windows,
            verification_status=VerificationStatus(ovr.verification_status),
            circular_id=ovr.circular_id,
            source_url=ovr.source_url,
            source_publication_date=ovr.source_publication_date,
            source_sha256=ovr.source_sha256,
            supersedes_override_id=link.supersedes_override_id,
            notes=ovr.evidence_notes,
        )
        overrides_map[(domain_ovr.exchange, domain_ovr.session_date)] = domain_ovr
        all_ovr_domain.append(domain_ovr)

    if verify_manifest:
        computed = compute_calendar_manifest_sha256(
            coverage=all_cov_meta,
            overrides=all_ovr_domain,
        )
        if computed != ver.manifest_sha256:
            raise CalendarDomainError(
                f"Calendar version_seq={ver.version_seq} manifest SHA-256 mismatch: "
                f"expected {ver.manifest_sha256}, computed {computed}.",
                error_code="calendar_manifest_mismatch",
                version_seq=ver.version_seq,
                version_tag=ver.version_tag,
                calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            )

    snapshot = CalendarSnapshot(
        version=CalendarVersionIdentity(
            version_seq=ver.version_seq,
            version_tag=ver.version_tag,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            manifest_sha256=ver.manifest_sha256,
        ),
        coverage_by_exchange={k: tuple(v) for k, v in coverage_by_exchange.items()},
        overrides=overrides_map,
    )
    if cache is not None:
        cache.put(db_id, ver.version_seq, snapshot)
    return snapshot


def load_versioned_exchange_calendar(
    session: Session,
    *,
    version_seq: int | None = None,
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
    verify_manifest: bool = True,
) -> VersionedExchangeCalendar:
    """Return a fail-closed VersionedExchangeCalendar anchored to DB state."""
    snapshot = load_calendar_snapshot(
        session,
        version_seq=version_seq,
        cache=cache,
        verify_manifest=verify_manifest,
    )
    seq = snapshot.version.version_seq
    assert seq is not None
    return VersionedExchangeCalendar(snapshots={seq: snapshot}, active_version_seq=seq)


@dataclass(frozen=True)
class PinnedExchangeCalendar:
    """Single-version pinned calendar port and provenance metadata for one exchange context."""

    exchange: str
    calendar: ExchangeCalendarPort
    version_seq: int | None
    version_tag: str | None
    calendar_mode: str

    def provenance_kwargs(self) -> dict[str, object]:
        return {
            "calendar_version_seq": self.version_seq,
            "calendar_version_tag": self.version_tag,
            "calendar_mode": self.calendar_mode,
        }


def normalize_calendar_provenance(
    *,
    calendar_version_seq: int | None = None,
    calendar_version_tag: str | None = None,
    calendar_mode: str = CalendarMode.LEGACY_PRE_0007.value,
) -> tuple[int | None, str | None, str]:
    """Validate and normalize DB provenance fields without fabricating verified history."""
    mode = CalendarMode(calendar_mode.strip() if isinstance(calendar_mode, str) else calendar_mode)
    tag = calendar_version_tag.strip() if calendar_version_tag else None
    if mode == CalendarMode.VERIFIED_REGISTRY:
        if calendar_version_seq is None or not tag:
            raise ValueError(
                "verified_registry provenance requires both calendar_version_seq and calendar_version_tag"
            )
        return calendar_version_seq, tag, mode.value
    if mode == CalendarMode.SYNTHETIC_SAMPLE:
        return None, tag or "synthetic-sample-v1", mode.value
    return None, None, CalendarMode.LEGACY_PRE_0007.value


def resolve_exchange_calendar(
    session: Session | None,
    *,
    exchange: str,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
    verify_manifest: bool = True,
) -> PinnedExchangeCalendar:
    """Resolve and pin an isolated SAMPLE or fail-closed NSE/BSE calendar binding."""
    exch = normalize_exchange_code(exchange)
    if exch == "SAMPLE":
        if calendar_version_seq is not None:
            raise SyntheticCalendarIsolationError(
                f"Synthetic SAMPLE operations cannot resolve real registry version_seq={calendar_version_seq}.",
                exchange="SAMPLE",
                version_seq=calendar_version_seq,
                calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
            )
        if calendar_port is not None:
            if not isinstance(calendar_port, SyntheticSampleCalendarAdapter):
                raise SyntheticCalendarIsolationError(
                    "Real exchange calendar adapter cannot be injected into SAMPLE operations.",
                    exchange="SAMPLE",
                    calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
                )
            port: ExchangeCalendarPort = calendar_port
        else:
            port = SyntheticSampleCalendarAdapter()
        ident = port.get_version_identity()
        return PinnedExchangeCalendar(
            exchange="SAMPLE",
            calendar=port,
            version_seq=None,
            version_tag=ident.version_tag,
            calendar_mode=CalendarMode.SYNTHETIC_SAMPLE.value,
        )

    assert exch in INDIAN_EQUITY_EXCHANGES
    if calendar_port is not None:
        if isinstance(calendar_port, SyntheticSampleCalendarAdapter):
            raise SyntheticCalendarIsolationError(
                f"SyntheticSampleCalendarAdapter cannot be used for real exchange '{exch}'.",
                exchange=exch,
                calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
            )
        ident = calendar_port.get_version_identity(version_seq=calendar_version_seq)
        if ident.calendar_mode == CalendarMode.SYNTHETIC_SAMPLE:
            raise SyntheticCalendarIsolationError(
                f"Synthetic calendar version cannot be used for real exchange '{exch}'.",
                exchange=exch,
                calendar_mode=ident.calendar_mode,
            )
        if ident.version_seq is None or not ident.version_tag:
            raise RegistryNoActiveVersionError(
                f"Injected calendar port for '{exch}' lacks verified version identity.",
                exchange=exch,
                calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            )
        return PinnedExchangeCalendar(
            exchange=exch,
            calendar=calendar_port,
            version_seq=ident.version_seq,
            version_tag=ident.version_tag,
            calendar_mode=ident.calendar_mode.value,
        )

    if session is None:
        raise RegistryUnavailableError(
            f"Database session is required to resolve verified exchange calendar for '{exch}'.",
            exchange=exch,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    loaded = load_versioned_exchange_calendar(
        session,
        version_seq=calendar_version_seq,
        cache=cache,
        verify_manifest=verify_manifest,
    )
    ident = loaded.get_version_identity()
    return PinnedExchangeCalendar(
        exchange=exch,
        calendar=loaded,
        version_seq=ident.version_seq,
        version_tag=ident.version_tag,
        calendar_mode=ident.calendar_mode.value,
    )


def resolve_pinned_real_calendar(
    session: Session | None,
    *,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
    verify_manifest: bool = True,
) -> PinnedExchangeCalendar:
    """Resolve one snapshot-pinned VersionedExchangeCalendar covering multi-exchange NSE/BSE runs."""
    binding = resolve_exchange_calendar(
        session,
        exchange="NSE",
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
        cache=cache,
        verify_manifest=verify_manifest,
    )
    return PinnedExchangeCalendar(
        exchange="NSE_BSE",
        calendar=binding.calendar,
        version_seq=binding.version_seq,
        version_tag=binding.version_tag,
        calendar_mode=binding.calendar_mode,
    )


def validate_requested_calendar_version_seq(
    session: Session | None,
    version_seq: int | None,
) -> CalendarRegistryVersion | None:
    """Validate an explicitly requested registry version_seq exists (404 via calendar_version_not_found)."""
    if version_seq is None:
        return None
    if session is None:
        raise RegistryUnavailableError(
            f"Database session is required to resolve requested calendar version_seq={version_seq}.",
            version_seq=version_seq,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    return get_calendar_version(session, version_seq)


def get_active_calendar_version_seq_safe(session: Session | None) -> int | None:
    """Return active version_seq if configured and readable, else None (never raises)."""
    if session is None:
        return None
    try:
        state = get_calendar_registry_state(session)
    except RegistryUnavailableError:
        return None
    return int(state.active_version_seq) if state is not None else None


def resolve_calendar_active_metadata(
    session: Session | None,
    *,
    version_seq: int | None,
    version_tag: str | None,
    calendar_mode: str | CalendarMode,
    include_warning: bool = True,
    active_version_seq: int | None | object = _UNSET,
) -> tuple[bool | None, str | None]:
    """Compare a resolved calendar version dynamically against active registry state.

    Returns (is_active_calendar, candidate_warning). Synthetic SAMPLE, legacy pre-0007,
    and missing/unavailable registry states return (None, None).
    """
    mode_val = calendar_mode.value if isinstance(calendar_mode, CalendarMode) else str(calendar_mode)
    if mode_val != CalendarMode.VERIFIED_REGISTRY.value or version_seq is None:
        return None, None
    if active_version_seq is _UNSET:
        active_seq = get_active_calendar_version_seq_safe(session)
    else:
        active_seq = int(active_version_seq) if active_version_seq is not None else None
    if active_seq is None:
        return None, None
    if int(version_seq) == active_seq:
        return True, None
    if not include_warning or session is None:
        return False, None

    active_ver: CalendarRegistryVersion | None = None
    try:
        active_ver = session.get(CalendarRegistryVersion, active_seq)
    except (SQLAlchemyError, OSError):
        active_ver = None
    active_tag = active_ver.version_tag if active_ver is not None else "unknown"
    cand_tag = version_tag or "unknown"
    warning = (
        f"Candidate calendar version_seq={version_seq} ({cand_tag}) evaluated instead of "
        f"active version_seq={active_seq} ({active_tag}); "
        "candidate calendars are not promoted for runtime paper trading."
    )
    return False, warning


def _validate_and_prepare_domain_records(
    *,
    coverage_records: Sequence[CoverageRecordInput],
    overrides: Sequence[SessionOverrideInput],
) -> tuple[
    dict[str, tuple[ExchangeCoverageMetadata, ...]],
    dict[tuple[str, date], tuple[DomainExchangeSessionOverride, SessionOverrideInput]],
    str,
]:
    cov_by_exch: dict[str, list[ExchangeCoverageMetadata]] = {}
    cov_list: list[ExchangeCoverageMetadata] = []
    seen_cov_keys: set[tuple[str, int]] = set()
    for item in coverage_records:
        meta = ExchangeCoverageMetadata(
            exchange=item.exchange,
            year=item.year,
            coverage_status=CoverageStatus(item.coverage_status),
            coverage_start_date=item.coverage_start_date,
            coverage_end_date=item.coverage_end_date,
            annual_circular_id=item.annual_circular_id,
            annual_source_url=item.annual_source_url,
            annual_source_sha256=item.annual_source_sha256,
            verified_by=item.verified_by,
            verified_at=_normalize_verified_at(item.verified_at),
            notes=item.notes,
        )
        ckey = (meta.exchange, meta.year)
        if ckey in seen_cov_keys:
            raise ValueError(f"Duplicate coverage record for {meta.exchange} {meta.year}")
        seen_cov_keys.add(ckey)
        cov_by_exch.setdefault(meta.exchange, []).append(meta)
        cov_list.append(meta)

    ovr_map: dict[tuple[str, date], DomainExchangeSessionOverride] = {}
    ovr_with_raw: dict[tuple[str, date], tuple[DomainExchangeSessionOverride, SessionOverrideInput]] = {}
    for ovr_in in overrides:
        oid = str(uuid4())
        wins = tuple(
            SessionWindow(
                window_seq=w.window_seq,
                window_type=SessionWindowType(w.window_type),
                open_time_ist=_parse_ist_time_str(w.open_time_ist)[0],
                close_time_ist=_parse_ist_time_str(w.close_time_ist)[0],
                session_site=w.session_site,
                notes=w.notes,
            )
            for w in ovr_in.windows
        )
        domain_ovr = DomainExchangeSessionOverride(
            override_id=oid,
            exchange=ovr_in.exchange,
            session_date=ovr_in.session_date,
            session_type=SessionType(ovr_in.session_type),
            is_open=ovr_in.is_open,
            windows=wins,
            verification_status=VerificationStatus(ovr_in.verification_status),
            circular_id=ovr_in.circular_id,
            source_url=ovr_in.source_url,
            source_publication_date=ovr_in.source_publication_date,
            source_sha256=ovr_in.source_sha256,
            supersedes_override_id=ovr_in.supersedes_override_id,
            notes=ovr_in.evidence_notes,
        )
        okey = (domain_ovr.exchange, domain_ovr.session_date)
        if okey in ovr_map:
            raise ValueError(
                f"Duplicate override for {domain_ovr.exchange} on {domain_ovr.session_date.isoformat()}"
            )
        ovr_map[okey] = domain_ovr
        ovr_with_raw[okey] = (domain_ovr, ovr_in)

    manifest_sha256 = compute_calendar_manifest_sha256(
        coverage=cov_list,
        overrides=list(ovr_map.values()),
    )
    CalendarSnapshot(
        version=CalendarVersionIdentity(
            version_seq=1,
            version_tag="validation-probe",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            manifest_sha256=manifest_sha256,
        ),
        coverage_by_exchange={k: tuple(v) for k, v in cov_by_exch.items()},
        overrides=ovr_map,
    )
    return (
        {k: tuple(v) for k, v in cov_by_exch.items()},
        ovr_with_raw,
        manifest_sha256,
    )


def _check_expected_active_and_tag(
    session: Session,
    *,
    clean_tag: str,
    expected_active_version_seq: object,
) -> tuple[CalendarRegistryState | None, int | None]:
    state_row = session.get(CalendarRegistryState, 1)
    current_active_seq = state_row.active_version_seq if state_row is not None else None
    if expected_active_version_seq is not _UNSET and current_active_seq != expected_active_version_seq:
        raise CalendarConcurrencyError(
            f"Active version changed concurrently: expected {expected_active_version_seq}, "
            f"found {current_active_seq}.",
            expected_version_seq=(
                expected_active_version_seq if isinstance(expected_active_version_seq, int) else None
            ),
            actual_version_seq=current_active_seq,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    existing_tag = session.scalar(
        select(CalendarRegistryVersion).where(CalendarRegistryVersion.version_tag == clean_tag)
    )
    if existing_tag is not None:
        raise CalendarConcurrencyError(
            f"Calendar version_tag '{clean_tag}' already exists.",
            expected_version_seq=current_active_seq,
            actual_version_seq=existing_tag.version_seq,
            version_tag=clean_tag,
        )
    return state_row, current_active_seq


def _assert_version_activatable(
    *,
    cov_by_exch: dict[str, tuple[ExchangeCoverageMetadata, ...]],
    overrides: Sequence[DomainExchangeSessionOverride],
    version_seq: int | None = None,
    version_tag: str | None = None,
    allow_unverified_rollback: bool = False,
) -> None:
    """Block activating any version with unverified/partial calendars or unverified windows."""
    if allow_unverified_rollback:
        return
    all_cov = [c for items in cov_by_exch.values() for c in items]
    if not all_cov:
        raise CalendarCoverageError(
            "Cannot activate a calendar version with no exchange coverage records.",
            version_seq=version_seq,
            version_tag=version_tag,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    non_complete = [c for c in all_cov if c.coverage_status != CoverageStatus.COMPLETE]
    if non_complete:
        first = non_complete[0]
        raise CalendarCoverageError(
            f"Cannot activate calendar version with incomplete/unverified coverage: "
            f"{first.exchange} {first.year} has status='{first.coverage_status.value}'.",
            exchange=first.exchange,
            year=first.year,
            coverage_status=first.coverage_status,
            version_seq=version_seq,
            version_tag=version_tag,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
            details={
                "non_complete": [f"{c.exchange}:{c.year}:{c.coverage_status.value}" for c in non_complete],
            },
        )
    unver_ovr = [
        o
        for o in overrides
        if o.session_type == SessionType.UNVERIFIED_WINDOW
        or o.verification_status != VerificationStatus.VERIFIED
    ]
    if unver_ovr:
        first_o = unver_ovr[0]
        raise CalendarCoverageError(
            f"Cannot activate calendar version containing unverified session override on "
            f"{first_o.exchange} {first_o.session_date.isoformat()}.",
            exchange=first_o.exchange,
            session_date=first_o.session_date,
            version_seq=version_seq,
            version_tag=version_tag,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )


def _insert_coverage_rows(
    session: Session,
    *,
    version_seq: int,
    cov_by_exch: dict[str, tuple[ExchangeCoverageMetadata, ...]],
    now: datetime,
) -> None:
    for exch, items in sorted(cov_by_exch.items()):
        for cov in items:
            session.add(
                ExchangeCalendarCoverage(
                    version_seq=version_seq,
                    exchange=exch,
                    year=cov.year,
                    coverage_status=cov.coverage_status.value,
                    coverage_start_date=cov.coverage_start_date,
                    coverage_end_date=cov.coverage_end_date,
                    annual_circular_id=cov.annual_circular_id,
                    annual_source_url=cov.annual_source_url,
                    annual_source_sha256=cov.annual_source_sha256,
                    verified_by=cov.verified_by,
                    verified_at=cov.verified_at,
                    notes=cov.notes,
                    created_at=now,
                )
            )


def _insert_override_and_windows(
    session: Session,
    *,
    version_seq: int,
    dom_ovr: DomainExchangeSessionOverride,
    raw_ovr: SessionOverrideInput,
    created_by: str,
    now: datetime,
) -> None:
    session.add(
        CalendarSessionOverride(
            id=dom_ovr.override_id,
            introduced_in_version_seq=version_seq,
            exchange=dom_ovr.exchange,
            session_date=dom_ovr.session_date,
            session_type=dom_ovr.session_type.value,
            is_open=1 if dom_ovr.is_open else 0,
            verification_status=dom_ovr.verification_status.value,
            circular_id=dom_ovr.circular_id,
            source_url=dom_ovr.source_url,
            source_publication_date=dom_ovr.source_publication_date,
            source_sha256=dom_ovr.source_sha256,
            evidence_notes=dom_ovr.notes,
            verified_by=raw_ovr.verified_by,
            verified_at=_normalize_verified_at(raw_ovr.verified_at),
            created_by=created_by.strip() or "operator",
            created_at=now,
        )
    )
    session.flush()
    for w_dom, w_raw in zip(dom_ovr.windows, raw_ovr.windows):
        _, open_str = _parse_ist_time_str(w_dom.open_time_ist)
        _, close_str = _parse_ist_time_str(w_dom.close_time_ist)
        w_ver = (
            w_raw.verification_status.value
            if isinstance(w_raw.verification_status, VerificationStatus)
            else str(w_raw.verification_status).lower()
        )
        session.add(
            CalendarSessionWindow(
                override_id=dom_ovr.override_id,
                introduced_in_version_seq=version_seq,
                exchange=dom_ovr.exchange,
                session_date=dom_ovr.session_date,
                window_seq=w_dom.window_seq,
                window_type=w_dom.window_type.value,
                open_time_ist=open_str,
                close_time_ist=close_str,
                session_site=w_dom.session_site,
                verification_status=w_ver,
                notes=w_dom.notes,
                created_at=now,
            )
        )
    session.add(
        CalendarVersionOverride(
            version_seq=version_seq,
            override_id=dom_ovr.override_id,
            exchange=dom_ovr.exchange,
            session_date=dom_ovr.session_date,
            supersedes_override_id=raw_ovr.supersedes_override_id,
            change_reason=raw_ovr.change_reason,
            created_at=now,
        )
    )


def _upsert_active_state(
    session: Session,
    *,
    state_row: CalendarRegistryState | None,
    current_active_seq: int | None,
    target_seq: int,
    clean_tag: str,
    actor: str,
    reason: str,
    now: datetime,
    is_rollback: bool = False,
) -> CalendarRegistryState:
    actor_clean = actor.strip() or "operator"
    reason_clean = reason.strip() or f"Activated calendar version {target_seq} ({clean_tag})"
    if state_row is None:
        state_row = CalendarRegistryState(
            singleton_id=1,
            active_version_seq=target_seq,
            activated_by=actor_clean,
            activated_at=now,
            activation_reason=reason_clean,
        )
        session.add(state_row)
    else:
        state_row.active_version_seq = target_seq
        state_row.activated_by = actor_clean
        state_row.activated_at = now
        state_row.activation_reason = reason_clean

    _record_audit(
        session,
        version_seq=target_seq,
        actor=actor_clean,
        action="version_rollback" if is_rollback else "version_activated",
        detail=(
            f"{'Rolled back' if is_rollback else 'Activated'} calendar registry "
            f"from version {current_active_seq} to {target_seq} ({clean_tag})."
        ),
        payload={
            "previous_version_seq": current_active_seq,
            "active_version_seq": target_seq,
            "version_tag": clean_tag,
            "reason": reason_clean,
        },
    )
    return state_row


def create_calendar_version(
    session_factory: sessionmaker[Session],
    *,
    version_tag: str,
    coverage_records: Sequence[CoverageRecordInput],
    overrides: Sequence[SessionOverrideInput] = (),
    parent_version_seq: int | None = None,
    expected_active_version_seq: object = _UNSET,
    expected_manifest_sha256: str | None = None,
    activate: bool = True,
    created_by: str = "operator",
    notes: str = "",
    source_summary: str = "",
    audit_payload_extra: dict[str, object] | None = None,
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
) -> CalendarRegistryVersion:
    """Atomically create a new immutable registry version (and optionally activate it)."""
    clean_tag = (version_tag or "").strip()
    if not clean_tag:
        raise ValueError("version_tag must be a non-empty string")

    cov_by_exch, ovr_with_raw, manifest_sha256 = _validate_and_prepare_domain_records(
        coverage_records=coverage_records,
        overrides=overrides,
    )
    if expected_manifest_sha256 is not None and expected_manifest_sha256.strip() != manifest_sha256:
        raise ValueError(
            f"Manifest SHA-256 mismatch: expected {expected_manifest_sha256}, got {manifest_sha256}"
        )
    if activate:
        _assert_version_activatable(
            cov_by_exch=cov_by_exch,
            overrides=[d for d, _ in ovr_with_raw.values()],
            version_tag=clean_tag,
        )

    try:
        with immediate_session_scope(session_factory) as session:
            _acquire_write_lock(session)
            state_row, current_active_seq = _check_expected_active_and_tag(
                session,
                clean_tag=clean_tag,
                expected_active_version_seq=expected_active_version_seq,
            )
            max_seq = session.scalar(select(func.max(CalendarRegistryVersion.version_seq))) or 0
            next_seq = int(max_seq) + 1
            resolved_parent = parent_version_seq if parent_version_seq is not None else current_active_seq
            if resolved_parent is not None and resolved_parent >= next_seq:
                raise ValueError("parent_version_seq must precede next version_seq")

            now = datetime.now(timezone.utc)
            ver_row = CalendarRegistryVersion(
                version_seq=next_seq,
                version_tag=clean_tag,
                manifest_sha256=manifest_sha256,
                parent_version_seq=resolved_parent,
                rollback_of_version_seq=None,
                notes=notes,
                created_by=created_by.strip() or "operator",
                source_summary=source_summary[:256],
                created_at=now,
            )
            session.add(ver_row)
            session.flush()

            _insert_coverage_rows(session, version_seq=next_seq, cov_by_exch=cov_by_exch, now=now)
            for key in sorted(ovr_with_raw.keys()):
                dom_ovr, raw_ovr = ovr_with_raw[key]
                _insert_override_and_windows(
                    session,
                    version_seq=next_seq,
                    dom_ovr=dom_ovr,
                    raw_ovr=raw_ovr,
                    created_by=created_by,
                    now=now,
                )

            payload_data: dict[str, object] = {
                "version_seq": next_seq,
                "version_tag": clean_tag,
                "manifest_sha256": manifest_sha256,
                "coverage_count": sum(len(v) for v in cov_by_exch.values()),
                "override_count": len(ovr_with_raw),
            }
            if audit_payload_extra:
                payload_data.update(audit_payload_extra)
            _record_audit(
                session,
                version_seq=next_seq,
                actor=created_by,
                action="version_created",
                detail=f"Created immutable calendar version {next_seq} ({clean_tag}).",
                payload=payload_data,
            )
            if activate:
                _upsert_active_state(
                    session,
                    state_row=state_row,
                    current_active_seq=current_active_seq,
                    target_seq=next_seq,
                    clean_tag=clean_tag,
                    actor=created_by,
                    reason=notes or f"Activated newly created version {clean_tag}",
                    now=now,
                )
            if cache is not None:
                cache.invalidate(db_identity=db_identity_key(session), version_seq=next_seq)
            return ver_row
    except CalendarDomainError:
        raise
    except IntegrityError as exc:
        raise CalendarConcurrencyError(
            f"Concurrent modification or constraint conflict creating calendar version '{clean_tag}': {exc}",
            version_tag=clean_tag,
        ) from exc
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Database failure while creating calendar version '{clean_tag}': {exc}",
            version_tag=clean_tag,
        ) from exc


def publish_calendar_correction_version(
    session_factory: sessionmaker[Session],
    *,
    version_tag: str,
    base_version_seq: int | None = None,
    coverage_updates: Sequence[CoverageRecordInput] = (),
    override_replacements: Sequence[SessionOverrideInput] = (),
    expected_active_version_seq: object = _UNSET,
    activate: bool = True,
    created_by: str = "operator",
    notes: str = "",
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
) -> CalendarRegistryVersion:
    """Atomically create a new version cloning a base snapshot while recording override supersessions."""
    clean_tag = (version_tag or "").strip()
    if not clean_tag:
        raise ValueError("version_tag must be a non-empty string")
    replacement_map = {
        (normalize_exchange_code(r.exchange), r.session_date): r for r in override_replacements
    }

    try:
        with immediate_session_scope(session_factory) as session:
            _acquire_write_lock(session)
            state_row, current_active_seq = _check_expected_active_and_tag(
                session,
                clean_tag=clean_tag,
                expected_active_version_seq=expected_active_version_seq,
            )
            base_snap = load_calendar_snapshot(session, version_seq=base_version_seq, cache=None)
            base_seq = base_snap.version.version_seq
            assert base_seq is not None

            base_cov: dict[tuple[str, int], CoverageRecordInput] = {
                (exch, c.year): CoverageRecordInput(
                    exchange=c.exchange,
                    year=c.year,
                    coverage_status=c.coverage_status,
                    coverage_start_date=c.coverage_start_date,
                    coverage_end_date=c.coverage_end_date,
                    annual_circular_id=c.annual_circular_id,
                    annual_source_url=c.annual_source_url,
                    annual_source_sha256=c.annual_source_sha256,
                    verified_by=c.verified_by,
                    verified_at=c.verified_at,
                    notes=c.notes,
                )
                for exch, items in base_snap.coverage_by_exchange.items()
                for c in items
            }
            for upd in coverage_updates:
                base_cov[(normalize_exchange_code(upd.exchange), upd.year)] = upd

            existing_ovr_rows = {
                (ovr.exchange, ovr.session_date): ovr
                for _link, ovr in session.execute(
                    select(CalendarVersionOverride, CalendarSessionOverride)
                    .join(
                        CalendarSessionOverride,
                        CalendarVersionOverride.override_id == CalendarSessionOverride.id,
                    )
                    .where(CalendarVersionOverride.version_seq == base_seq)
                ).all()
            }
            wins_by_id: dict[str, list[OverrideWindowInput]] = {}
            if existing_ovr_rows:
                win_rows_all = list(
                    session.scalars(
                        select(CalendarSessionWindow)
                        .where(
                            CalendarSessionWindow.override_id.in_(
                                [o.id for o in existing_ovr_rows.values()]
                            )
                        )
                        .order_by(CalendarSessionWindow.window_seq.asc())
                    ).all()
                )
                for w in win_rows_all:
                    wins_by_id.setdefault(w.override_id, []).append(
                        OverrideWindowInput(
                            window_seq=w.window_seq,
                            window_type=w.window_type,
                            open_time_ist=w.open_time_ist,
                            close_time_ist=w.close_time_ist,
                            session_site=w.session_site,
                            verification_status=w.verification_status,
                            notes=w.notes,
                        )
                    )

            merged_overrides: dict[tuple[str, date], SessionOverrideInput] = {}
            reused_links: dict[tuple[str, date], CalendarSessionOverride] = {}
            for key, prev_row in existing_ovr_rows.items():
                if key in replacement_map:
                    repl = replacement_map[key]
                    merged_overrides[key] = SessionOverrideInput(
                        exchange=repl.exchange,
                        session_date=repl.session_date,
                        session_type=repl.session_type,
                        is_open=repl.is_open,
                        verification_status=repl.verification_status,
                        windows=repl.windows,
                        circular_id=repl.circular_id,
                        source_url=repl.source_url,
                        source_publication_date=repl.source_publication_date,
                        source_sha256=repl.source_sha256,
                        evidence_notes=repl.evidence_notes,
                        verified_by=repl.verified_by,
                        verified_at=repl.verified_at,
                        supersedes_override_id=repl.supersedes_override_id or prev_row.id,
                        change_reason=repl.change_reason or f"Supersedes override {prev_row.id}",
                    )
                else:
                    reused_links[key] = prev_row

            for key, repl in replacement_map.items():
                if key not in merged_overrides:
                    merged_overrides[key] = repl

            all_overrides_for_validation: list[SessionOverrideInput] = list(merged_overrides.values())
            for prev_row in reused_links.values():
                all_overrides_for_validation.append(
                    SessionOverrideInput(
                        exchange=prev_row.exchange,
                        session_date=prev_row.session_date,
                        session_type=prev_row.session_type,
                        is_open=bool(prev_row.is_open),
                        verification_status=prev_row.verification_status,
                        windows=tuple(wins_by_id.get(prev_row.id, ())),
                        circular_id=prev_row.circular_id,
                        source_url=prev_row.source_url,
                        source_publication_date=prev_row.source_publication_date,
                        source_sha256=prev_row.source_sha256,
                        evidence_notes=prev_row.evidence_notes,
                        verified_by=prev_row.verified_by,
                        verified_at=prev_row.verified_at,
                    )
                )

            cov_by_exch, new_ovr_prepared, manifest_sha256 = _validate_and_prepare_domain_records(
                coverage_records=list(base_cov.values()),
                overrides=all_overrides_for_validation,
            )
            if activate:
                _assert_version_activatable(
                    cov_by_exch=cov_by_exch,
                    overrides=[d for d, _ in new_ovr_prepared.values()],
                    version_tag=clean_tag,
                )

            max_seq = session.scalar(select(func.max(CalendarRegistryVersion.version_seq))) or 0
            next_seq = int(max_seq) + 1
            now = datetime.now(timezone.utc)
            ver_row = CalendarRegistryVersion(
                version_seq=next_seq,
                version_tag=clean_tag,
                manifest_sha256=manifest_sha256,
                parent_version_seq=base_seq,
                rollback_of_version_seq=None,
                notes=notes,
                created_by=created_by.strip() or "operator",
                source_summary=f"Correction/extension from version {base_seq}",
                created_at=now,
            )
            session.add(ver_row)
            session.flush()

            _insert_coverage_rows(session, version_seq=next_seq, cov_by_exch=cov_by_exch, now=now)
            for key in sorted(reused_links.keys()):
                prev_row = reused_links[key]
                session.add(
                    CalendarVersionOverride(
                        version_seq=next_seq,
                        override_id=prev_row.id,
                        exchange=prev_row.exchange,
                        session_date=prev_row.session_date,
                        supersedes_override_id=None,
                        change_reason=f"Carried unchanged from version {base_seq}",
                        created_at=now,
                    )
                )
            for key in sorted(merged_overrides.keys()):
                dom_ovr, raw_ovr = new_ovr_prepared[key]
                _insert_override_and_windows(
                    session,
                    version_seq=next_seq,
                    dom_ovr=dom_ovr,
                    raw_ovr=raw_ovr,
                    created_by=created_by,
                    now=now,
                )

            _record_audit(
                session,
                version_seq=next_seq,
                actor=created_by,
                action="override_recorded",
                detail=(
                    f"Published version {next_seq} ({clean_tag}) from base {base_seq} with "
                    f"{len(merged_overrides)} override updates."
                ),
                payload={
                    "base_version_seq": base_seq,
                    "new_version_seq": next_seq,
                    "replaced_dates": [f"{e}:{d.isoformat()}" for e, d in sorted(merged_overrides)],
                },
            )
            if activate:
                _upsert_active_state(
                    session,
                    state_row=state_row,
                    current_active_seq=current_active_seq,
                    target_seq=next_seq,
                    clean_tag=clean_tag,
                    actor=created_by,
                    reason=notes or f"Activated correction version {clean_tag}",
                    now=now,
                )
            if cache is not None:
                cache.invalidate(db_identity=db_identity_key(session), version_seq=next_seq)
            return ver_row
    except CalendarDomainError:
        raise
    except IntegrityError as exc:
        raise CalendarConcurrencyError(
            f"Concurrency conflict publishing correction version '{clean_tag}': {exc}",
            version_tag=clean_tag,
        ) from exc
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Database failure publishing correction version '{clean_tag}': {exc}",
            version_tag=clean_tag,
        ) from exc


def activate_calendar_version(
    session_factory: sessionmaker[Session],
    *,
    target_version_seq: int,
    expected_active_version_seq: object = _UNSET,
    activated_by: str = "operator",
    reason: str = "",
    is_rollback: bool = False,
    allow_unverified_rollback: bool = False,
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
) -> CalendarRegistryState:
    """Safely switch active registry pointer (supporting audited non-destructive rollback)."""
    try:
        with immediate_session_scope(session_factory) as session:
            _acquire_write_lock(session)
            target = session.get(CalendarRegistryVersion, target_version_seq)
            if target is None:
                raise RegistryNoActiveVersionError(
                    f"Cannot activate nonexistent calendar version_seq={target_version_seq}.",
                    version_seq=target_version_seq,
                )
            snap = load_calendar_snapshot(
                session,
                version_seq=target_version_seq,
                cache=None,
                verify_manifest=True,
            )
            state_row = session.get(CalendarRegistryState, 1)
            prev_seq = state_row.active_version_seq if state_row is not None else None
            rollback_flag = is_rollback or (prev_seq is not None and target_version_seq < prev_seq)
            _assert_version_activatable(
                cov_by_exch=snap.coverage_by_exchange,
                overrides=list(snap.overrides.values()),
                version_seq=target.version_seq,
                version_tag=target.version_tag,
                allow_unverified_rollback=(rollback_flag and allow_unverified_rollback),
            )
            if expected_active_version_seq is not _UNSET and prev_seq != expected_active_version_seq:
                raise CalendarConcurrencyError(
                    f"Active version mismatch during activation: expected {expected_active_version_seq}, "
                    f"found {prev_seq}.",
                    expected_version_seq=(
                        expected_active_version_seq
                        if isinstance(expected_active_version_seq, int)
                        else None
                    ),
                    actual_version_seq=prev_seq,
                    version_seq=target_version_seq,
                )

            now = datetime.now(timezone.utc)
            state_row = _upsert_active_state(
                session,
                state_row=state_row,
                current_active_seq=prev_seq,
                target_seq=target_version_seq,
                clean_tag=target.version_tag,
                actor=activated_by,
                reason=reason or f"Activated calendar version {target_version_seq}",
                now=now,
                is_rollback=rollback_flag,
            )
            if cache is not None:
                cache.invalidate(db_identity=db_identity_key(session), version_seq=target_version_seq)
            session.flush()
            return state_row
    except CalendarDomainError:
        raise
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Failed to activate calendar version_seq={target_version_seq}: {exc}",
            version_seq=target_version_seq,
        ) from exc
