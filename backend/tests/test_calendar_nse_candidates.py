"""Phase 4G-2 Step 4C tests for official NSE 2023-2025 candidate calendar ingestion.

Verifies the provenance-backed NSE 2023, 2024, and 2025 candidate JSON manifests,
document & hash validation, supersession chains, holiday/special-session resolution,
activation prohibition, registry immutability, rollback safety, API visibility, and
strict NSE/BSE/SAMPLE isolation without altering active Registry v1.
"""

from datetime import date, datetime, time, timezone
import json
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.exc import DatabaseError

from app.core.config import Settings
from app.database.session import make_engine, make_session_factory, session_scope
from app.main import create_app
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
    UnverifiedCalendarHorizonError,
)
from app.market_data.calendars import NSE_CANDIDATE_MANIFEST_PATHS
from app.models.tables import (
    CalendarRegistryAuditLog,
    CalendarRegistryState,
    CalendarRegistryVersion,
    CalendarSessionOverride,
    CalendarSessionWindow,
    ExchangeCalendarCoverage,
)
from app.services import (
    activate_calendar_version,
    get_active_calendar_version,
    ingest_candidate_manifest,
    ingest_official_calendar_bundle,
    load_candidate_manifest_bundle,
    load_versioned_exchange_calendar,
    verify_candidate_snapshot,
)

REPO_ROOT = Path(__file__).resolve().parents[2]


