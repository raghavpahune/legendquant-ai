"""Phase 4G-2 Step 4A tests for official NSE/BSE calendar validation and ingestion.

IMPORTANT:
- Every calendar fixture constructed in this module uses `is_test_fixture=True`,
  `source_url="test://pytest-calendar-fixture/..."`, and `verified_by="pytest_fixture"`.
- These synthetic test fixtures verify validation, conflict detection, completeness
  assessment, idempotency, immutability, rollback safety, and fail-closed guards.
  They MUST NEVER be presented as authentic live NSE or BSE exchange evidence.
"""

from datetime import date, datetime, time, timezone
import hashlib
from pathlib import Path

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import delete, select, text, update
from sqlalchemy.exc import DatabaseError

from app.database.session import make_engine, make_session_factory, session_scope
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    CoverageStatus,
    MARKET_TZ,
    SessionType,
    SessionWindowType,
    SyntheticCalendarIsolationError,
    SyntheticSampleCalendarAdapter,
    VerificationStatus,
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
from app.services import (
    CoverageRecordInput,
    DocumentClassification,
    OfficialCalendarBundle,
    OfficialDocumentFormat,
    OfficialSessionRecordInput,
    OfficialSourceDocument,
    OverrideWindowInput,
    activate_calendar_version,
    create_calendar_version,
    get_active_calendar_version,
    ingest_official_calendar_bundle,
    load_versioned_exchange_calendar,
    validate_official_source_document,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
TEST_VERIFIED_AT = datetime(2026, 12, 20, 8, 30, tzinfo=timezone.utc)


def _alembic_upgrade(tmp_path: Path, name: str = "ingestion.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    return engine, make_session_factory(engine), url


def _fixture_bytes_and_hash(label: str) -> tuple[bytes, str]:
    raw = f"%PDF-1.4\n% PYTEST_FIXTURE_ONLY {label}\n".encode("utf-8")
    return raw, hashlib.sha256(raw).hexdigest()


def _complete_annual_fixture(
    *,
    exchange: str = "NSE",
    year: int = 2024,
    circular_id: str | None = None,
    records: tuple[OfficialSessionRecordInput, ...] | None = None,
    is_test_fixture: bool = True,
    source_url: str | None = None,
) -> OfficialSourceDocument:
    cid = circular_id or f"PYTEST-FIXTURE-{exchange}-ANNUAL-{year}"
    raw, sha = _fixture_bytes_and_hash(cid)
    default_records = (
        OfficialSessionRecordInput(
            session_date=date(year, 1, 26),
            session_type=SessionType.CLOSED_HOLIDAY,
            is_open=False,
            verification_status=VerificationStatus.VERIFIED,
            notes="Pytest fixture Republic Day closure",
        ),
    )
    return OfficialSourceDocument(
        exchange=exchange,
        calendar_year=year,
        document_title=f"Pytest Fixture {exchange} Trading Holidays {year}",
        circular_id=cid,
        source_url=source_url or f"test://pytest-calendar-fixture/{exchange.lower()}/{cid}",
        publication_date=date(year - 1, 12, 12),
        retrieval_date=date(2026, 12, 20),
        document_format=OfficialDocumentFormat.PDF,
        source_sha256=sha,
        raw_bytes=raw,
        classification=DocumentClassification.COMPLETE,
        coverage_start_date=date(year, 1, 1),
        coverage_end_date=date(year, 12, 31),
        is_annual_schedule=True,
        special_sessions_reviewed=True,
        exceptional_closures_reviewed=True,
        records=default_records if records is None else records,
        is_test_fixture=is_test_fixture,
    )


def test_valid_official_source_ingestion_preserves_v1_by_default(tmp_path: Path) -> None:
    engine, factory, _ = _alembic_upgrade(tmp_path, "valid_ingest.db")
    try:
        annual_doc = _complete_annual_fixture(exchange="NSE", year=2024)
        muhurat_raw, muhurat_sha = _fixture_bytes_and_hash("PYTEST-NSE-MUHURAT-2024")
        muhurat_doc = OfficialSourceDocument(
            exchange="NSE",
            calendar_year=2024,
            document_title="Pytest Fixture NSE Diwali Muhurat 2024",
            circular_id="PYTEST-FIXTURE-NSE-MUHURAT-2024",
            source_url="test://pytest-calendar-fixture/nse/muhurat-2024",
            publication_date=date(2024, 10, 19),
            retrieval_date=date(2026, 12, 20),
            document_format=OfficialDocumentFormat.PDF,
            source_sha256=muhurat_sha,
            raw_bytes=muhurat_raw,
            classification=DocumentClassification.COMPLETE,
            special_sessions_reviewed=True,
            records=(
                OfficialSessionRecordInput(
                    session_date=date(2024, 11, 1),
                    session_type=SessionType.MUHURAT,
                    is_open=True,
                    verification_status=VerificationStatus.VERIFIED,
                    windows=(
                        OverrideWindowInput(
                            window_seq=1,
                            window_type=SessionWindowType.PRE_OPEN,
                            open_time_ist=time(17, 45),
                            close_time_ist=time(18, 0),
                            session_site="PR",
                        ),
                        OverrideWindowInput(
                            window_seq=2,
                            window_type=SessionWindowType.NORMAL,
                            open_time_ist=time(18, 0),
                            close_time_ist=time(19, 0),
                            session_site="PR",
                        ),
                    ),
                    notes="Pytest fixture Muhurat session",
                ),
            ),
            is_test_fixture=True,
        )
        bundle = OfficialCalendarBundle(
            version_tag="pytest-ingest-nse-2024-v2",
            documents=(annual_doc, muhurat_doc),
            verified_by="pytest_fixture",
            verified_at=TEST_VERIFIED_AT,
            notes="Test fixture valid complete bundle",
        )

        # Default activate=False keeps existing Registry v1 active!
        res = ingest_official_calendar_bundle(
            factory,
            bundle=bundle,
            allow_test_fixtures=True,
        )
        assert res.version_seq == 2
        assert res.idempotent_reuse is False
        assert res.activated is False
        assert res.override_count == 2
        assert len(res.assessments) == 1
        assert res.assessments[0].coverage_status == CoverageStatus.COMPLETE
        assert res.assessments[0].is_complete_verified is True

        with session_scope(factory) as session:
            active_ver = get_active_calendar_version(session)
            assert active_ver.version_seq == 1
            assert active_ver.version_tag == "cal-v1-initial-unverified-seed"

            # Verify inactive v2 can be loaded explicitly and preserves exact provenance + hashes.
            cal_v2 = load_versioned_exchange_calendar(session, version_seq=2)
            assert cal_v2.is_trading_day("NSE", date(2024, 1, 26)) is False
            assert cal_v2.is_trading_day("NSE", date(2024, 11, 1)) is True
            cov_row = session.scalar(
                select(ExchangeCalendarCoverage).where(
                    ExchangeCalendarCoverage.version_seq == 2,
                    ExchangeCalendarCoverage.exchange == "NSE",
                )
            )
            assert cov_row is not None
            assert cov_row.annual_circular_id == annual_doc.circular_id
            assert cov_row.annual_source_sha256 == annual_doc.source_sha256

            audits = list(
                session.scalars(
                    select(CalendarRegistryAuditLog).where(
                        CalendarRegistryAuditLog.version_seq == 2
                    )
                ).all()
            )
            assert len(audits) == 1
            assert res.source_bundle_sha256 in audits[0].payload_json
            assert muhurat_doc.source_sha256 in audits[0].payload_json
    finally:
        engine.dispose()


def test_rejects_missing_provenance_unsupported_exchanges_and_unofficial_hosts(
    tmp_path: Path,
) -> None:
    engine, factory, _ = _alembic_upgrade(tmp_path, "bad_prov.db")
    try:
        base_doc = _complete_annual_fixture(exchange="NSE", year=2024)

        # Missing title / circular_id / URL
        for kwargs in (
            {"document_title": "   "},
            {"circular_id": ""},
            {"source_url": ""},
            {"source_sha256": ""},
        ):
            bad = OfficialSourceDocument(**{**base_doc.__dict__, **kwargs})
            with pytest.raises(CalendarDomainError):
                validate_official_source_document(bad, allow_test_fixtures=True)

        # SAMPLE exchange strictly rejected
        sample_doc = OfficialSourceDocument(**{**base_doc.__dict__, "exchange": "SAMPLE"})
        with pytest.raises(SyntheticCalendarIsolationError):
            validate_official_source_document(sample_doc, allow_test_fixtures=True)

        # Unknown exchange strictly rejected
        unknown_doc = OfficialSourceDocument(**{**base_doc.__dict__, "exchange": "NYSE"})
        with pytest.raises(ValueError, match="Unsupported exchange"):
            validate_official_source_document(unknown_doc, allow_test_fixtures=True)

        # Unofficial holiday blog URL rejected even for real NSE circular
        unofficial_doc = OfficialSourceDocument(
            **{
                **base_doc.__dict__,
                "is_test_fixture": False,
                "source_url": "https://unofficial-holiday-blog.example/nse-holidays-2024",
            }
        )
        with pytest.raises(CalendarDomainError, match="Unofficial source host"):
            validate_official_source_document(unofficial_doc, allow_test_fixtures=True)

        # Test fixture rejected unless allow_test_fixtures=True explicitly opted in
        with pytest.raises(CalendarDomainError, match="Test fixture source"):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(
                    version_tag="reject-fixture-by-default",
                    documents=(base_doc,),
                ),
                allow_test_fixtures=False,
            )

        # Official NSE/BSE URLs pass host validation when is_test_fixture=False
        official_host_doc = OfficialSourceDocument(
            **{
                **base_doc.__dict__,
                "is_test_fixture": False,
                "source_url": "https://nsearchives.nseindia.com/content/circulars/CMTR59722.pdf",
            }
        )
        validated = validate_official_source_document(official_host_doc, allow_test_fixtures=False)
        assert validated.exchange == "NSE"

        # Invalid publication_date > retrieval_date and bad date format rejected
        future_pub = OfficialSourceDocument(
            **{**base_doc.__dict__, "publication_date": "2027-01-01", "retrieval_date": "2026-12-20"}
        )
        with pytest.raises(CalendarDomainError, match="publication_date"):
            validate_official_source_document(future_pub, allow_test_fixtures=True)

        bad_date_doc = OfficialSourceDocument(
            **{
                **base_doc.__dict__,
                "records": (
                    OfficialSessionRecordInput(
                        session_date="26-01-2024",
                        session_type=SessionType.CLOSED_HOLIDAY,
                        is_open=False,
                    ),
                ),
            }
        )
        with pytest.raises(CalendarDomainError, match="strict YYYY-MM-DD"):
            validate_official_source_document(bad_date_doc, allow_test_fixtures=True)
    finally:
        engine.dispose()


def test_rejects_invalid_and_mismatched_source_hashes() -> None:
    doc = _complete_annual_fixture(exchange="NSE", year=2024)

    malformed = OfficialSourceDocument(**{**doc.__dict__, "source_sha256": "not-a-sha256"})
    with pytest.raises(CalendarDomainError, match="SHA-256 format"):
        validate_official_source_document(malformed, allow_test_fixtures=True)

    wrong_hash = OfficialSourceDocument(**{**doc.__dict__, "source_sha256": "0" * 64})
    with pytest.raises(CalendarDomainError, match="SHA-256 mismatch"):
        validate_official_source_document(wrong_hash, allow_test_fixtures=True)

    empty_bytes = OfficialSourceDocument(**{**doc.__dict__, "raw_bytes": b""})
    with pytest.raises(CalendarDomainError, match="non-empty bytes"):
        validate_official_source_document(empty_bytes, allow_test_fixtures=True)


def test_rejects_duplicate_records_within_and_across_documents(tmp_path: Path) -> None:
    engine, factory, _ = _alembic_upgrade(tmp_path, "dup_records.db")
    try:
        dup_rec = OfficialSessionRecordInput(
            session_date=date(2024, 1, 26),
            session_type=SessionType.CLOSED_HOLIDAY,
            is_open=False,
        )
        # 1. Duplicate session_date inside one source document
        doc_dup_dates = _complete_annual_fixture(
            exchange="NSE", year=2024, records=(dup_rec, dup_rec)
        )
        with pytest.raises(CalendarDomainError, match="Duplicate session_date"):
            validate_official_source_document(doc_dup_dates, allow_test_fixtures=True)

        # 2. Duplicate circular_id across two documents in same bundle
        d1 = _complete_annual_fixture(exchange="NSE", year=2024, circular_id="PYTEST-DUP-CID")
        d2 = OfficialSourceDocument(**{**d1.__dict__, "is_annual_schedule": False})
        with pytest.raises(CalendarDomainError, match="Duplicate source document circular_id"):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(version_tag="dup-cid", documents=(d1, d2)),
                allow_test_fixtures=True,
            )

        # 3. Duplicate assertion on same date from two circulars lacking explicit supersession
        raw2, sha2 = _fixture_bytes_and_hash("PYTEST-SECOND-DOC")
        d3 = OfficialSourceDocument(
            exchange="NSE",
            calendar_year=2024,
            document_title="Pytest Second Circular Overlapping Same Date",
            circular_id="PYTEST-OVERLAP-NO-SUP",
            source_url="test://pytest-calendar-fixture/nse/overlap",
            publication_date=date(2024, 1, 10),
            retrieval_date=date(2026, 12, 20),
            document_format=OfficialDocumentFormat.PDF,
            source_sha256=sha2,
            raw_bytes=raw2,
            classification=DocumentClassification.COMPLETE,
            records=(dup_rec,),
            is_test_fixture=True,
        )
        with pytest.raises(CalendarDomainError, match="Duplicate session assertion"):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(version_tag="dup-date-docs", documents=(d1, d3)),
                allow_test_fixtures=True,
            )
    finally:
        engine.dispose()


