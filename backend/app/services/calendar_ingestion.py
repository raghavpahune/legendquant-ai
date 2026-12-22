"""Official NSE/BSE exchange calendar source research validation and safe ingestion foundation.

This module sits on top of the existing Phase 4G-2 immutable calendar registry
(`app.services.calendar_registry` and the 7 Step 1B/2 database tables). It does
NOT duplicate domain contracts or database tables and NEVER activates an
unverified, partial, or incomplete calendar version.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from enum import Enum
import hashlib
import json
from pathlib import Path
import re
from typing import Any
from urllib.parse import urlparse

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.database.session import immediate_session_scope, session_scope
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    CalendarMode,
    CoverageStatus,
    ExchangeCoverageMetadata,
    ExchangeSessionOverride as DomainExchangeSessionOverride,
    INDIAN_EQUITY_EXCHANGES,
    RegistryUnavailableError,
    SessionType,
    SessionWindow,
    SessionWindowType,
    SyntheticCalendarIsolationError,
    UnverifiedCalendarHorizonError,
    VerificationStatus,
    normalize_exchange_code,
)
from app.models.tables import (
    CalendarRegistryAuditLog,
    CalendarRegistryVersion,
    CalendarSessionOverride,
    CalendarSessionWindow,
    CalendarVersionOverride,
)
from app.services.calendar_registry import (
    CalendarSnapshotCache,
    CoverageRecordInput,
    DEFAULT_CALENDAR_SNAPSHOT_CACHE,
    OverrideWindowInput,
    SessionOverrideInput,
    _UNSET,
    _acquire_write_lock,
    _assert_version_activatable,
    _check_expected_active_and_tag,
    _insert_coverage_rows,
    _insert_override_and_windows,
    _normalize_verified_at,
    _parse_ist_time_str,
    _record_audit,
    _upsert_active_state,
    _validate_and_prepare_domain_records,
    db_identity_key,
    get_active_calendar_version,
    load_calendar_snapshot,
    load_versioned_exchange_calendar,
)

SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")
ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

OFFICIAL_EXCHANGE_HOST_SUFFIXES: dict[str, tuple[str, ...]] = {
    "NSE": ("nseindia.com",),
    "BSE": ("bseindia.com",),
}

_CLOSED_SESSION_TYPES = frozenset(
    {
        SessionType.CLOSED_HOLIDAY,
        SessionType.WEEKEND_CLOSED,
    }
)
_OPEN_SESSION_TYPES = frozenset(
    {
        SessionType.NORMAL,
        SessionType.SPECIAL_WEEKEND,
        SessionType.MUHURAT,
    }
)


class DocumentClassification(str, Enum):
    COMPLETE = "complete"
    PARTIAL = "partial"
    SUPERSEDED = "superseded"
    AMBIGUOUS = "ambiguous"
    UNAVAILABLE = "unavailable"


class OfficialDocumentFormat(str, Enum):
    PDF = "pdf"
    ZIP = "zip"
    HTML = "html"
    JSON = "json"
    CSV = "csv"
    TEXT = "text"


CANDIDATE_MANIFEST_REQUIRED_KEYS = frozenset(
    {
        "schema_version",
        "version_tag",
        "exchange",
        "segment",
        "calendar_year",
        "timezone",
        "candidate_status",
        "official_source_documents",
        "trading_holidays",
        "special_trading_sessions",
        "modified_holidays",
        "superseded_sources",
        "completeness_assessment",
        "unresolved_evidence",
    }
)


@dataclass(frozen=True)
class OfficialSessionRecordInput:
    """Single dated session assertion extracted from an official circular/notice."""

    session_date: date | str
    session_type: SessionType | str
    is_open: bool
    verification_status: VerificationStatus | str = VerificationStatus.VERIFIED
    windows: Sequence[OverrideWindowInput] = ()
    notes: str = ""


@dataclass(frozen=True)
class OfficialSourceDocument:
    """Official NSE/BSE circular or notice metadata + optional cryptographic raw bytes."""

    exchange: str
    calendar_year: int
    document_title: str
    circular_id: str
    source_url: str
    publication_date: date | str
    retrieval_date: date | str
    document_format: OfficialDocumentFormat | str
    source_sha256: str
    classification: DocumentClassification | str = DocumentClassification.COMPLETE
    raw_bytes: bytes | None = None
    coverage_start_date: date | str | None = None
    coverage_end_date: date | str | None = None
    is_annual_schedule: bool = False
    special_sessions_reviewed: bool = False
    exceptional_closures_reviewed: bool = False
    supersedes_circular_ids: tuple[str, ...] = ()
    records: Sequence[OfficialSessionRecordInput] = ()
    is_test_fixture: bool = False
    notes: str = ""


@dataclass(frozen=True)
class OfficialCalendarBundle:
    """Versioned bundle of official NSE/BSE source documents for safe ingestion."""

    version_tag: str
    documents: Sequence[OfficialSourceDocument]
    intended_status_by_exchange_year: dict[tuple[str, int], CoverageStatus] = field(
        default_factory=dict
    )
    verified_by: str = "official_ingestion"
    verified_at: datetime | None = None
    notes: str = ""


@dataclass(frozen=True)
class _ValidatedRecord:
    exchange: str
    session_date: date
    session_type: SessionType
    is_open: bool
    verification_status: VerificationStatus
    windows: tuple[OverrideWindowInput, ...]
    circular_id: str
    source_url: str
    publication_date: date
    source_sha256: str
    notes: str
    signature: str


@dataclass(frozen=True)
class _ValidatedDocument:
    exchange: str
    calendar_year: int
    document_title: str
    circular_id: str
    source_url: str
    publication_date: date
    retrieval_date: date
    document_format: OfficialDocumentFormat
    source_sha256: str
    classification: DocumentClassification
    coverage_start_date: date | None
    coverage_end_date: date | None
    is_annual_schedule: bool
    special_sessions_reviewed: bool
    exceptional_closures_reviewed: bool
    supersedes_circular_ids: tuple[str, ...]
    records: tuple[_ValidatedRecord, ...]
    is_test_fixture: bool
    notes: str


@dataclass(frozen=True)
class CompletenessAssessment:
    """Per-exchange and per-year audit outcome from official document completeness rules."""

    exchange: str
    year: int
    coverage_status: CoverageStatus
    coverage_start_date: date | None
    coverage_end_date: date | None
    annual_circular_id: str | None
    annual_source_url: str | None
    annual_source_sha256: str | None
    blocking_reasons: tuple[str, ...]
    active_document_ids: tuple[str, ...]
    superseded_document_ids: tuple[str, ...]
    is_complete_verified: bool


@dataclass(frozen=True)
class PreparedCalendarIngestion:
    """Validated, conflict-free ingestion plan ready for idempotent DB persistence."""

    version_tag: str
    manifest_sha256: str
    source_bundle_sha256: str
    coverage_records: tuple[CoverageRecordInput, ...]
    overrides: tuple[SessionOverrideInput, ...]
    assessments: tuple[CompletenessAssessment, ...]
    validated_documents: tuple[_ValidatedDocument, ...]
    contains_test_fixtures: bool
    source_summary: str


@dataclass(frozen=True)
class CalendarIngestionResult:
    """Outcome of executing an official calendar ingestion transaction."""

    version_seq: int
    version_tag: str
    manifest_sha256: str
    source_bundle_sha256: str
    idempotent_reuse: bool
    activated: bool
    assessments: tuple[CompletenessAssessment, ...]
    override_count: int
    audit_summary: str


def _parse_iso_date(raw: date | str, *, field_name: str, exchange: str | None = None) -> date:
    if isinstance(raw, datetime):
        raise CalendarDomainError(
            f"{field_name} must be a calendar date (not datetime).",
            error_code="calendar_invalid_date_format",
            exchange=exchange,
        )
    if isinstance(raw, date):
        return raw
    if not isinstance(raw, str) or not ISO_DATE_RE.fullmatch(raw.strip()):
        raise CalendarDomainError(
            f"Invalid {field_name} {raw!r}: expected strict YYYY-MM-DD format.",
            error_code="calendar_invalid_date_format",
            exchange=exchange,
        )
    try:
        return date.fromisoformat(raw.strip())
    except ValueError as exc:
        raise CalendarDomainError(
            f"Invalid calendar {field_name} {raw!r}: {exc}",
            error_code="calendar_invalid_date_format",
            exchange=exchange,
        ) from exc


def _normalize_sha256(raw: str | None, *, field_name: str, exchange: str | None = None) -> str:
    if not isinstance(raw, str) or not raw.strip():
        raise CalendarDomainError(
            f"Missing required {field_name} SHA-256 checksum.",
            error_code="calendar_provenance_missing",
            exchange=exchange,
        )
    cleaned = raw.strip().lower()
    if not SHA256_HEX_RE.fullmatch(cleaned):
        raise CalendarDomainError(
            f"Invalid {field_name} SHA-256 format {raw!r}: expected 64 lowercase hex characters.",
            error_code="calendar_source_hash_invalid",
            exchange=exchange,
        )
    return cleaned


def _validate_source_url(
    url: str | None,
    *,
    exchange: str,
    is_test_fixture: bool,
    allow_test_fixtures: bool,
) -> str:
    if not isinstance(url, str) or not url.strip():
        raise CalendarDomainError(
            f"Official source document for {exchange} is missing required source_url.",
            error_code="calendar_provenance_missing",
            exchange=exchange,
        )
    cleaned = url.strip()
    parsed = urlparse(cleaned)
    scheme = (parsed.scheme or "").lower()
    if is_test_fixture:
        if not allow_test_fixtures:
            raise CalendarDomainError(
                f"Test fixture source {cleaned!r} rejected unless allow_test_fixtures=True.",
                error_code="calendar_test_fixture_rejected",
                exchange=exchange,
            )
        if scheme not in {"test", "fixture", "https"} or not parsed.netloc:
            raise CalendarDomainError(
                f"Invalid fixture source_url {cleaned!r}.",
                error_code="calendar_provenance_invalid",
                exchange=exchange,
            )
        return cleaned

    if scheme not in {"https", "http"} or not parsed.hostname:
        raise CalendarDomainError(
            f"Invalid official source_url {cleaned!r}: expected HTTP(S) URL with valid host.",
            error_code="calendar_provenance_invalid",
            exchange=exchange,
        )
    host = parsed.hostname.lower()
    allowed_suffixes = OFFICIAL_EXCHANGE_HOST_SUFFIXES[exchange]
    if not any(host == suffix or host.endswith("." + suffix) for suffix in allowed_suffixes):
        raise CalendarDomainError(
            f"Unofficial source host {host!r} rejected for {exchange}; expected official domain {allowed_suffixes}.",
            error_code="calendar_unofficial_source_rejected",
            exchange=exchange,
            details={"source_url": cleaned, "host": host},
        )
    return cleaned


def _record_signature(
    *,
    session_type: SessionType,
    is_open: bool,
    verification_status: VerificationStatus,
    windows: Sequence[OverrideWindowInput],
) -> str:
    norm_wins = []
    for w in windows:
        wtype = (
            w.window_type.value
            if isinstance(w.window_type, SessionWindowType)
            else str(w.window_type).strip().lower()
        )
        _, o_s = _parse_ist_time_str(w.open_time_ist)
        _, c_s = _parse_ist_time_str(w.close_time_ist)
        site = w.session_site.strip().upper() if w.session_site else None
        wv = (
            w.verification_status.value
            if isinstance(w.verification_status, VerificationStatus)
            else str(w.verification_status).strip().lower()
        )
        norm_wins.append(
            {
                "window_seq": int(w.window_seq),
                "window_type": wtype,
                "open_time_ist": o_s,
                "close_time_ist": c_s,
                "session_site": site,
                "verification_status": wv,
            }
        )
    norm_wins.sort(key=lambda item: int(item["window_seq"]))
    payload = {
        "session_type": session_type.value,
        "is_open": bool(is_open),
        "verification_status": verification_status.value,
        "windows": norm_wins,
    }
    return json.dumps(payload, sort_keys=True, separators=(",", ":"))


def validate_official_source_document(
    doc: OfficialSourceDocument,
    *,
    allow_test_fixtures: bool = False,
) -> _ValidatedDocument:
    """Validate provenance, cryptographic SHA-256 hash, date formats, and records of one source."""
    raw_exch = (doc.exchange or "").strip().upper()
    if not raw_exch:
        raise CalendarDomainError(
            "Official source document is missing exchange identifier.",
            error_code="calendar_provenance_missing",
        )
    exch = normalize_exchange_code(raw_exch)
    if exch == "SAMPLE":
        raise SyntheticCalendarIsolationError(
            "Synthetic 'SAMPLE' exchange cannot be ingested into the real-exchange calendar registry.",
            exchange="SAMPLE",
            calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
        )
    if exch not in INDIAN_EQUITY_EXCHANGES:
        raise ValueError(f"Unsupported exchange {doc.exchange!r}")

    if not isinstance(doc.calendar_year, int) or isinstance(doc.calendar_year, bool):
        raise CalendarDomainError(
            f"Invalid calendar_year {doc.calendar_year!r}: expected integer year.",
            error_code="calendar_invalid_year",
            exchange=exch,
        )
    if not (2000 <= doc.calendar_year <= 2100):
        raise CalendarDomainError(
            f"Unsupported calendar_year {doc.calendar_year} (expected 2000..2100).",
            error_code="calendar_invalid_year",
            exchange=exch,
            year=doc.calendar_year,
        )

    title = (doc.document_title or "").strip()
    circular_id = (doc.circular_id or "").strip()
    if not title:
        raise CalendarDomainError(
            f"Official source document for {exch} {doc.calendar_year} lacks document_title.",
            error_code="calendar_provenance_missing",
            exchange=exch,
            year=doc.calendar_year,
        )
    if not circular_id:
        raise CalendarDomainError(
            f"Official source document '{title}' for {exch} {doc.calendar_year} lacks circular_id.",
            error_code="calendar_provenance_missing",
            exchange=exch,
            year=doc.calendar_year,
        )

    source_url = _validate_source_url(
        doc.source_url,
        exchange=exch,
        is_test_fixture=bool(doc.is_test_fixture),
        allow_test_fixtures=allow_test_fixtures,
    )
    pub_date = _parse_iso_date(doc.publication_date, field_name="publication_date", exchange=exch)
    ret_date = _parse_iso_date(doc.retrieval_date, field_name="retrieval_date", exchange=exch)
    if pub_date > ret_date:
        raise CalendarDomainError(
            f"publication_date ({pub_date.isoformat()}) cannot be after retrieval_date ({ret_date.isoformat()}) "
            f"on circular '{circular_id}'.",
            error_code="calendar_provenance_invalid",
            exchange=exch,
            year=doc.calendar_year,
        )

    try:
        doc_fmt = OfficialDocumentFormat(
            doc.document_format.value
            if isinstance(doc.document_format, OfficialDocumentFormat)
            else str(doc.document_format).strip().lower()
        )
    except ValueError as exc:
        raise CalendarDomainError(
            f"Unsupported document_format {doc.document_format!r} on circular '{circular_id}'.",
            error_code="calendar_provenance_invalid",
            exchange=exch,
            year=doc.calendar_year,
        ) from exc

    try:
        classification = DocumentClassification(
            doc.classification.value
            if isinstance(doc.classification, DocumentClassification)
            else str(doc.classification).strip().lower()
        )
    except ValueError as exc:
        raise CalendarDomainError(
            f"Unsupported document classification {doc.classification!r} on circular '{circular_id}'.",
            error_code="calendar_provenance_invalid",
            exchange=exch,
            year=doc.calendar_year,
        ) from exc

    source_sha256 = _normalize_sha256(
        doc.source_sha256,
        field_name="source_sha256",
        exchange=exch,
    )
    if doc.raw_bytes is not None:
        if not isinstance(doc.raw_bytes, (bytes, bytearray)) or len(doc.raw_bytes) == 0:
            raise CalendarDomainError(
                f"Downloaded raw_bytes for circular '{circular_id}' must be non-empty bytes.",
                error_code="calendar_source_hash_invalid",
                exchange=exch,
                year=doc.calendar_year,
            )
        actual_sha = hashlib.sha256(bytes(doc.raw_bytes)).hexdigest()
        if actual_sha != source_sha256:
            raise CalendarDomainError(
                f"SHA-256 mismatch on circular '{circular_id}': declared {source_sha256}, "
                f"actual {actual_sha}.",
                error_code="calendar_source_hash_mismatch",
                exchange=exch,
                year=doc.calendar_year,
                details={
                    "circular_id": circular_id,
                    "declared_sha256": source_sha256,
                    "actual_sha256": actual_sha,
                },
            )

    cov_start = (
        _parse_iso_date(doc.coverage_start_date, field_name="coverage_start_date", exchange=exch)
        if doc.coverage_start_date is not None
        else None
    )
    cov_end = (
        _parse_iso_date(doc.coverage_end_date, field_name="coverage_end_date", exchange=exch)
        if doc.coverage_end_date is not None
        else None
    )
    if cov_start is not None and cov_start.year != doc.calendar_year:
        raise CalendarDomainError(
            f"coverage_start_date ({cov_start.isoformat()}) must fall in calendar_year={doc.calendar_year}.",
            error_code="calendar_invalid_date_format",
            exchange=exch,
            year=doc.calendar_year,
        )
    if cov_end is not None and cov_end.year != doc.calendar_year:
        raise CalendarDomainError(
            f"coverage_end_date ({cov_end.isoformat()}) must fall in calendar_year={doc.calendar_year}.",
            error_code="calendar_invalid_date_format",
            exchange=exch,
            year=doc.calendar_year,
        )
    if cov_start is not None and cov_end is not None and cov_start > cov_end:
        raise CalendarDomainError(
            f"coverage_start_date ({cov_start.isoformat()}) exceeds coverage_end_date ({cov_end.isoformat()}).",
            error_code="calendar_invalid_date_format",
            exchange=exch,
            year=doc.calendar_year,
        )

    superseded_ids = tuple(
        s.strip() for s in doc.supersedes_circular_ids if isinstance(s, str) and s.strip()
    )
    if circular_id in superseded_ids:
        raise CalendarDomainError(
            f"Circular '{circular_id}' cannot supersede itself.",
            error_code="calendar_source_conflict",
            exchange=exch,
            year=doc.calendar_year,
        )

    seen_dates: set[date] = set()
    validated_records: list[_ValidatedRecord] = []
    for rec in doc.records:
        sdate = _parse_iso_date(rec.session_date, field_name="session_date", exchange=exch)
        if sdate.year != doc.calendar_year:
            raise CalendarDomainError(
                f"Session date {sdate.isoformat()} in circular '{circular_id}' does not match "
                f"document calendar_year={doc.calendar_year}.",
                error_code="calendar_invalid_date_format",
                exchange=exch,
                session_date=sdate,
                year=doc.calendar_year,
            )
        if (cov_start is not None and sdate < cov_start) or (
            cov_end is not None and sdate > cov_end
        ):
            raise CalendarDomainError(
                f"Session date {sdate.isoformat()} in circular '{circular_id}' lies outside "
                f"declared coverage span {cov_start}..{cov_end}.",
                error_code="calendar_invalid_date_format",
                exchange=exch,
                session_date=sdate,
                year=doc.calendar_year,
            )
        if sdate in seen_dates:
            raise CalendarDomainError(
                f"Duplicate session_date {sdate.isoformat()} in circular '{circular_id}' for {exch}.",
                error_code="calendar_duplicate_record",
                exchange=exch,
                session_date=sdate,
                year=doc.calendar_year,
                details={"circular_id": circular_id},
            )
        seen_dates.add(sdate)

        try:
            stype = SessionType(
                rec.session_type.value
                if isinstance(rec.session_type, SessionType)
                else str(rec.session_type).strip().lower()
            )
        except ValueError as exc:
            raise CalendarDomainError(
                f"Unsupported session_type {rec.session_type!r} on {exch} {sdate.isoformat()}.",
                error_code="calendar_invalid_session_type",
                exchange=exch,
                session_date=sdate,
            ) from exc

        if stype == SessionType.SYNTHETIC_WEEKDAY:
            raise SyntheticCalendarIsolationError(
                "Official source document cannot assert SYNTHETIC_WEEKDAY session_type.",
                exchange=exch,
                session_date=sdate,
            )

        try:
            vstatus = VerificationStatus(
                rec.verification_status.value
                if isinstance(rec.verification_status, VerificationStatus)
                else str(rec.verification_status).strip().lower()
            )
        except ValueError as exc:
            raise CalendarDomainError(
                f"Unsupported verification_status {rec.verification_status!r} on {exch} {sdate.isoformat()}.",
                error_code="calendar_provenance_invalid",
                exchange=exch,
                session_date=sdate,
            ) from exc

        is_open_bool = bool(rec.is_open)
        if stype in _CLOSED_SESSION_TYPES and is_open_bool:
            raise CalendarDomainError(
                f"Session {sdate.isoformat()} has closed session_type='{stype.value}' but is_open=True.",
                error_code="calendar_invalid_session_type",
                exchange=exch,
                session_date=sdate,
            )
        if stype in _OPEN_SESSION_TYPES and not is_open_bool:
            raise CalendarDomainError(
                f"Session {sdate.isoformat()} has open session_type='{stype.value}' but is_open=False.",
                error_code="calendar_invalid_session_type",
                exchange=exch,
                session_date=sdate,
            )
        if stype == SessionType.UNVERIFIED_WINDOW and vstatus != VerificationStatus.UNVERIFIED:
            raise CalendarDomainError(
                f"UNVERIFIED_WINDOW session on {exch} {sdate.isoformat()} must use verification_status='unverified'.",
                error_code="calendar_invalid_session_type",
                exchange=exch,
                session_date=sdate,
            )

        domain_windows = tuple(
            SessionWindow(
                window_seq=w.window_seq,
                window_type=SessionWindowType(w.window_type),
                open_time_ist=_parse_ist_time_str(w.open_time_ist)[0],
                close_time_ist=_parse_ist_time_str(w.close_time_ist)[0],
                session_site=w.session_site,
                notes=w.notes,
            )
            for w in rec.windows
        )
        # Validate windows & override invariants immediately via domain entity.
        DomainExchangeSessionOverride(
            override_id=f"validate-{exch}-{sdate.isoformat()}",
            exchange=exch,
            session_date=sdate,
            session_type=stype,
            is_open=is_open_bool,
            windows=domain_windows,
            verification_status=vstatus,
            circular_id=circular_id,
            source_url=source_url,
            source_publication_date=pub_date,
            source_sha256=source_sha256,
            notes=rec.notes,
        )

        win_inputs = tuple(rec.windows)
        sig = _record_signature(
            session_type=stype,
            is_open=is_open_bool,
            verification_status=vstatus,
            windows=win_inputs,
        )
        validated_records.append(
            _ValidatedRecord(
                exchange=exch,
                session_date=sdate,
                session_type=stype,
                is_open=is_open_bool,
                verification_status=vstatus,
                windows=win_inputs,
                circular_id=circular_id,
                source_url=source_url,
                publication_date=pub_date,
                source_sha256=source_sha256,
                notes=rec.notes,
                signature=sig,
            )
        )

    return _ValidatedDocument(
        exchange=exch,
        calendar_year=doc.calendar_year,
        document_title=title,
        circular_id=circular_id,
        source_url=source_url,
        publication_date=pub_date,
        retrieval_date=ret_date,
        document_format=doc_fmt,
        source_sha256=source_sha256,
        classification=classification,
        coverage_start_date=cov_start,
        coverage_end_date=cov_end,
        is_annual_schedule=bool(doc.is_annual_schedule),
        special_sessions_reviewed=bool(doc.special_sessions_reviewed),
        exceptional_closures_reviewed=bool(doc.exceptional_closures_reviewed),
        supersedes_circular_ids=superseded_ids,
        records=tuple(validated_records),
        is_test_fixture=bool(doc.is_test_fixture),
        notes=doc.notes,
    )


def _compute_source_bundle_sha256(
    *,
    docs: Sequence[_ValidatedDocument],
    assessments: Sequence[CompletenessAssessment],
) -> str:
    doc_payload = [
        {
            "exchange": d.exchange,
            "calendar_year": d.calendar_year,
            "document_title": d.document_title,
            "circular_id": d.circular_id,
            "source_url": d.source_url,
            "publication_date": d.publication_date.isoformat(),
            "retrieval_date": d.retrieval_date.isoformat(),
            "document_format": d.document_format.value,
            "source_sha256": d.source_sha256,
            "classification": d.classification.value,
            "coverage_start_date": d.coverage_start_date.isoformat() if d.coverage_start_date else None,
            "coverage_end_date": d.coverage_end_date.isoformat() if d.coverage_end_date else None,
            "is_annual_schedule": d.is_annual_schedule,
            "special_sessions_reviewed": d.special_sessions_reviewed,
            "exceptional_closures_reviewed": d.exceptional_closures_reviewed,
            "supersedes_circular_ids": list(d.supersedes_circular_ids),
            "is_test_fixture": d.is_test_fixture,
            "records": [
                {
                    "session_date": r.session_date.isoformat(),
                    "signature": r.signature,
                }
                for r in sorted(d.records, key=lambda x: x.session_date)
            ],
        }
        for d in sorted(docs, key=lambda x: (x.exchange, x.calendar_year, x.circular_id))
    ]
    assess_payload = [
        {
            "exchange": a.exchange,
            "year": a.year,
            "coverage_status": a.coverage_status.value,
            "coverage_start_date": a.coverage_start_date.isoformat() if a.coverage_start_date else None,
            "coverage_end_date": a.coverage_end_date.isoformat() if a.coverage_end_date else None,
            "annual_circular_id": a.annual_circular_id,
            "annual_source_sha256": a.annual_source_sha256,
        }
        for a in sorted(assessments, key=lambda x: (x.exchange, x.year))
    ]
    canonical = json.dumps(
        {"documents": doc_payload, "assessments": assess_payload},
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def evaluate_official_calendar_bundle(
    bundle: OfficialCalendarBundle,
    *,
    allow_partial_publication: bool = False,
    allow_test_fixtures: bool = False,
) -> PreparedCalendarIngestion:
    """Validate an OfficialCalendarBundle, detect duplicates/conflicts, and assess completeness."""
    clean_tag = (bundle.version_tag or "").strip()
    if not clean_tag:
        raise ValueError("OfficialCalendarBundle version_tag must be a non-empty string")
    if not bundle.documents:
        raise CalendarCoverageError(
            "OfficialCalendarBundle must include at least one validated source document.",
            version_tag=clean_tag,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )

    validated_docs = [
        validate_official_source_document(d, allow_test_fixtures=allow_test_fixtures)
        for d in bundle.documents
    ]

    docs_by_group: dict[tuple[str, int], list[_ValidatedDocument]] = {}
    for d in validated_docs:
        docs_by_group.setdefault((d.exchange, d.calendar_year), []).append(d)

    # Validate normalized intended status keys against present groups.
    intended_map: dict[tuple[str, int], CoverageStatus] = {}
    for (raw_exch, raw_year), raw_status in (bundle.intended_status_by_exchange_year or {}).items():
        norm_exch = normalize_exchange_code(raw_exch)
        if norm_exch == "SAMPLE":
            raise SyntheticCalendarIsolationError(
                "Synthetic SAMPLE exchange cannot appear in OfficialCalendarBundle.",
                exchange="SAMPLE",
            )
        intended_map[(norm_exch, int(raw_year))] = CoverageStatus(raw_status)

    verified_at_utc = (
        _normalize_verified_at(bundle.verified_at)
        if bundle.verified_at is not None
        else datetime.now(timezone.utc)
    )
    verified_by_clean = (bundle.verified_by or "").strip() or "official_ingestion"

    coverage_inputs: list[CoverageRecordInput] = []
    override_inputs: list[SessionOverrideInput] = []
    assessments: list[CompletenessAssessment] = []

    for (exch, year), group_docs in sorted(docs_by_group.items()):
        docs_by_id: dict[str, _ValidatedDocument] = {}
        for d in group_docs:
            cid_key = d.circular_id.lower()
            if cid_key in docs_by_id:
                raise CalendarDomainError(
                    f"Duplicate source document circular_id '{d.circular_id}' for {exch} {year}.",
                    error_code="calendar_duplicate_record",
                    exchange=exch,
                    year=year,
                    details={"circular_id": d.circular_id},
                )
            docs_by_id[cid_key] = d

        # Detect cycles in circular supersession graph within this (exchange, year).
        visiting: set[str] = set()
        visited: set[str] = set()

        def _visit(cid_lower: str) -> None:
            if cid_lower in visited:
                return
            if cid_lower in visiting:
                raise CalendarDomainError(
                    f"Cyclic circular supersession detected in {exch} {year} involving '{cid_lower}'.",
                    error_code="calendar_source_conflict",
                    exchange=exch,
                    year=year,
                )
            visiting.add(cid_lower)
            doc_obj = docs_by_id.get(cid_lower)
            if doc_obj is not None:
                for sup_id in doc_obj.supersedes_circular_ids:
                    _visit(sup_id.lower())
            visiting.remove(cid_lower)
            visited.add(cid_lower)

        for k in sorted(docs_by_id):
            _visit(k)

        wholly_superseded_ids = {
            d.circular_id
            for d in group_docs
            if d.classification == DocumentClassification.SUPERSEDED
        }
        active_docs = [
            d
            for d in group_docs
            if d.classification != DocumentClassification.SUPERSEDED
        ]

        # Build explicit ancestor supersession closure for active docs.
        superseded_ancestors: dict[str, set[str]] = {}
        for d in active_docs:
            ancestors: set[str] = set()
            stack = [s.lower() for s in d.supersedes_circular_ids]
            while stack:
                cur = stack.pop()
                if cur in ancestors:
                    continue
                ancestors.add(cur)
                if cur in docs_by_id:
                    stack.extend(s.lower() for s in docs_by_id[cur].supersedes_circular_ids)
            superseded_ancestors[d.circular_id.lower()] = ancestors

        # Ensure every wholly SUPERSEDED document actually has a non-superseded successor in active_docs.
        all_superseded_refs = {ref for anc in superseded_ancestors.values() for ref in anc}
        orphan_superseded = sorted(
            cid for cid in wholly_superseded_ids if cid.lower() not in all_superseded_refs
        )

        # Merge session date assertions across active documents (failing closed on conflicts or un-superseded duplicates).
        claims_by_date: dict[date, list[tuple[_ValidatedDocument, _ValidatedRecord]]] = {}
        for d in active_docs:
            for rec in d.records:
                claims_by_date.setdefault(rec.session_date, []).append((d, rec))

        resolved_by_date: dict[date, tuple[_ValidatedDocument, _ValidatedRecord]] = {}
        for sdate, claims in sorted(claims_by_date.items()):
            # Eliminate claims that are explicitly superseded by another claim present on the same date.
            claim_cids = {d.circular_id.lower() for d, _ in claims}
            maximal_claims = [
                (d, r)
                for d, r in claims
                if not any(
                    d.circular_id.lower() in superseded_ancestors.get(other_cid, set())
                    for other_cid in claim_cids
                    if other_cid != d.circular_id.lower()
                )
            ]
            if len(maximal_claims) > 1:
                cids = [d.circular_id for d, _ in maximal_claims]
                sigs = {r.signature for _, r in maximal_claims}
                if len(sigs) > 1:
                    raise CalendarDomainError(
                        f"Conflicting un-superseded session definitions on {exch} {sdate.isoformat()} "
                        f"across circulars {cids}.",
                        error_code="calendar_source_conflict",
                        exchange=exch,
                        session_date=sdate,
                        year=year,
                        details={"circular_ids": cids},
                    )
                raise CalendarDomainError(
                    f"Duplicate session assertion on {exch} {sdate.isoformat()} across circulars {cids} "
                    f"without supersession metadata.",
                    error_code="calendar_duplicate_record",
                    exchange=exch,
                    session_date=sdate,
                    year=year,
                    details={"circular_ids": cids},
                )
            if len(maximal_claims) == 1:
                resolved_by_date[sdate] = maximal_claims[0]

        # Evaluate strict completeness per (exchange, year).
        blocking: list[str] = []
        unavailable_docs = [
            d for d in active_docs if d.classification == DocumentClassification.UNAVAILABLE
        ]
        ambiguous_docs = [
            d for d in active_docs if d.classification == DocumentClassification.AMBIGUOUS
        ]
        if unavailable_docs:
            blocking.append(
                f"Unavailable official documents present: {[d.circular_id for d in unavailable_docs]}"
            )
        if ambiguous_docs:
            blocking.append(
                f"Ambiguous official documents present: {[d.circular_id for d in ambiguous_docs]}"
            )
        if orphan_superseded:
            blocking.append(
                f"Superseded documents lack replacement circular: {orphan_superseded}"
            )

        usable_docs = [
            d
            for d in active_docs
            if d.classification in {DocumentClassification.COMPLETE, DocumentClassification.PARTIAL}
        ]
        annual_candidates = [d for d in usable_docs if d.is_annual_schedule]
        primary_annual = annual_candidates[0] if annual_candidates else None
        if primary_annual is None:
            blocking.append(f"Missing verified annual trading holiday schedule for {exch} {year}")
        elif primary_annual.classification != DocumentClassification.COMPLETE:
            blocking.append(
                f"Annual schedule '{primary_annual.circular_id}' classification is "
                f"'{primary_annual.classification.value}' (requires 'complete')"
            )

        cov_starts = [d.coverage_start_date for d in usable_docs if d.coverage_start_date is not None]
        cov_ends = [d.coverage_end_date for d in usable_docs if d.coverage_end_date is not None]
        eff_start = min(cov_starts) if cov_starts else None
        eff_end = max(cov_ends) if cov_ends else None
        if eff_start != date(year, 1, 1) or eff_end != date(year, 12, 31):
            blocking.append(
                f"Coverage span {eff_start}..{eff_end} does not cover full calendar year "
                f"{year}-01-01..{year}-12-31"
            )

        if not any(d.special_sessions_reviewed for d in usable_docs):
            blocking.append(f"Special sessions review not attested for {exch} {year}")
        if not any(d.exceptional_closures_reviewed for d in usable_docs):
            blocking.append(f"Exceptional closures review not attested for {exch} {year}")

        unverified_resolved = [
            rec
            for _, rec in resolved_by_date.values()
            if rec.session_type == SessionType.UNVERIFIED_WINDOW
            or rec.verification_status != VerificationStatus.VERIFIED
        ]
        if unverified_resolved:
            blocking.append(
                f"Unverified session windows/overrides remain on "
                f"{[r.session_date.isoformat() for r in unverified_resolved]}"
            )

        intended = intended_map.get((exch, year))
        if intended == CoverageStatus.UNVERIFIED or not usable_docs:
            actual_status = CoverageStatus.UNVERIFIED
            if intended != CoverageStatus.UNVERIFIED and not usable_docs:
                blocking.append(f"No usable verified or partial official source documents for {exch} {year}")
        elif blocking or intended == CoverageStatus.PARTIAL:
            actual_status = CoverageStatus.PARTIAL
            if intended == CoverageStatus.PARTIAL and not blocking:
                blocking.append("Bundle explicitly scoped as partial exchange coverage")
        else:
            actual_status = CoverageStatus.COMPLETE

        is_complete = actual_status == CoverageStatus.COMPLETE
        if not is_complete:
            if intended == CoverageStatus.COMPLETE or not allow_partial_publication:
                raise CalendarCoverageError(
                    f"Incomplete or unverified official calendar source set for {exch} {year}: "
                    + "; ".join(blocking),
                    exchange=exch,
                    year=year,
                    coverage_status=actual_status,
                    version_tag=clean_tag,
                    calendar_mode=CalendarMode.VERIFIED_REGISTRY,
                    details={"blocking_reasons": list(blocking)},
                )

        # Build persistence CoverageRecordInput respecting ck_ecc_complete_attestation strictly.
        rep_doc = primary_annual or (usable_docs[0] if usable_docs else group_docs[0])
        coverage_inputs.append(
            CoverageRecordInput(
                exchange=exch,
                year=year,
                coverage_status=actual_status,
                coverage_start_date=eff_start,
                coverage_end_date=eff_end,
                annual_circular_id=rep_doc.circular_id,
                annual_source_url=rep_doc.source_url,
                annual_source_sha256=rep_doc.source_sha256,
                verified_by=verified_by_clean if is_complete else None,
                verified_at=verified_at_utc if is_complete else None,
                notes="; ".join(blocking) if blocking else (bundle.notes or rep_doc.document_title),
            )
        )

        for sdate, (src_doc, rec) in sorted(resolved_by_date.items()):
            rec_verified = rec.verification_status == VerificationStatus.VERIFIED
            override_inputs.append(
                SessionOverrideInput(
                    exchange=exch,
                    session_date=sdate,
                    session_type=rec.session_type,
                    is_open=rec.is_open,
                    verification_status=rec.verification_status,
                    windows=rec.windows,
                    circular_id=src_doc.circular_id,
                    source_url=src_doc.source_url,
                    source_publication_date=rec.publication_date,
                    source_sha256=src_doc.source_sha256,
                    evidence_notes=rec.notes or src_doc.document_title,
                    verified_by=verified_by_clean if rec_verified else None,
                    verified_at=verified_at_utc if rec_verified else None,
                    change_reason=(
                        f"Supersedes {','.join(src_doc.supersedes_circular_ids)}"
                        if src_doc.supersedes_circular_ids
                        else "Official source ingestion"
                    ),
                )
            )

        assessments.append(
            CompletenessAssessment(
                exchange=exch,
                year=year,
                coverage_status=actual_status,
                coverage_start_date=eff_start,
                coverage_end_date=eff_end,
                annual_circular_id=primary_annual.circular_id if primary_annual else rep_doc.circular_id,
                annual_source_url=primary_annual.source_url if primary_annual else rep_doc.source_url,
                annual_source_sha256=(
                    primary_annual.source_sha256 if primary_annual else rep_doc.source_sha256
                ),
                blocking_reasons=tuple(blocking),
                active_document_ids=tuple(d.circular_id for d in active_docs),
                superseded_document_ids=tuple(sorted(wholly_superseded_ids)),
                is_complete_verified=is_complete,
            )
        )

    _, _, manifest_sha256 = _validate_and_prepare_domain_records(
        coverage_records=coverage_inputs,
        overrides=override_inputs,
    )
    bundle_sha256 = _compute_source_bundle_sha256(docs=validated_docs, assessments=assessments)
    has_fixtures = any(d.is_test_fixture for d in validated_docs)
    summary = (
        f"test_fixture_ingestion ({len(validated_docs)} docs)"
        if has_fixtures
        else f"official_ingestion ({len(validated_docs)} docs)"
    )
    return PreparedCalendarIngestion(
        version_tag=clean_tag,
        manifest_sha256=manifest_sha256,
        source_bundle_sha256=bundle_sha256,
        coverage_records=tuple(coverage_inputs),
        overrides=tuple(override_inputs),
        assessments=tuple(assessments),
        validated_documents=tuple(validated_docs),
        contains_test_fixtures=has_fixtures,
        source_summary=summary[:256],
    )


def _extract_bundle_sha_from_audit(session: Session, version_seq: int) -> str | None:
    logs = list(
        session.scalars(
            select(CalendarRegistryAuditLog)
            .where(
                CalendarRegistryAuditLog.version_seq == version_seq,
                CalendarRegistryAuditLog.action == "version_created",
            )
            .order_by(CalendarRegistryAuditLog.id.asc())
        ).all()
    )
    for row in logs:
        try:
            payload = json.loads(row.payload_json)
        except (TypeError, ValueError):
            continue
        if isinstance(payload, dict) and isinstance(payload.get("source_bundle_sha256"), str):
            return str(payload["source_bundle_sha256"])
    return None


def _build_ingestion_audit_payload(prepared: PreparedCalendarIngestion) -> dict[str, object]:
    return {
        "source_bundle_sha256": prepared.source_bundle_sha256,
        "contains_test_fixtures": prepared.contains_test_fixtures,
        "documents": [
            {
                "exchange": d.exchange,
                "calendar_year": d.calendar_year,
                "document_title": d.document_title,
                "circular_id": d.circular_id,
                "source_url": d.source_url,
                "publication_date": d.publication_date.isoformat(),
                "retrieval_date": d.retrieval_date.isoformat(),
                "document_format": d.document_format.value,
                "source_sha256": d.source_sha256,
                "classification": d.classification.value,
                "supersedes_circular_ids": list(d.supersedes_circular_ids),
                "is_test_fixture": d.is_test_fixture,
            }
            for d in prepared.validated_documents
        ],
        "assessments": [
            {
                "exchange": a.exchange,
                "year": a.year,
                "coverage_status": a.coverage_status.value,
                "is_complete_verified": a.is_complete_verified,
                "blocking_reasons": list(a.blocking_reasons),
            }
            for a in prepared.assessments
        ],
    }


def ingest_official_calendar_bundle(
    session_factory: sessionmaker[Session],
    *,
    bundle: OfficialCalendarBundle,
    base_version_seq: int | None = None,
    expected_active_version_seq: object = _UNSET,
    activate: bool = False,
    allow_partial_publication: bool = False,
    allow_test_fixtures: bool = False,
    replace_base_exchange_years: bool = False,
    dedupe_by_source_digest: bool = True,
    created_by: str = "official_ingestion",
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
) -> CalendarIngestionResult:
    """Validate and idempotently persist an official calendar bundle as an immutable version.

    Defaults `activate=False` so Step 4A ingestion NEVER silently promotes or activates
    calendars. Attempts to activate unverified, partial, or incomplete bundles fail closed.
    """
    prepared = evaluate_official_calendar_bundle(
        bundle,
        allow_partial_publication=allow_partial_publication,
        allow_test_fixtures=allow_test_fixtures,
    )

    cov_by_exch, ovr_with_raw, manifest_sha256 = _validate_and_prepare_domain_records(
        coverage_records=prepared.coverage_records,
        overrides=prepared.overrides,
    )
    if activate and base_version_seq is None:
        _assert_version_activatable(
            cov_by_exch=cov_by_exch,
            overrides=[d for d, _ in ovr_with_raw.values()],
            version_tag=prepared.version_tag,
        )

    audit_extra = _build_ingestion_audit_payload(prepared)

    try:
        with immediate_session_scope(session_factory) as session:
            _acquire_write_lock(session)

            # Optional incremental layering or exchange-year replacement atop an existing base version.
            # Must be resolved BEFORE existing_tag / dedupe checks so merged manifest hashes match retries.
            reused_links: dict[tuple[str, date], CalendarSessionOverride] = {}
            superseded_id_by_key: dict[tuple[str, date], str] = {}
            effective_cov_list = list(prepared.coverage_records)
            effective_ovr_list = list(prepared.overrides)
            carried_coverage_groups: list[str] = []

            if base_version_seq is not None:
                base_snap = load_calendar_snapshot(
                    session, version_seq=base_version_seq, cache=None, verify_manifest=True
                )
                base_seq = base_snap.version.version_seq
                assert base_seq is not None

                superseded_cids_all = {
                    sup.lower()
                    for d in prepared.validated_documents
                    for sup in d.supersedes_circular_ids
                }
                ingested_groups = {(c.exchange, c.year) for c in prepared.coverage_records}
                ingested_ovr_map = {
                    (normalize_exchange_code(o.exchange), o.session_date): o
                    for o in prepared.overrides
                }

                # Retain unaffected (exchange, year) coverage from base_version_seq cleanly.
                for exch, items in base_snap.coverage_by_exchange.items():
                    for c in items:
                        if (exch, c.year) not in ingested_groups:
                            carried_coverage_groups.append(f"{c.exchange}:{c.year}")
                            effective_cov_list.append(
                                CoverageRecordInput(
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
                            )

                existing_base_rows = {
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
                if existing_base_rows:
                    for w in session.scalars(
                        select(CalendarSessionWindow)
                        .where(
                            CalendarSessionWindow.override_id.in_(
                                [o.id for o in existing_base_rows.values()]
                            )
                        )
                        .order_by(CalendarSessionWindow.window_seq.asc())
                    ).all():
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

                for key, prev_row in existing_base_rows.items():
                    exch, sdate = key
                    if key in ingested_ovr_map:
                        new_ovr = ingested_ovr_map[key]
                        base_cid = (prev_row.circular_id or "").strip().lower()
                        can_supersede = (
                            replace_base_exchange_years
                            or (base_cid and base_cid in superseded_cids_all)
                            or prev_row.verification_status == VerificationStatus.UNVERIFIED.value
                        )
                        if not can_supersede:
                            raise CalendarDomainError(
                                f"Conflict between base version {base_seq} override on {exch} "
                                f"{sdate.isoformat()} (circular '{prev_row.circular_id}') and new "
                                f"circular '{new_ovr.circular_id}' without explicit supersession.",
                                error_code="calendar_source_conflict",
                                exchange=exch,
                                session_date=sdate,
                                year=sdate.year,
                                version_seq=base_seq,
                            )
                        superseded_id_by_key[key] = prev_row.id
                    elif not (
                        replace_base_exchange_years and (exch, sdate.year) in ingested_groups
                    ):
                        # Preserve unaffected base overrides (different exchange/year, or incremental
                        # addendum mode when replace_base_exchange_years=False). Omitted dates inside
                        # an explicitly replaced (exchange, year) do NOT carry forward.
                        reused_links[key] = prev_row

                # Recompute effective overrides & manifest including carried-forward base overrides.
                merged_overrides_for_validation = [
                    SessionOverrideInput(
                        exchange=o.exchange,
                        session_date=o.session_date,
                        session_type=o.session_type,
                        is_open=o.is_open,
                        verification_status=o.verification_status,
                        windows=o.windows,
                        circular_id=o.circular_id,
                        source_url=o.source_url,
                        source_publication_date=o.source_publication_date,
                        source_sha256=o.source_sha256,
                        evidence_notes=o.evidence_notes,
                        verified_by=o.verified_by,
                        verified_at=o.verified_at,
                        supersedes_override_id=superseded_id_by_key.get(
                            (normalize_exchange_code(o.exchange), o.session_date)
                        )
                        or o.supersedes_override_id,
                        change_reason=o.change_reason,
                    )
                    for o in effective_ovr_list
                ]
                for prev_row in reused_links.values():
                    merged_overrides_for_validation.append(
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
                cov_by_exch, ovr_with_raw, manifest_sha256 = _validate_and_prepare_domain_records(
                    coverage_records=effective_cov_list,
                    overrides=merged_overrides_for_validation,
                )
                if activate:
                    _assert_version_activatable(
                        cov_by_exch=cov_by_exch,
                        overrides=[d for d, _ in ovr_with_raw.values()],
                        version_tag=prepared.version_tag,
                    )

            existing_tag = session.scalar(
                select(CalendarRegistryVersion).where(
                    CalendarRegistryVersion.version_tag == prepared.version_tag
                )
            )
            if existing_tag is not None:
                existing_bundle_sha = _extract_bundle_sha_from_audit(
                    session, existing_tag.version_seq
                )
                parent_matches = (
                    base_version_seq is None
                    or existing_tag.parent_version_seq == base_version_seq
                )
                if (
                    existing_tag.manifest_sha256 == manifest_sha256
                    and parent_matches
                    and (
                        existing_bundle_sha is None
                        or existing_bundle_sha == prepared.source_bundle_sha256
                    )
                ):
                    return CalendarIngestionResult(
                        version_seq=existing_tag.version_seq,
                        version_tag=existing_tag.version_tag,
                        manifest_sha256=existing_tag.manifest_sha256,
                        source_bundle_sha256=prepared.source_bundle_sha256,
                        idempotent_reuse=True,
                        activated=False,
                        assessments=prepared.assessments,
                        override_count=len(ovr_with_raw),
                        audit_summary=(
                            f"Idempotently reused immutable calendar version_seq={existing_tag.version_seq} "
                            f"({existing_tag.version_tag})."
                        ),
                    )
                raise CalendarConcurrencyError(
                    f"Calendar version_tag '{prepared.version_tag}' already exists with different "
                    f"content/provenance (existing manifest {existing_tag.manifest_sha256} != {manifest_sha256}).",
                    version_seq=existing_tag.version_seq,
                    version_tag=prepared.version_tag,
                    calendar_mode=CalendarMode.VERIFIED_REGISTRY,
                )

            if dedupe_by_source_digest:
                matching_versions = list(
                    session.scalars(
                        select(CalendarRegistryVersion)
                        .where(CalendarRegistryVersion.manifest_sha256 == manifest_sha256)
                        .order_by(CalendarRegistryVersion.version_seq.asc())
                    ).all()
                )
                for candidate in matching_versions:
                    cand_bundle_sha = _extract_bundle_sha_from_audit(
                        session, candidate.version_seq
                    )
                    if cand_bundle_sha == prepared.source_bundle_sha256 and (
                        base_version_seq is None
                        or candidate.parent_version_seq == base_version_seq
                    ):
                        return CalendarIngestionResult(
                            version_seq=candidate.version_seq,
                            version_tag=candidate.version_tag,
                            manifest_sha256=candidate.manifest_sha256,
                            source_bundle_sha256=prepared.source_bundle_sha256,
                            idempotent_reuse=True,
                            activated=False,
                            assessments=prepared.assessments,
                            override_count=len(ovr_with_raw),
                            audit_summary=(
                                f"Idempotently matched existing immutable version_seq={candidate.version_seq} "
                                f"with identical source bundle SHA-256."
                            ),
                        )

            state_row, current_active_seq = _check_expected_active_and_tag(
                session,
                clean_tag=prepared.version_tag,
                expected_active_version_seq=expected_active_version_seq,
            )

            max_seq = session.scalar(select(func.max(CalendarRegistryVersion.version_seq))) or 0
            next_seq = int(max_seq) + 1
            resolved_parent = (
                base_version_seq if base_version_seq is not None else current_active_seq
            )
            now = datetime.now(timezone.utc)
            ver_row = CalendarRegistryVersion(
                version_seq=next_seq,
                version_tag=prepared.version_tag,
                manifest_sha256=manifest_sha256,
                parent_version_seq=resolved_parent,
                rollback_of_version_seq=None,
                notes=bundle.notes,
                created_by=created_by.strip() or "official_ingestion",
                source_summary=prepared.source_summary,
                created_at=now,
            )
            session.add(ver_row)
            session.flush()

            _insert_coverage_rows(
                session, version_seq=next_seq, cov_by_exch=cov_by_exch, now=now
            )
            reused_keys = set(reused_links.keys())
            for key in sorted(reused_links.keys()):
                prev_row = reused_links[key]
                session.add(
                    CalendarVersionOverride(
                        version_seq=next_seq,
                        override_id=prev_row.id,
                        exchange=prev_row.exchange,
                        session_date=prev_row.session_date,
                        supersedes_override_id=None,
                        change_reason=f"Carried unchanged from base version {base_version_seq}",
                        created_at=now,
                    )
                )
            inserted_count = 0
            for key in sorted(ovr_with_raw.keys()):
                if key in reused_keys:
                    continue
                dom_ovr, raw_ovr = ovr_with_raw[key]
                _insert_override_and_windows(
                    session,
                    version_seq=next_seq,
                    dom_ovr=dom_ovr,
                    raw_ovr=raw_ovr,
                    created_by=created_by,
                    now=now,
                )
                inserted_count += 1

            payload_data: dict[str, object] = {
                "version_seq": next_seq,
                "version_tag": prepared.version_tag,
                "manifest_sha256": manifest_sha256,
                "base_version_seq": base_version_seq,
                "carried_coverage_groups": sorted(carried_coverage_groups),
                "coverage_count": sum(len(v) for v in cov_by_exch.values()),
                "override_count": inserted_count + len(reused_keys),
                **audit_extra,
            }
            _record_audit(
                session,
                version_seq=next_seq,
                actor=created_by,
                action="version_created",
                detail=(
                    f"Ingested immutable calendar version {next_seq} ({prepared.version_tag}) "
                    f"from {len(prepared.validated_documents)} source documents "
                    f"(activated={activate})."
                ),
                payload=payload_data,
            )
            if activate:
                _upsert_active_state(
                    session,
                    state_row=state_row,
                    current_active_seq=current_active_seq,
                    target_seq=next_seq,
                    clean_tag=prepared.version_tag,
                    actor=created_by,
                    reason=bundle.notes
                    or f"Activated verified ingested calendar version {prepared.version_tag}",
                    now=now,
                )
            if cache is not None:
                cache.invalidate(db_identity=db_identity_key(session), version_seq=next_seq)

            return CalendarIngestionResult(
                version_seq=next_seq,
                version_tag=prepared.version_tag,
                manifest_sha256=manifest_sha256,
                source_bundle_sha256=prepared.source_bundle_sha256,
                idempotent_reuse=False,
                activated=activate,
                assessments=prepared.assessments,
                override_count=len(ovr_with_raw),
                audit_summary=(
                    f"Created immutable version_seq={next_seq} ({prepared.version_tag}) with "
                    f"{len(prepared.assessments)} exchange/year assessments (activated={activate})."
                ),
            )
    except CalendarDomainError:
        raise
    except IntegrityError as exc:
        raise CalendarConcurrencyError(
            f"Constraint or concurrency conflict ingesting '{prepared.version_tag}': {exc}",
            version_tag=prepared.version_tag,
        ) from exc
    except (SQLAlchemyError, OSError) as exc:
        raise RegistryUnavailableError(
            f"Database failure while ingesting '{prepared.version_tag}': {exc}",
            version_tag=prepared.version_tag,
        ) from exc


def _resolve_raw_artifact_bytes(
    *,
    circular_id: str,
    source_sha256: str,
    raw_artifacts_by_circular_id: Mapping[str, bytes | Path] | None,
    raw_artifacts_by_sha256: Mapping[str, bytes | Path] | None,
) -> bytes | None:
    candidate: bytes | Path | None = None
    if raw_artifacts_by_circular_id and circular_id in raw_artifacts_by_circular_id:
        candidate = raw_artifacts_by_circular_id[circular_id]
    elif raw_artifacts_by_sha256 and source_sha256.lower() in raw_artifacts_by_sha256:
        candidate = raw_artifacts_by_sha256[source_sha256.lower()]
    if candidate is None:
        return None
    if isinstance(candidate, Path):
        return candidate.read_bytes()
    return bytes(candidate)


def _cross_check_manifest_summaries(
    payload: Mapping[str, Any],
    prepared: PreparedCalendarIngestion,
) -> None:
    """Verify summary sections inside a candidate manifest agree with resolved records."""
    exch = normalize_exchange_code(str(payload["exchange"]))
    year = int(payload["calendar_year"])
    ovr_by_date = {o.session_date: o for o in prepared.overrides if o.exchange == exch}

    declared_holidays = {
        _parse_iso_date(str(item["date"]), field_name="trading_holidays.date", exchange=exch)
        for item in payload["trading_holidays"]
    }
    resolved_holidays = {
        d for d, o in ovr_by_date.items() if SessionType(o.session_type) == SessionType.CLOSED_HOLIDAY
    }
    if declared_holidays != resolved_holidays:
        raise CalendarDomainError(
            f"Manifest trading_holidays disagree with resolved CLOSED_HOLIDAY dates for {exch} {year}: "
            f"missing={sorted(d.isoformat() for d in resolved_holidays - declared_holidays)}, "
            f"extra={sorted(d.isoformat() for d in declared_holidays - resolved_holidays)}.",
            error_code="calendar_manifest_mismatch",
            exchange=exch,
            year=year,
        )

    declared_specials = {
        _parse_iso_date(
            str(item["date"]), field_name="special_trading_sessions.date", exchange=exch
        )
        for item in payload["special_trading_sessions"]
    }
    resolved_specials = {
        d
        for d, o in ovr_by_date.items()
        if SessionType(o.session_type) in {SessionType.SPECIAL_WEEKEND, SessionType.MUHURAT}
    }
    if declared_specials != resolved_specials:
        raise CalendarDomainError(
            f"Manifest special_trading_sessions disagree with resolved special dates for {exch} {year}: "
            f"missing={sorted(d.isoformat() for d in resolved_specials - declared_specials)}, "
            f"extra={sorted(d.isoformat() for d in declared_specials - resolved_specials)}.",
            error_code="calendar_manifest_mismatch",
            exchange=exch,
            year=year,
        )

    for mod in payload["modified_holidays"]:
        m_date = _parse_iso_date(
            str(mod["date"]), field_name="modified_holidays.date", exchange=exch
        )
        expected_open = bool(mod["effective_is_open"])
        expected_type = SessionType(str(mod["effective_session_type"]))
        ovr = ovr_by_date.get(m_date)
        if ovr is None or bool(ovr.is_open) != expected_open or SessionType(ovr.session_type) != expected_type:
            raise CalendarDomainError(
                f"Manifest modified_holidays assertion failed on {exch} {m_date.isoformat()}.",
                error_code="calendar_manifest_mismatch",
                exchange=exch,
                session_date=m_date,
                year=year,
            )

    declared_superseded = sorted(str(item["circular_id"]).strip() for item in payload["superseded_sources"])
    resolved_superseded = sorted(
        {sup for a in prepared.assessments for sup in a.superseded_document_ids}
    )
    if declared_superseded != resolved_superseded:
        raise CalendarDomainError(
            f"Manifest superseded_sources ({declared_superseded}) do not match wholly superseded "
            f"documents ({resolved_superseded}) for {exch} {year}.",
            error_code="calendar_manifest_mismatch",
            exchange=exch,
            year=year,
        )


def load_candidate_manifest_bundle(
    manifest_path: Path | str,
    *,
    raw_artifacts_by_circular_id: Mapping[str, bytes | Path] | None = None,
    raw_artifacts_by_sha256: Mapping[str, bytes | Path] | None = None,
    verified_by: str | None = None,
    verified_at: datetime | None = None,
) -> tuple[dict[str, Any], OfficialCalendarBundle, PreparedCalendarIngestion]:
    """Parse, validate, and cross-check an official JSON candidate calendar manifest."""
    path = Path(manifest_path)
    if not path.is_file():
        raise CalendarDomainError(
            f"Candidate manifest file not found: {path}",
            error_code="calendar_manifest_missing",
        )
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CalendarDomainError(
            f"Failed to parse candidate manifest JSON {path}: {exc}",
            error_code="calendar_manifest_invalid",
        ) from exc
    if not isinstance(payload, dict):
        raise CalendarDomainError(
            "Candidate manifest root must be a JSON object.",
            error_code="calendar_manifest_invalid",
        )
    missing_keys = sorted(CANDIDATE_MANIFEST_REQUIRED_KEYS - set(payload.keys()))
    if missing_keys:
        raise CalendarDomainError(
            f"Candidate manifest missing required fields: {missing_keys}",
            error_code="calendar_manifest_invalid",
        )

    exch_raw = str(payload.get("exchange", "")).strip().upper()
    exch = normalize_exchange_code(exch_raw)
    if exch == "SAMPLE":
        raise SyntheticCalendarIsolationError(
            "Candidate manifest cannot target synthetic SAMPLE exchange.",
            exchange="SAMPLE",
        )
    if exch not in INDIAN_EQUITY_EXCHANGES:
        raise ValueError(f"Unsupported exchange {exch_raw!r}")

    year = payload.get("calendar_year")
    if not isinstance(year, int) or isinstance(year, bool):
        raise CalendarDomainError(
            f"Invalid calendar_year {year!r} in manifest.",
            error_code="calendar_invalid_year",
            exchange=exch,
        )
    if str(payload.get("timezone", "")).strip() != "Asia/Kolkata":
        raise CalendarDomainError(
            f"Candidate manifest timezone must be 'Asia/Kolkata', got {payload.get('timezone')!r}.",
            error_code="calendar_manifest_invalid",
            exchange=exch,
            year=year,
        )
    if str(payload.get("candidate_status", "")).strip().lower() in {"active", "published", "promoted"}:
        raise CalendarCoverageError(
            "Candidate manifest cannot pre-declare active/published/promoted status.",
            exchange=exch,
            year=year,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )

    raw_docs = payload.get("official_source_documents")
    if not isinstance(raw_docs, list) or not raw_docs:
        raise CalendarCoverageError(
            f"Candidate manifest for {exch} {year} contains no official_source_documents.",
            exchange=exch,
            year=year,
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )

    docs: list[OfficialSourceDocument] = []
    for item in raw_docs:
        if bool(item.get("is_test_fixture", False)):
            raise CalendarDomainError(
                f"Test fixture document rejected in official manifest {path.name}.",
                error_code="calendar_test_fixture_rejected",
                exchange=exch,
                year=year,
            )
        doc_exch = normalize_exchange_code(str(item.get("exchange", exch)))
        doc_year = item.get("calendar_year", year)
        if doc_exch != exch or doc_year != year:
            raise CalendarDomainError(
                f"Document {item.get('circular_id')!r} exchange/year ({doc_exch}, {doc_year}) "
                f"does not match manifest ({exch}, {year}).",
                error_code="calendar_manifest_mismatch",
                exchange=exch,
                year=year,
            )
        cid = str(item.get("circular_id", "")).strip()
        sha = str(item.get("source_sha256", "")).strip().lower()
        raw_bytes = _resolve_raw_artifact_bytes(
            circular_id=cid,
            source_sha256=sha,
            raw_artifacts_by_circular_id=raw_artifacts_by_circular_id,
            raw_artifacts_by_sha256=raw_artifacts_by_sha256,
        )
        records = tuple(
            OfficialSessionRecordInput(
                session_date=str(rec["session_date"]),
                session_type=str(rec["session_type"]),
                is_open=bool(rec["is_open"]),
                verification_status=str(rec.get("verification_status", VerificationStatus.VERIFIED.value)),
                windows=tuple(
                    OverrideWindowInput(
                        window_seq=int(w["window_seq"]),
                        window_type=str(w["window_type"]),
                        open_time_ist=str(w["open_time_ist"]),
                        close_time_ist=str(w["close_time_ist"]),
                        session_site=w.get("session_site"),
                        verification_status=str(
                            w.get("verification_status", VerificationStatus.VERIFIED.value)
                        ),
                        notes=str(w.get("notes", "")),
                    )
                    for w in rec.get("windows", ())
                ),
                notes=str(rec.get("notes", "")),
            )
            for rec in item.get("records", ())
        )
        docs.append(
            OfficialSourceDocument(
                exchange=doc_exch,
                calendar_year=doc_year,
                document_title=str(item.get("document_title", "")),
                circular_id=cid,
                source_url=str(item.get("source_url", "")),
                publication_date=str(item.get("publication_date", "")),
                retrieval_date=str(item.get("retrieval_date", "")),
                document_format=str(item.get("document_format", "")),
                source_sha256=sha,
                raw_bytes=raw_bytes,
                classification=str(item.get("classification", DocumentClassification.COMPLETE.value)),
                coverage_start_date=item.get("coverage_start_date"),
                coverage_end_date=item.get("coverage_end_date"),
                is_annual_schedule=bool(item.get("is_annual_schedule", False)),
                special_sessions_reviewed=bool(item.get("special_sessions_reviewed", False)),
                exceptional_closures_reviewed=bool(item.get("exceptional_closures_reviewed", False)),
                supersedes_circular_ids=tuple(str(s) for s in item.get("supersedes_circular_ids", ())),
                records=records,
                is_test_fixture=False,
                notes=str(item.get("notes", "")),
            )
        )

    resolved_verified_by = (
        verified_by.strip()
        if isinstance(verified_by, str) and verified_by.strip()
        else str(payload.get("verified_by") or "step4b_step4c_verification").strip()
    )
    if verified_at is not None:
        resolved_verified_at = _normalize_verified_at(verified_at)
    elif isinstance(payload.get("verified_at"), str) and str(payload["verified_at"]).strip():
        raw_va = str(payload["verified_at"]).strip()
        if raw_va.endswith("Z"):
            raw_va = raw_va[:-1] + "+00:00"
        parsed_va = datetime.fromisoformat(raw_va)
        resolved_verified_at = _normalize_verified_at(parsed_va)
    else:
        latest_ret = max(
            _parse_iso_date(d.retrieval_date, field_name="retrieval_date", exchange=exch)
            for d in docs
        )
        resolved_verified_at = datetime(
            latest_ret.year, latest_ret.month, latest_ret.day, 0, 0, tzinfo=timezone.utc
        )

    bundle = OfficialCalendarBundle(
        version_tag=str(payload["version_tag"]),
        documents=tuple(docs),
        intended_status_by_exchange_year={(exch, year): CoverageStatus.COMPLETE},
        verified_by=resolved_verified_by,
        verified_at=resolved_verified_at,
        notes=str(payload.get("notes", f"{exch} {year} candidate manifest (inactive)")),
    )
    prepared = evaluate_official_calendar_bundle(
        bundle,
        allow_partial_publication=False,
        allow_test_fixtures=False,
    )
    _cross_check_manifest_summaries(payload, prepared)
    return payload, bundle, prepared


def ingest_candidate_manifest(
    session_factory: sessionmaker[Session],
    *,
    manifest_path: Path | str,
    raw_artifacts_by_circular_id: Mapping[str, bytes | Path] | None = None,
    raw_artifacts_by_sha256: Mapping[str, bytes | Path] | None = None,
    base_version_seq: int | None = None,
    replace_base_exchange_years: bool = False,
    expected_active_version_seq: object = _UNSET,
    activate: bool = False,
    created_by: str = "step4c_candidate_ingestion",
    verified_by: str | None = None,
    verified_at: datetime | None = None,
    dedupe_by_source_digest: bool = True,
    cache: CalendarSnapshotCache | None = DEFAULT_CALENDAR_SNAPSHOT_CACHE,
) -> CalendarIngestionResult:
    """Validate and persist an official candidate calendar manifest with activation forbidden."""
    if activate:
        raise CalendarCoverageError(
            "Candidate manifest ingestion forbids automatic activation (activate must be False).",
            error_code="calendar_candidate_activation_forbidden",
            calendar_mode=CalendarMode.VERIFIED_REGISTRY,
        )
    _, bundle, _ = load_candidate_manifest_bundle(
        manifest_path,
        raw_artifacts_by_circular_id=raw_artifacts_by_circular_id,
        raw_artifacts_by_sha256=raw_artifacts_by_sha256,
        verified_by=verified_by,
        verified_at=verified_at,
    )
    return ingest_official_calendar_bundle(
        session_factory,
        bundle=bundle,
        base_version_seq=base_version_seq,
        expected_active_version_seq=expected_active_version_seq,
        activate=False,
        allow_partial_publication=False,
        allow_test_fixtures=False,
        replace_base_exchange_years=replace_base_exchange_years,
        dedupe_by_source_digest=dedupe_by_source_digest,
        created_by=created_by,
        cache=cache,
    )


def verify_candidate_snapshot(
    session_factory: sessionmaker[Session],
    *,
    manifest_path: Path | str,
    version_seq: int,
    raw_artifacts_by_circular_id: Mapping[str, bytes | Path] | None = None,
    raw_artifacts_by_sha256: Mapping[str, bytes | Path] | None = None,
    verified_by: str | None = None,
    verified_at: datetime | None = None,
) -> dict[str, Any]:
    """Independently verify persisted candidate snapshot records against a candidate manifest."""
    payload, _, prepared = load_candidate_manifest_bundle(
        manifest_path,
        raw_artifacts_by_circular_id=raw_artifacts_by_circular_id,
        raw_artifacts_by_sha256=raw_artifacts_by_sha256,
        verified_by=verified_by,
        verified_at=verified_at,
    )
    exch = normalize_exchange_code(str(payload["exchange"]))
    year = int(payload["calendar_year"])
    other_exch = "BSE" if exch == "NSE" else "NSE"

    with session_scope(session_factory) as session:
        active_ver = get_active_calendar_version(session)
        if active_ver.version_seq == version_seq:
            raise CalendarConcurrencyError(
                f"Candidate version_seq={version_seq} is unexpectedly active.",
                version_seq=version_seq,
                actual_version_seq=active_ver.version_seq,
            )
        snap = load_calendar_snapshot(
            session, version_seq=version_seq, cache=None, verify_manifest=True
        )
        if snap.version.manifest_sha256 != prepared.manifest_sha256:
            raise CalendarConcurrencyError(
                f"Candidate manifest SHA-256 mismatch for version_seq={version_seq}.",
                version_seq=version_seq,
            )
        cal = load_versioned_exchange_calendar(session, version_seq=version_seq)
        summary = cal.get_coverage_summary(exch)
        if summary.max_verified_year != year:
            raise CalendarCoverageError(
                f"Expected max_verified_year={year} on candidate version_seq={version_seq}, got {summary.max_verified_year}.",
                exchange=exch,
                year=year,
                version_seq=version_seq,
            )

        for item in payload["trading_holidays"]:
            hdate = _parse_iso_date(str(item["date"]), field_name="holiday", exchange=exch)
            sess = cal.resolve_session(exch, hdate, require_verified_windows=True)
            if sess.is_open or sess.session_type != SessionType.CLOSED_HOLIDAY:
                raise CalendarDomainError(
                    f"Expected closed holiday on {exch} {hdate.isoformat()}, got {sess.session_type}.",
                    exchange=exch,
                    session_date=hdate,
                )

        for item in payload["special_trading_sessions"]:
            sdate = _parse_iso_date(str(item["date"]), field_name="special", exchange=exch)
            sess = cal.resolve_session(exch, sdate, require_verified_windows=True)
            if not sess.is_open or sess.session_type not in {
                SessionType.SPECIAL_WEEKEND,
                SessionType.MUHURAT,
            }:
                raise CalendarDomainError(
                    f"Expected open special session on {exch} {sdate.isoformat()}, got {sess.session_type}.",
                    exchange=exch,
                    session_date=sdate,
                )

        for mod in payload["modified_holidays"]:
            mdate = _parse_iso_date(str(mod["date"]), field_name="modified", exchange=exch)
            sess = cal.resolve_session(exch, mdate, require_verified_windows=True)
            if bool(sess.is_open) != bool(mod["effective_is_open"]):
                raise CalendarDomainError(
                    f"Modified holiday check failed on {exch} {mdate.isoformat()}.",
                    exchange=exch,
                    session_date=mdate,
                )

        # Confirm cross-exchange isolation and unverified next-year fail-closed boundary.
        cross_isolated = False
        try:
            cal.resolve_session(other_exch, date(year, 1, 2))
        except CalendarCoverageError:
            cross_isolated = True
        if not cross_isolated:
            raise CalendarDomainError(
                f"Candidate version_seq={version_seq} leaked coverage to {other_exch}.",
                exchange=other_exch,
            )

        horizon_fail_closed = False
        try:
            cal.resolve_session(exch, date(year + 1, 1, 1))
        except UnverifiedCalendarHorizonError:
            horizon_fail_closed = True
        if not horizon_fail_closed:
            raise CalendarDomainError(
                f"Candidate version_seq={version_seq} failed to reject future year {year + 1}.",
                exchange=exch,
                year=year + 1,
            )

        return {
            "version_seq": version_seq,
            "version_tag": snap.version.version_tag,
            "manifest_sha256": snap.version.manifest_sha256,
            "active_version_seq_unchanged": active_ver.version_seq,
            "exchange": exch,
            "year": year,
            "trading_holiday_count": len(payload["trading_holidays"]),
            "special_session_count": len(payload["special_trading_sessions"]),
            "modified_holiday_count": len(payload["modified_holidays"]),
            "cross_exchange_isolated": cross_isolated,
            "next_year_fail_closed": horizon_fail_closed,
        }