def _upgrade_fresh_db(tmp_path: Path, name: str = "step4c_candidates.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    return engine, make_session_factory(engine), url


def _load_manifest_json(year: int) -> dict:
    return json.loads(NSE_CANDIDATE_MANIFEST_PATHS[year].read_text(encoding="utf-8"))


def test_nse_2023_candidate_manifest_ingestion_and_bakri_id_modification(tmp_path: Path) -> None:
    engine, factory, _ = _upgrade_fresh_db(tmp_path, "cand_2023.db")
    try:
        mpath = NSE_CANDIDATE_MANIFEST_PATHS[2023]
        res = ingest_candidate_manifest(
            factory,
            manifest_path=mpath,
            expected_active_version_seq=1,
            activate=False,
        )
        assert res.version_seq == 2
        assert res.version_tag == "nse-cm-2023-candidate-v2"
        assert res.activated is False
        assert res.idempotent_reuse is False
        assert len(res.assessments) == 1
        assert res.assessments[0].exchange == "NSE"
        assert res.assessments[0].year == 2023
        assert res.assessments[0].coverage_status == CoverageStatus.COMPLETE

        info = verify_candidate_snapshot(factory, manifest_path=mpath, version_seq=2)
        assert info["active_version_seq_unchanged"] == 1
        assert info["trading_holiday_count"] == 15
        assert info["special_session_count"] == 1
        assert info["modified_holiday_count"] == 3
        assert info["cross_exchange_isolated"] is True
        assert info["next_year_fail_closed"] is True

        with session_scope(factory) as session:
            # Active Registry v1 must remain completely untouched.
            active_ver = get_active_calendar_version(session)
            assert active_ver.version_seq == 1
            cal_active = load_versioned_exchange_calendar(session)
            with pytest.raises(CalendarCoverageError):
                cal_active.is_trading_day("NSE", date(2023, 6, 28))

            # Candidate v2 enforces 2023-06-28 -> 2023-06-29 swap, Nov 12 Muhurat, and DR runs.
            cal_v2 = load_versioned_exchange_calendar(session, version_seq=2)
            assert cal_v2.is_trading_day("NSE", date(2023, 6, 28)) is True
            s_0628 = cal_v2.resolve_session("NSE", date(2023, 6, 28), require_verified_windows=True)
            assert s_0628.session_type == SessionType.NORMAL
            assert s_0628.circular_id == "NSE/CMTR/57285"

            assert cal_v2.is_trading_day("NSE", date(2023, 6, 29)) is False
            s_0629 = cal_v2.resolve_session("NSE", date(2023, 6, 29))
            assert s_0629.session_type == SessionType.CLOSED_HOLIDAY
            assert s_0629.circular_id == "NSE/CMTR/57285"

            # Sunday Nov 12 Muhurat session (18:15-19:15 IST normal market)
            assert cal_v2.is_trading_day("NSE", date(2023, 11, 12)) is True
            s_muh = cal_v2.resolve_session("NSE", date(2023, 11, 12), require_verified_windows=True)
            assert s_muh.session_type == SessionType.MUHURAT
            assert s_muh.circular_id == "NSE/CMTR/59124"
            assert s_muh.session_open_ist == time(18, 15)
            assert s_muh.session_close_ist == time(19, 15)
            assert (
                cal_v2.is_timestamp_in_session(
                    "NSE", datetime(2023, 11, 12, 18, 30, tzinfo=MARKET_TZ), timeframe="15m"
                )
                is True
            )
            assert (
                cal_v2.is_timestamp_in_session(
                    "NSE", datetime(2023, 11, 12, 10, 30, tzinfo=MARKET_TZ), timeframe="15m"
                )
                is False
            )

            # Saturday DR mocks remain closed; Mon-Tue DR runs & Wed Mar 15 PR recovery execute at normal hours.
            assert cal_v2.is_trading_day("NSE", date(2023, 3, 11)) is False
            assert cal_v2.is_trading_day("NSE", date(2023, 9, 9)) is False
            s_dr = cal_v2.resolve_session("NSE", date(2023, 3, 13), require_verified_windows=True)
            assert s_dr.is_open is True
            assert s_dr.normal_windows[0].session_site == "DR"
            s_pr = cal_v2.resolve_session("NSE", date(2023, 3, 15), require_verified_windows=True)
            assert s_pr.is_open is True
            assert s_pr.normal_windows[0].session_site == "PR"

            # 2023 trading-day count across full year: 365 - 105 weekend days + 1 Muhurat - 15 holidays = 246
            yr_range = cal_v2.resolve_session_range("NSE", date(2023, 1, 1), date(2023, 12, 31))
            assert len(yr_range.trading_dates) == 246
    finally:
        engine.dispose()


def test_nse_2024_candidate_manifest_ingestion_supersession_and_split_sessions(
    tmp_path: Path,
) -> None:
    engine, factory, _ = _upgrade_fresh_db(tmp_path, "cand_2024.db")
    try:
        mpath = NSE_CANDIDATE_MANIFEST_PATHS[2024]
        res = ingest_candidate_manifest(
            factory,
            manifest_path=mpath,
            expected_active_version_seq=1,
            activate=False,
        )
        assert res.version_seq == 2
        assert res.version_tag == "nse-cm-2024-candidate-v1"
        assert res.activated is False

        info = verify_candidate_snapshot(factory, manifest_path=mpath, version_seq=2)
        assert info["active_version_seq_unchanged"] == 1
        assert info["trading_holiday_count"] == 16
        assert info["special_session_count"] == 4
        assert info["modified_holiday_count"] == 5

        with session_scope(factory) as session:
            assert get_active_calendar_version(session).version_seq == 1
            cal = load_versioned_exchange_calendar(session, version_seq=2)

            # Jan 20, 2024 Saturday regular PR trading session (MSD/59999/60300/60318 superseded by MSD/60340)
            s_0120 = cal.resolve_session("NSE", date(2024, 1, 20), require_verified_windows=True)
            assert s_0120.is_open is True
            assert s_0120.session_type == SessionType.SPECIAL_WEEKEND
            assert s_0120.circular_id == "NSE/MSD/60340"
            assert s_0120.is_split_session is False
            assert s_0120.session_open_ist == time(9, 15)
            assert s_0120.session_close_ist == time(15, 30)
            assert s_0120.normal_windows[0].session_site == "PR"
            assert (
                cal.is_timestamp_in_session(
                    "NSE", datetime(2024, 1, 20, 14, 0, tzinfo=MARKET_TZ), timeframe="15m"
                )
                is True
            )

            # Ad-hoc 2024 closures: Jan 22 NI Act, May 20 Lok Sabha, Nov 20 Assembly Elections
            for d_closed, exp_cid in (
                (date(2024, 1, 22), "NSE/CMTR/60338"),
                (date(2024, 5, 20), "NSE/CMTR/61518"),
                (date(2024, 11, 20), "NSE/CMTR/64960"),
            ):
                sess = cal.resolve_session("NSE", d_closed)
                assert sess.is_open is False
                assert sess.session_type == SessionType.CLOSED_HOLIDAY
                assert sess.circular_id == exp_cid

            # Saturday PR->DR split sessions on Mar 02 & May 18 reject switchover break 10:30 IST
            for d_split, exp_cid in (
                (date(2024, 3, 2), "NSE/MSD/60677"),
                (date(2024, 5, 18), "NSE/MSD/61893"),
            ):
                sess = cal.resolve_session("NSE", d_split, require_verified_windows=True)
                assert sess.is_open is True
                assert sess.session_type == SessionType.SPECIAL_WEEKEND
                assert sess.is_split_session is True
                assert sess.circular_id == exp_cid
                assert (
                    cal.is_timestamp_in_session(
                        "NSE", datetime(2024, d_split.month, d_split.day, 9, 30, tzinfo=MARKET_TZ), timeframe="15m"
                    )
                    is True
                )
                assert (
                    cal.is_timestamp_in_session(
                        "NSE", datetime(2024, d_split.month, d_split.day, 10, 30, tzinfo=MARKET_TZ), timeframe="15m"
                    )
                    is False
                )
                assert (
                    cal.is_timestamp_in_session(
                        "NSE", datetime(2024, d_split.month, d_split.day, 12, 0, tzinfo=MARKET_TZ), timeframe="15m"
                    )
                    is True
                )

            # Fri Nov 01 Muhurat open 18:00-19:00 IST only
            s_1101 = cal.resolve_session("NSE", date(2024, 11, 1), require_verified_windows=True)
            assert s_1101.session_type == SessionType.MUHURAT
            assert s_1101.circular_id == "NSE/CMTR/64628"
            assert (
                cal.is_timestamp_in_session(
                    "NSE", datetime(2024, 11, 1, 11, 0, tzinfo=MARKET_TZ), timeframe="15m"
                )
                is False
            )
            assert (
                cal.is_timestamp_in_session(
                    "NSE", datetime(2024, 11, 1, 18, 30, tzinfo=MARKET_TZ), timeframe="15m"
                )
                is True
            )

            # Leap year 2024: 366 - 104 weekend days + 3 open Saturdays - 16 weekday holidays = 249 trading days
            yr_range = cal.resolve_session_range("NSE", date(2024, 1, 1), date(2024, 12, 31))
            assert len(yr_range.trading_dates) == 249

            # Confirm superseded MSD docs were audited and excluded from active overrides
            audit = session.scalar(
                select(CalendarRegistryAuditLog).where(
                    CalendarRegistryAuditLog.version_seq == 2,
                    CalendarRegistryAuditLog.action == "version_created",
                )
            )
            assert audit is not None
            payload = json.loads(audit.payload_json)
            sup_docs = [d["circular_id"] for d in payload["documents"] if d["classification"] == "superseded"]
            assert sorted(sup_docs) == ["NSE/MSD/59999", "NSE/MSD/60300", "NSE/MSD/60318"]
    finally:
        engine.dispose()


def test_nse_2025_candidate_manifest_ingestion_and_budget_muhurat_sessions(
    tmp_path: Path,
) -> None:
    engine, factory, _ = _upgrade_fresh_db(tmp_path, "cand_2025.db")
    try:
        mpath = NSE_CANDIDATE_MANIFEST_PATHS[2025]
        res = ingest_candidate_manifest(
            factory,
            manifest_path=mpath,
            expected_active_version_seq=1,
            activate=False,
        )
        assert res.version_seq == 2
        assert res.version_tag == "nse-cm-2025-candidate-v1"
        assert res.activated is False

        info = verify_candidate_snapshot(factory, manifest_path=mpath, version_seq=2)
        assert info["active_version_seq_unchanged"] == 1
        assert info["trading_holiday_count"] == 13
        assert info["special_session_count"] == 2
        assert info["modified_holiday_count"] == 1

        with session_scope(factory) as session:
            cal = load_versioned_exchange_calendar(session, version_seq=2)

            # Union Budget Saturday Feb 01, 2025 (09:15-15:30 IST regular hours)
            s_budget = cal.resolve_session("NSE", date(2025, 2, 1), require_verified_windows=True)
            assert s_budget.is_open is True
            assert s_budget.session_type == SessionType.SPECIAL_WEEKEND
            assert s_budget.circular_id == "NSE/CMTR/65729"
            assert (
                cal.is_timestamp_in_session(
                    "NSE", datetime(2025, 2, 1, 11, 30, tzinfo=MARKET_TZ), timeframe="15m"
                )
                is True
            )

            # Afternoon Diwali Muhurat Tue Oct 21, 2025 (13:45-14:45 IST)
            s_muh = cal.resolve_session("NSE", date(2025, 10, 21), require_verified_windows=True)
            assert s_muh.session_type == SessionType.MUHURAT
            assert s_muh.circular_id == "NSE/CMTR/70319"
            assert s_muh.session_open_ist == time(13, 45)
            assert s_muh.session_close_ist == time(14, 45)
            assert (
                cal.is_timestamp_in_session(
                    "NSE", datetime(2025, 10, 21, 14, 0, tzinfo=MARKET_TZ), timeframe="15m"
                )
                is True
            )
            assert (
                cal.is_timestamp_in_session(
                    "NSE", datetime(2025, 10, 21, 10, 0, tzinfo=MARKET_TZ), timeframe="15m"
                )
                is False
            )

            # Unannounced Sep 18-19, 2025 live DR run & Mar 08 Saturday mock closure
            assert cal.is_trading_day("NSE", date(2025, 3, 8)) is False
            s_dr = cal.resolve_session("NSE", date(2025, 9, 18), require_verified_windows=True)
            assert s_dr.normal_windows[0].session_site == "DR"

            # 2025: 365 - 104 weekend days + 1 Union Budget Sat - 13 weekday holidays = 249 trading days
            yr_range = cal.resolve_session_range("NSE", date(2025, 1, 1), date(2025, 12, 31))
            assert len(yr_range.trading_dates) == 249
    finally:
        engine.dispose()


def test_candidate_validation_rejects_hash_mismatch_missing_evidence_conflicts_and_duplicates(
    tmp_path: Path,
) -> None:
    engine, factory, _ = _upgrade_fresh_db(tmp_path, "cand_rejections.db")
    try:
        base_2023 = _load_manifest_json(2023)

        # 1. Hash mismatch rejection when raw bytes do not match declared circular SHA-256
        with pytest.raises(CalendarDomainError, match="SHA-256 mismatch"):
            load_candidate_manifest_bundle(
                NSE_CANDIDATE_MANIFEST_PATHS[2023],
                raw_artifacts_by_circular_id={"NSE/CMTR/54757": b"%PDF-1.4 TAMPERED\n"},
            )

        # 2. Missing official source documents rejected fail closed
        missing_docs = dict(base_2023)
        missing_docs["official_source_documents"] = []
        p_missing = tmp_path / "missing_docs.json"
        p_missing.write_text(json.dumps(missing_docs), encoding="utf-8")
        with pytest.raises(CalendarCoverageError, match="no official_source_documents"):
            ingest_candidate_manifest(factory, manifest_path=p_missing)

        # 3. Missing annual schedule rejected fail closed
        no_annual = json.loads(json.dumps(base_2023))
        no_annual["official_source_documents"][0]["is_annual_schedule"] = False
        p_no_ann = tmp_path / "no_annual.json"
        p_no_ann.write_text(json.dumps(no_annual), encoding="utf-8")
        with pytest.raises(CalendarCoverageError, match="Missing verified annual"):
            ingest_candidate_manifest(factory, manifest_path=p_no_ann)

        # 4. Duplicate circular_id rejected
        dup_src = json.loads(json.dumps(base_2023))
        dup_doc = json.loads(json.dumps(dup_src["official_source_documents"][1]))
        dup_doc["records"] = []
        dup_src["official_source_documents"].append(dup_doc)
        p_dup = tmp_path / "dup_src.json"
        p_dup.write_text(json.dumps(dup_src), encoding="utf-8")
        with pytest.raises(CalendarDomainError, match="Duplicate source document circular_id"):
            ingest_candidate_manifest(factory, manifest_path=p_dup)

        # 5. Conflicting holiday modification WITHOUT explicit supersession rejected
        no_sup = json.loads(json.dumps(base_2023))
        no_sup["official_source_documents"][1]["supersedes_circular_ids"] = []
        p_no_sup = tmp_path / "no_sup.json"
        p_no_sup.write_text(json.dumps(no_sup), encoding="utf-8")
        with pytest.raises(CalendarDomainError, match="Conflicting un-superseded"):
            ingest_candidate_manifest(factory, manifest_path=p_no_sup)

        # 6. Orphan wholly-superseded document in 2024 rejected if not referenced by replacement
        bad_2024 = _load_manifest_json(2024)
        bad_2024["official_source_documents"][4]["supersedes_circular_ids"] = [
            "NSE/MSD/59999",
            "NSE/MSD/60300",
        ]  # omitted NSE/MSD/60318
        p_orphan = tmp_path / "orphan_sup.json"
        p_orphan.write_text(json.dumps(bad_2024), encoding="utf-8")
        with pytest.raises(CalendarCoverageError, match="Superseded documents lack replacement"):
            ingest_candidate_manifest(factory, manifest_path=p_orphan)

        # 7. Corrupt summary section mismatched against resolved documents rejected
        bad_sum = json.loads(json.dumps(base_2023))
        bad_sum["trading_holidays"].pop()
        p_bad_sum = tmp_path / "bad_sum.json"
        p_bad_sum.write_text(json.dumps(bad_sum), encoding="utf-8")
        with pytest.raises(CalendarDomainError, match="disagree with resolved CLOSED_HOLIDAY"):
            ingest_candidate_manifest(factory, manifest_path=p_bad_sum)

        # 8. Test fixture sneaking into official candidate manifest rejected
        sneak_fix = json.loads(json.dumps(base_2023))
        sneak_fix["official_source_documents"][0]["is_test_fixture"] = True
        p_fix = tmp_path / "sneak_fixture.json"
        p_fix.write_text(json.dumps(sneak_fix), encoding="utf-8")
        with pytest.raises(CalendarDomainError, match="Test fixture document rejected"):
            ingest_candidate_manifest(factory, manifest_path=p_fix)

        # 9. Synthetic SAMPLE exchange inside manifest rejected
        sample_m = json.loads(json.dumps(base_2023))
        sample_m["exchange"] = "SAMPLE"
        p_samp = tmp_path / "sample_m.json"
        p_samp.write_text(json.dumps(sample_m), encoding="utf-8")
        with pytest.raises(SyntheticCalendarIsolationError):
            ingest_candidate_manifest(factory, manifest_path=p_samp)
    finally:
        engine.dispose()


def test_all_three_candidates_preserve_v1_prevent_accidental_activation_and_enforce_immutability(
    tmp_path: Path,
) -> None:
    engine, factory, url = _upgrade_fresh_db(tmp_path, "cand_all_three.db")
    try:
        # Attempt to auto-activate via ingest_candidate_manifest MUST fail closed immediately
        with pytest.raises(CalendarCoverageError, match="forbids automatic activation"):
            ingest_candidate_manifest(
                factory,
                manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
                activate=True,
            )

        # Manifest pre-declaring candidate_status='active' rejected
        active_decl = _load_manifest_json(2023)
        active_decl["candidate_status"] = "active"
        p_act = tmp_path / "active_decl.json"
        p_act.write_text(json.dumps(active_decl), encoding="utf-8")
        with pytest.raises(CalendarCoverageError, match="pre-declare active"):
            ingest_candidate_manifest(factory, manifest_path=p_act)

        # Ingest all three NSE 2023-2025 candidates safely with activate=False
        seqs: dict[int, int] = {}
        for yr in (2023, 2024, 2025):
            r1 = ingest_candidate_manifest(
                factory,
                manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[yr],
                expected_active_version_seq=1,
                activate=False,
            )
            r2 = ingest_candidate_manifest(
                factory,
                manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[yr],
                expected_active_version_seq=1,
                activate=False,
            )
            assert r1.activated is False
            assert r2.idempotent_reuse is True
            assert r2.version_seq == r1.version_seq
            seqs[yr] = r1.version_seq

        assert seqs == {2023: 2, 2024: 3, 2025: 4}

        with session_scope(factory) as session:
            # Active Registry v1 MUST be preserved untouched!
            state = session.get(CalendarRegistryState, 1)
            assert state is not None
            assert state.active_version_seq == 1
            active = get_active_calendar_version(session)
            assert active.version_tag == "cal-v1-initial-unverified-seed"

            # NSE 2026 & BSE 2023-2026 remain fail closed on active v1; SAMPLE stays isolated
            cal_v1 = load_versioned_exchange_calendar(session)
            for dt in (date(2023, 6, 28), date(2024, 1, 20), date(2025, 2, 1), date(2026, 2, 1)):
                with pytest.raises(CalendarCoverageError):
                    cal_v1.is_trading_day("NSE", dt)
            for dt in (date(2023, 6, 28), date(2024, 1, 20), date(2025, 2, 1), date(2026, 1, 15)):
                with pytest.raises(CalendarCoverageError):
                    cal_v1.is_trading_day("BSE", dt)
            assert SyntheticSampleCalendarAdapter().is_trading_day("SAMPLE", date(2026, 1, 15)) is True

            # Verify immutable triggers block UPDATE/DELETE on ingested candidate versions
            for stmt in (
                update(CalendarRegistryVersion)
                .where(CalendarRegistryVersion.version_seq == 2)
                .values(notes="tamper"),
                delete(ExchangeCalendarCoverage).where(ExchangeCalendarCoverage.version_seq == 3),
                delete(CalendarSessionOverride).where(
                    CalendarSessionOverride.introduced_in_version_seq == 4
                ),
                delete(CalendarSessionWindow).where(
                    CalendarSessionWindow.introduced_in_version_seq == 2
                ),
            ):
                with pytest.raises(DatabaseError):
                    session.execute(stmt)
            session.rollback()

        # Verify read-only Calendar API reports v1 ACTIVE and v2..v4 INACTIVE candidates
        client = TestClient(
            create_app(
                settings=Settings(database_url=url, api_token="step4c-api-tok"),
                engine=engine,
                auto_create_schema=False,
            )
        )
        headers = {"Authorization": "Bearer step4c-api-tok"}
        r_status = client.get("/api/v1/calendar/status", headers=headers)
        assert r_status.status_code == 200
        status_body = r_status.json()
        assert status_body["active_version_seq"] == 1
        assert status_body["active_version_tag"] == "cal-v1-initial-unverified-seed"
        by_exch_active = {e["exchange"]: e for e in status_body["exchanges"]}
        assert by_exch_active["NSE"]["overall_status"] == "unverified"
        assert by_exch_active["NSE"]["complete_years"] == []
        assert by_exch_active["BSE"]["overall_status"] == "partial"

        r_versions = client.get("/api/v1/calendar/versions", headers=headers)
        assert r_versions.status_code == 200
        versions = {v["version_seq"]: v for v in r_versions.json()}
        assert versions[1]["is_active"] is True
        assert all(versions[s]["is_active"] is False for s in (2, 3, 4))
        assert {e["exchange"]: e for e in versions[2]["exchanges"]}["NSE"]["complete_years"] == [2023]
        assert {e["exchange"]: e for e in versions[3]["exchanges"]}["NSE"]["complete_years"] == [2024]
        assert {e["exchange"]: e for e in versions[4]["exchanges"]}["NSE"]["complete_years"] == [2025]

        # Test explicit operator rollback safety in isolated DB after a single candidate test activation
        act_test = activate_calendar_version(
            factory,
            target_version_seq=4,
            expected_active_version_seq=1,
            activated_by="pytest_operator",
            reason="Isolated rollback verification only",
        )
        assert act_test.active_version_seq == 4
        with pytest.raises(CalendarCoverageError):
            activate_calendar_version(factory, target_version_seq=1)
        rolled = activate_calendar_version(
            factory,
            target_version_seq=1,
            is_rollback=True,
            allow_unverified_rollback=True,
            activated_by="pytest_operator",
            reason="Restore v1 baseline",
        )
        assert rolled.active_version_seq == 1
    finally:
        engine.dispose()