def test_detects_conflicting_dates_and_resolves_explicit_supersession(tmp_path: Path) -> None:
    engine, factory, _ = _alembic_upgrade(tmp_path, "conflicts.db")
    try:
        annual_doc = _complete_annual_fixture(
            exchange="BSE",
            year=2024,
            circular_id="PYTEST-BSE-2024-ANNUAL",
            records=(
                OfficialSessionRecordInput(
                    session_date=date(2024, 1, 20),
                    session_type=SessionType.SPECIAL_WEEKEND,
                    is_open=True,
                    verification_status=VerificationStatus.VERIFIED,
                    windows=(
                        OverrideWindowInput(
                            window_seq=1,
                            window_type=SessionWindowType.NORMAL,
                            open_time_ist=time(9, 15),
                            close_time_ist=time(10, 0),
                            session_site="PR",
                        ),
                        OverrideWindowInput(
                            window_seq=2,
                            window_type=SessionWindowType.NORMAL,
                            open_time_ist=time(11, 30),
                            close_time_ist=time(12, 30),
                            session_site="DR",
                        ),
                    ),
                ),
            ),
        )
        raw_mod, sha_mod = _fixture_bytes_and_hash("PYTEST-BSE-2024-MOD")
        # Without supersedes_circular_ids, contradicting 2024-01-20 raises conflict!
        conflicting_mod = OfficialSourceDocument(
            exchange="BSE",
            calendar_year=2024,
            document_title="Pytest Conflicting Addendum Without Supersession",
            circular_id="PYTEST-BSE-2024-MOD",
            source_url="test://pytest-calendar-fixture/bse/mod",
            publication_date=date(2024, 1, 19),
            retrieval_date=date(2026, 12, 20),
            document_format=OfficialDocumentFormat.HTML,
            source_sha256=sha_mod,
            raw_bytes=raw_mod,
            classification=DocumentClassification.COMPLETE,
            records=(
                OfficialSessionRecordInput(
                    session_date=date(2024, 1, 20),
                    session_type=SessionType.SPECIAL_WEEKEND,
                    is_open=True,
                    verification_status=VerificationStatus.VERIFIED,
                    windows=(
                        OverrideWindowInput(
                            window_seq=1,
                            window_type=SessionWindowType.NORMAL,
                            open_time_ist=time(9, 15),
                            close_time_ist=time(15, 30),
                            session_site="PR",
                        ),
                    ),
                    notes="Modified to continuous PR timings",
                ),
            ),
            is_test_fixture=True,
        )
        with pytest.raises(CalendarDomainError, match="Conflicting un-superseded session"):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(
                    version_tag="conflict-no-sup",
                    documents=(annual_doc, conflicting_mod),
                    verified_by="pytest_fixture",
                    verified_at=TEST_VERIFIED_AT,
                ),
                allow_test_fixtures=True,
            )

        # With explicit supersedes_circular_ids=("PYTEST-BSE-2024-ANNUAL",), addendum wins cleanly!
        valid_mod = OfficialSourceDocument(
            **{
                **conflicting_mod.__dict__,
                "supersedes_circular_ids": ("PYTEST-BSE-2024-ANNUAL",),
            }
        )
        res = ingest_official_calendar_bundle(
            factory,
            bundle=OfficialCalendarBundle(
                version_tag="resolved-with-sup",
                documents=(annual_doc, valid_mod),
                verified_by="pytest_fixture",
                verified_at=TEST_VERIFIED_AT,
            ),
            allow_test_fixtures=True,
        )
        assert res.version_seq == 2
        with session_scope(factory) as session:
            cal = load_versioned_exchange_calendar(session, version_seq=2)
            sess = cal.resolve_session("BSE", date(2024, 1, 20))
            assert sess.session_type == SessionType.SPECIAL_WEEKEND
            assert len(sess.windows) == 1
            assert sess.windows[0].close_time_ist == time(15, 30)
            assert sess.windows[0].session_site == "PR"
    finally:
        engine.dispose()


def test_nse_bse_separation_special_sessions_and_intraday_overrides(tmp_path: Path) -> None:
    engine, factory, _ = _alembic_upgrade(tmp_path, "nse_bse_special.db")
    try:
        # NSE has 2024-05-18 split PR+DR windows; BSE has different regular holiday / Saturday schedule on same dates
        nse_doc = _complete_annual_fixture(
            exchange="NSE",
            year=2024,
            records=(
                OfficialSessionRecordInput(
                    session_date=date(2024, 5, 18),
                    session_type=SessionType.SPECIAL_WEEKEND,
                    is_open=True,
                    verification_status=VerificationStatus.VERIFIED,
                    windows=(
                        OverrideWindowInput(
                            window_seq=1,
                            window_type=SessionWindowType.PRE_OPEN,
                            open_time_ist=time(9, 0),
                            close_time_ist=time(9, 15),
                            session_site="PR",
                        ),
                        OverrideWindowInput(
                            window_seq=2,
                            window_type=SessionWindowType.NORMAL,
                            open_time_ist=time(9, 15),
                            close_time_ist=time(10, 0),
                            session_site="PR",
                        ),
                        OverrideWindowInput(
                            window_seq=3,
                            window_type=SessionWindowType.PRE_OPEN,
                            open_time_ist=time(11, 15),
                            close_time_ist=time(11, 30),
                            session_site="DR",
                        ),
                        OverrideWindowInput(
                            window_seq=4,
                            window_type=SessionWindowType.NORMAL,
                            open_time_ist=time(11, 30),
                            close_time_ist=time(12, 30),
                            session_site="DR",
                        ),
                        OverrideWindowInput(
                            window_seq=5,
                            window_type=SessionWindowType.POST_CLOSE,
                            open_time_ist=time(12, 40),
                            close_time_ist=time(12, 50),
                            session_site="DR",
                        ),
                    ),
                ),
            ),
        )
        # On BSE in same bundle: 2024-05-18 closed holiday fixture + 2024-05-11 special weekend session
        bse_doc = _complete_annual_fixture(
            exchange="BSE",
            year=2024,
            records=(
                OfficialSessionRecordInput(
                    session_date=date(2024, 5, 18),
                    session_type=SessionType.CLOSED_HOLIDAY,
                    is_open=False,
                    verification_status=VerificationStatus.VERIFIED,
                    notes="Pytest BSE closed while NSE open",
                ),
                OfficialSessionRecordInput(
                    session_date=date(2024, 5, 11),
                    session_type=SessionType.SPECIAL_WEEKEND,
                    is_open=True,
                    verification_status=VerificationStatus.VERIFIED,
                    windows=(
                        OverrideWindowInput(
                            window_seq=1,
                            window_type=SessionWindowType.NORMAL,
                            open_time_ist=time(9, 15),
                            close_time_ist=time(15, 30),
                            session_site="PR",
                        ),
                    ),
                ),
            ),
        )
        res = ingest_official_calendar_bundle(
            factory,
            bundle=OfficialCalendarBundle(
                version_tag="pytest-nse-bse-isolated-v2",
                documents=(nse_doc, bse_doc),
                verified_by="pytest_fixture",
                verified_at=TEST_VERIFIED_AT,
            ),
            allow_test_fixtures=True,
        )
        assert res.version_seq == 2
        with session_scope(factory) as session:
            cal = load_versioned_exchange_calendar(session, version_seq=2)
            assert cal.is_trading_day("NSE", date(2024, 5, 18)) is True
            assert cal.is_trading_day("BSE", date(2024, 5, 18)) is False
            assert cal.is_trading_day("BSE", date(2024, 5, 11)) is True
            assert cal.is_trading_day("NSE", date(2024, 5, 11)) is False

            # Verify split PR/DR intraday gap behavior strictly rejects 10:30 IST switchover break
            assert (
                cal.is_timestamp_in_session(
                    "NSE",
                    datetime(2024, 5, 18, 9, 30, tzinfo=MARKET_TZ),
                    timeframe="15m",
                )
                is True
            )
            assert (
                cal.is_timestamp_in_session(
                    "NSE",
                    datetime(2024, 5, 18, 10, 30, tzinfo=MARKET_TZ),
                    timeframe="15m",
                )
                is False
            )
            assert (
                cal.is_timestamp_in_session(
                    "NSE",
                    datetime(2024, 5, 18, 12, 0, tzinfo=MARKET_TZ),
                    timeframe="15m",
                )
                is True
            )
    finally:
        engine.dispose()


def test_partial_year_and_incomplete_source_sets_remain_unpromoted_and_unactivatable(
    tmp_path: Path,
) -> None:
    engine, factory, _ = _alembic_upgrade(tmp_path, "partial_incomplete.db")
    try:
        base_doc = _complete_annual_fixture(exchange="NSE", year=2025)

        # 1. Partial-year coverage (Jan 1 - Jun 30 only) rejected under strict default mode
        partial_span = OfficialSourceDocument(
            **{
                **base_doc.__dict__,
                "coverage_start_date": date(2025, 1, 1),
                "coverage_end_date": date(2025, 6, 30),
                "records": (),
            }
        )
        with pytest.raises(CalendarCoverageError, match="does not cover full calendar year"):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(version_tag="partial-rej", documents=(partial_span,)),
                allow_test_fixtures=True,
            )

        # Even if explicitly allowed as partial draft (allow_partial_publication=True),
        # it MUST be persisted strictly as PARTIAL and NEVER activated!
        with pytest.raises(CalendarCoverageError, match="Cannot activate calendar version"):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(version_tag="partial-no-act", documents=(partial_span,)),
                allow_partial_publication=True,
                activate=True,
                allow_test_fixtures=True,
            )

        partial_res = ingest_official_calendar_bundle(
            factory,
            bundle=OfficialCalendarBundle(version_tag="partial-draft-v2", documents=(partial_span,)),
            allow_partial_publication=True,
            activate=False,
            allow_test_fixtures=True,
        )
        assert partial_res.activated is False
        assert partial_res.assessments[0].coverage_status == CoverageStatus.PARTIAL
        assert partial_res.assessments[0].is_complete_verified is False

        # Cannot activate the persisted partial version via activate_calendar_version!
        with pytest.raises(CalendarCoverageError, match="incomplete/unverified coverage"):
            activate_calendar_version(factory, target_version_seq=partial_res.version_seq)

        # Also cannot activate an unverified/partial version via create_calendar_version!
        with pytest.raises(CalendarCoverageError, match="incomplete/unverified coverage"):
            create_calendar_version(
                factory,
                version_tag="unver-activate-blocked",
                coverage_records=[
                    CoverageRecordInput(
                        exchange="NSE",
                        year=2025,
                        coverage_status=CoverageStatus.UNVERIFIED,
                    )
                ],
                activate=True,
            )

        # Also cannot activate existing Registry v1 via normal activation (non-rollback or without opt-in)
        with pytest.raises(CalendarCoverageError):
            activate_calendar_version(factory, target_version_seq=1)

        # 2. Incomplete source sets: UNAVAILABLE / AMBIGUOUS / missing special review / UNVERIFIED_WINDOW
        for label, bad_doc in (
            (
                "unavailable",
                OfficialSourceDocument(
                    **{**base_doc.__dict__, "classification": DocumentClassification.UNAVAILABLE}
                ),
            ),
            (
                "ambiguous",
                OfficialSourceDocument(
                    **{**base_doc.__dict__, "classification": DocumentClassification.AMBIGUOUS}
                ),
            ),
            (
                "no_special_review",
                OfficialSourceDocument(**{**base_doc.__dict__, "special_sessions_reviewed": False}),
            ),
            (
                "no_annual",
                OfficialSourceDocument(**{**base_doc.__dict__, "is_annual_schedule": False}),
            ),
            (
                "unverified_window",
                OfficialSourceDocument(
                    **{
                        **base_doc.__dict__,
                        "records": (
                            OfficialSessionRecordInput(
                                session_date=date(2025, 10, 21),
                                session_type=SessionType.UNVERIFIED_WINDOW,
                                is_open=True,
                                verification_status=VerificationStatus.UNVERIFIED,
                            ),
                        ),
                    }
                ),
            ),
        ):
            with pytest.raises(CalendarCoverageError):
                ingest_official_calendar_bundle(
                    factory,
                    bundle=OfficialCalendarBundle(
                        version_tag=f"incomplete-{label}",
                        documents=(bad_doc,),
                        intended_status_by_exchange_year={("NSE", 2025): CoverageStatus.COMPLETE},
                    ),
                    allow_partial_publication=True,
                    allow_test_fixtures=True,
                )

        # Active Registry v1 MUST remain untouched (NSE=unverified, BSE=partial, 0 complete years).
        with session_scope(factory) as session:
            active_ver = get_active_calendar_version(session)
            assert active_ver.version_seq == 1
            cal_v1 = load_versioned_exchange_calendar(session)
            with pytest.raises(CalendarCoverageError):
                cal_v1.is_trading_day("NSE", date(2025, 2, 26))
            with pytest.raises(CalendarCoverageError):
                cal_v1.is_trading_day("BSE", date(2025, 2, 26))
            assert SyntheticSampleCalendarAdapter().is_trading_day("SAMPLE", date(2025, 2, 26)) is True
    finally:
        engine.dispose()


def test_idempotent_repeated_ingestion_immutability_and_atomic_rollback(tmp_path: Path) -> None:
    engine, factory, _ = _alembic_upgrade(tmp_path, "idempotent_immut.db")
    try:
        doc = _complete_annual_fixture(exchange="NSE", year=2024)
        bundle = OfficialCalendarBundle(
            version_tag="pytest-idemp-v2",
            documents=(doc,),
            verified_by="pytest_fixture",
            verified_at=TEST_VERIFIED_AT,
        )
        r1 = ingest_official_calendar_bundle(factory, bundle=bundle, allow_test_fixtures=True)
        assert r1.version_seq == 2
        assert r1.idempotent_reuse is False

        # Repeat with identical bundle (same tag) -> idempotent reuse
        r2 = ingest_official_calendar_bundle(factory, bundle=bundle, allow_test_fixtures=True)
        assert r2.version_seq == 2
        assert r2.idempotent_reuse is True

        # Repeat with identical source data/manifest under new tag -> deduped idempotently
        bundle_retry_tag = OfficialCalendarBundle(
            version_tag="pytest-idemp-v2-retry",
            documents=(doc,),
            verified_by="pytest_fixture",
            verified_at=TEST_VERIFIED_AT,
        )
        r3 = ingest_official_calendar_bundle(
            factory, bundle=bundle_retry_tag, allow_test_fixtures=True
        )
        assert r3.version_seq == 2
        assert r3.idempotent_reuse is True

        # Same version_tag with DIFFERENT content raises CalendarConcurrencyError & rolls back cleanly
        doc_diff = _complete_annual_fixture(
            exchange="NSE",
            year=2024,
            circular_id="PYTEST-DIFF-2024",
            records=(
                OfficialSessionRecordInput(
                    session_date=date(2024, 3, 29),
                    session_type=SessionType.CLOSED_HOLIDAY,
                    is_open=False,
                ),
            ),
        )
        with session_scope(factory) as session:
            before_counts = (
                session.query(CalendarRegistryVersion).count(),
                session.query(ExchangeCalendarCoverage).count(),
                session.query(CalendarSessionOverride).count(),
                session.query(CalendarRegistryAuditLog).count(),
                session.get(CalendarRegistryState, 1).active_version_seq,
            )

        with pytest.raises(CalendarConcurrencyError, match="already exists with different"):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(
                    version_tag="pytest-idemp-v2",
                    documents=(doc_diff,),
                    verified_by="pytest_fixture",
                    verified_at=TEST_VERIFIED_AT,
                ),
                allow_test_fixtures=True,
            )

        # Failed ingestion with expected_active_version_seq mismatch also rolls back atomically
        with pytest.raises(CalendarConcurrencyError):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(
                    version_tag="pytest-cas-fail",
                    documents=(doc_diff,),
                    verified_by="pytest_fixture",
                    verified_at=TEST_VERIFIED_AT,
                ),
                expected_active_version_seq=999,
                allow_test_fixtures=True,
            )

        # Also test conflict when layering onto base_version_seq=2 without explicit supersession
        doc_conflict_base = _complete_annual_fixture(
            exchange="NSE",
            year=2024,
            circular_id="PYTEST-UNRELATED-NEW-DOC",
            records=(
                OfficialSessionRecordInput(
                    session_date=date(2024, 1, 26),
                    session_type=SessionType.NORMAL,
                    is_open=True,
                    windows=(
                        OverrideWindowInput(1, SessionWindowType.NORMAL, "09:15", "15:30"),
                    ),
                ),
            ),
        )
        with pytest.raises(CalendarDomainError, match="Conflict between base version 2"):
            ingest_official_calendar_bundle(
                factory,
                bundle=OfficialCalendarBundle(
                    version_tag="pytest-base-conflict",
                    documents=(doc_conflict_base,),
                    verified_by="pytest_fixture",
                    verified_at=TEST_VERIFIED_AT,
                ),
                base_version_seq=2,
                allow_test_fixtures=True,
            )

        with session_scope(factory) as session:
            after_counts = (
                session.query(CalendarRegistryVersion).count(),
                session.query(ExchangeCalendarCoverage).count(),
                session.query(CalendarSessionOverride).count(),
                session.query(CalendarRegistryAuditLog).count(),
                session.get(CalendarRegistryState, 1).active_version_seq,
            )
            assert after_counts == before_counts

            # Verify newly ingested immutable version rows reject Core/SQL mutations too.
            for stmt in (
                update(CalendarRegistryVersion)
                .where(CalendarRegistryVersion.version_seq == 2)
                .values(notes="tamper"),
                delete(CalendarSessionOverride).where(
                    CalendarSessionOverride.introduced_in_version_seq == 2
                ),
                delete(ExchangeCalendarCoverage).where(
                    ExchangeCalendarCoverage.version_seq == 2
                ),
            ):
                with pytest.raises(DatabaseError):
                    session.execute(stmt)
            session.rollback()
    finally:
        engine.dispose()


def test_verified_activation_and_explicit_rollback_to_v1_supported(tmp_path: Path) -> None:
    engine, factory, _ = _alembic_upgrade(tmp_path, "rollback_v1.db")
    try:
        doc = _complete_annual_fixture(exchange="NSE", year=2024)
        res = ingest_official_calendar_bundle(
            factory,
            bundle=OfficialCalendarBundle(
                version_tag="pytest-roll-v2",
                documents=(doc,),
                verified_by="pytest_fixture",
                verified_at=TEST_VERIFIED_AT,
            ),
            activate=True,
            allow_test_fixtures=True,
        )
        assert res.version_seq == 2
        assert res.activated is True

        # Non-rollback / plain activation back to v1 fails closed; explicit rollback succeeds cleanly.
        with pytest.raises(CalendarCoverageError):
            activate_calendar_version(factory, target_version_seq=1)

        rolled = activate_calendar_version(
            factory,
            target_version_seq=1,
            is_rollback=True,
            allow_unverified_rollback=True,
            reason="Test rollback to v1",
        )
        assert rolled.active_version_seq == 1
    finally:
        engine.dispose()
