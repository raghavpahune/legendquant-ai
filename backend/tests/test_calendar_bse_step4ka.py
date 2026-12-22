"""Phase 4G-2 Step 4K-A tests for BSE 2023-2025 candidates and dual-exchange consolidation.

Verifies official BSE 2023, 2024, and 2025 candidate JSON manifests, HTML/URL/hash
provenance, supersession DAG, weekend/holiday separation, normal/DR/split/Muhurat
session windows, Commodity/EGR-only date exclusion on Equity holidays, registry
version isolation, consolidated NSE+BSE 2023-2025 candidate creation/parity, and
runtime DB v1..v10 invariants without activating any version or modifying v1..v6.
"""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, time, timezone
import hashlib
import json
from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import delete, select, update
from sqlalchemy.exc import DatabaseError

from app.core.config import Settings
from app.database.session import make_engine, make_session_factory, session_scope
from app.execution.live_disabled import live_order_routing_enabled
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
from app.market_data.calendars import (
    BSE_CANDIDATE_MANIFEST_PATHS,
    NSE_CANDIDATE_MANIFEST_PATHS,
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
from app.services.calendar_ingestion import (
    OfficialCalendarBundle,
    ingest_candidate_manifest,
    ingest_official_calendar_bundle,
    load_candidate_manifest_bundle,
    verify_candidate_snapshot,
)
from app.services.calendar_registry import (
    compute_calendar_manifest_sha256,
    get_active_calendar_version,
    invalidate_calendar_cache,
    load_calendar_snapshot,
    load_versioned_exchange_calendar,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE_DB_PATH = REPO_ROOT / "data" / "legendquant.db"

DUAL_CONSOLIDATED_TAG = "nse-bse-2023-2025-consolidated-v1"
VERIFIED_BY_BSE = "step4i_step4ka_verification"
VERIFIED_AT_BSE = datetime(2026, 12, 20, 12, 25, tzinfo=timezone.utc)

EXPECTED_BSE_2023_SHA = "d7f82958a699bd33ba8c9f53a69e1073ddaaf3dc333b2212d9dc94d146841042"
EXPECTED_BSE_2024_SHA = "538664042bf5fc299e4b5020101901df17540db7d9a1c96c925eadc3fc520ce3"
EXPECTED_BSE_2025_SHA = "01ca789eb18b385c060e9533096e771e1339ebe5ae7a298864caf344aa09af6c"
EXPECTED_DUAL_V10_SHA = "221de7980fa60ec9cd6f6f0c13cf6ecfbc0991de4bda545a6b4304fcefb4ffc9"
EXPECTED_DUAL_V10_BUNDLE_SHA = "ceb7b5b9ea7fa8214eff9e372419baff693d6136e9c6c513b2f0f052bfe329bd"

EXPECTED_HISTORICAL_SHAS = {
    1: ("cal-v1-initial-unverified-seed", None, "bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0"),
    2: ("nse-cm-2023-candidate-v1", 1, "ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60"),
    3: ("nse-cm-2024-candidate-v1", 1, "9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f"),
    4: ("nse-cm-2025-candidate-v1", 1, "49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689"),
    5: ("nse-cm-2023-candidate-v2", 2, "cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb"),
    6: ("nse-cm-2023-2025-consolidated-v1", 1, "276c4017376964a719cd3df0379c9b3769c871e9584b25a215b317a821aad1c4"),
}

EXPECTED_BSE_TRADING_HOLIDAYS: dict[int, dict[str, tuple[str, str]]] = {
    2023: {
        "2023-01-26": ("Republic Day", "20221208-31"),
        "2023-03-07": ("Holi", "20221208-31"),
        "2023-03-30": ("Ram Navami", "20221208-31"),
        "2023-04-04": ("Mahavir Jayanti", "20221208-31"),
        "2023-04-07": ("Good Friday", "20221208-31"),
        "2023-04-14": ("Dr. Baba Saheb Ambedkar Jayanti", "20221208-31"),
        "2023-05-01": ("Maharashtra Day", "20221208-31"),
        "2023-06-29": ("Bakri Eid", "20230627-2"),
        "2023-08-15": ("Independence Day", "20221208-31"),
        "2023-09-19": ("Ganesh Chaturthi", "20221208-31"),
        "2023-10-02": ("Mahatma Gandhi Jayanti", "20221208-31"),
        "2023-10-24": ("Dussehra", "20221208-31"),
        "2023-11-14": ("Diwali Balipratipada", "20221208-31"),
        "2023-11-27": ("Gurunanak Jayanti", "20221208-31"),
        "2023-12-25": ("Christmas", "20221208-31"),
    },
    2024: {
        "2024-01-22": ("Negotiable Instruments Act", "20240119-39"),
        "2024-01-26": ("Republic Day", "20231212-40"),
        "2024-03-08": ("Mahashivratri", "20231212-40"),
        "2024-03-25": ("Holi", "20231212-40"),
        "2024-03-29": ("Good Friday", "20231212-40"),
        "2024-04-11": ("Id-Ul-Fitr", "20231212-40"),
        "2024-04-17": ("Ram Navami", "20231212-40"),
        "2024-05-01": ("Maharashtra Day", "20231212-40"),
        "2024-05-20": ("General Election", "20240408-25"),
        "2024-06-17": ("Bakri Id", "20231212-40"),
        "2024-07-17": ("Muharram", "20231212-40"),
        "2024-08-15": ("Independence Day", "20231212-40"),
        "2024-10-02": ("Mahatma Gandhi Jayanti", "20231212-40"),
        "2024-11-15": ("Gurunanak Jayanti", "20231212-40"),
        "2024-11-20": ("Assembly General Elections", "20241108-19"),
        "2024-12-25": ("Christmas", "20231212-40"),
    },
    2025: {
        "2025-02-26": ("Mahashivratri", "20241213-30"),
        "2025-03-14": ("Holi", "20241213-30"),
        "2025-03-31": ("Id-Ul-Fitr", "20241213-30"),
        "2025-04-10": ("Shri Mahavir Jayanti", "20241213-30"),
        "2025-04-14": ("Dr. Baba Saheb Ambedkar Jayanti", "20241213-30"),
        "2025-04-18": ("Good Friday", "20241213-30"),
        "2025-05-01": ("Maharashtra Day", "20241213-30"),
        "2025-08-15": ("Independence Day", "20241213-30"),
        "2025-08-27": ("Ganesh Chaturthi", "20241213-30"),
        "2025-10-02": ("Mahatma Gandhi Jayanti/Dussehra", "20241213-30"),
        "2025-10-22": ("Diwali Balipratipada", "20241213-30"),
        "2025-11-05": ("Prakash Gurpurb", "20241213-30"),
        "2025-12-25": ("Christmas", "20241213-30"),
    },
}


def _upgrade_temp_db(tmp_path: Path, name: str = "step4ka_bse.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    return db_path, url, engine, make_session_factory(engine)


def _assert_year_open_count(cal, exchange: str, year: int) -> tuple[int, int]:
    cur, end = date(year, 1, 1), date(year, 12, 31)
    open_cnt = closed_cnt = 0
    while cur <= end:
        sess = cal.resolve_session(exchange, cur, require_verified_windows=True)
        if sess.is_open:
            assert sess.normal_windows, f"Missing normal windows on open session {exchange} {cur}"
            open_cnt += 1
        else:
            closed_cnt += 1
        cur = date.fromordinal(cur.toordinal() + 1)
    return open_cnt, closed_cnt


def test_bse_candidate_manifests_schema_provenance_urls_and_rejection_guards(tmp_path: Path) -> None:
    """Validate BSE 2023-2025 manifests, official BSE URLs, hash verification, and rejection gates."""
    assert sorted(BSE_CANDIDATE_MANIFEST_PATHS.keys()) == [2023, 2024, 2025]
    raw_dir = Path(
        r"C:\Users\Lenovo\.gemini\antigravity\brain\ff5712c5-68f1-4ee6-9c45-8bfc7deb05c6\scratch\official_docs_step4i\bse_notices"
    )
    raw_by_cid = {p.stem: p for p in raw_dir.glob("*.html")} if raw_dir.is_dir() else None

    for yr, mpath in BSE_CANDIDATE_MANIFEST_PATHS.items():
        manifest = json.loads(mpath.read_text(encoding="utf-8"))
        assert manifest["exchange"] == "BSE"
        assert manifest["timezone"] == "Asia/Kolkata"
        assert manifest["calendar_year"] == yr
        assert manifest["candidate_status"] == "candidate_subject_to_validation"
        assert manifest["unresolved_evidence"], "Expected non-blocking attachment notes recorded"

        weekend_dates = {w["date"] for w in manifest["weekend_holidays"]}
        trading_dates = {t["date"] for t in manifest["trading_holidays"]}
        assert weekend_dates.isdisjoint(trading_dates), "weekend_holidays leaked into trading_holidays"
        assert trading_dates == set(EXPECTED_BSE_TRADING_HOLIDAYS[yr])

        for doc in manifest["official_source_documents"]:
            assert doc["document_format"] == "html"
            assert doc["source_url"].startswith(
                "https://beta.bseindia.com/markets/MarketInfo/DispNewNoticesCirculars.aspx?page="
            )
            assert len(doc["source_sha256"]) == 64
            assert doc["bytes"] > 0
            assert date.fromisoformat(doc["publication_date"]) <= date.fromisoformat(
                doc["retrieval_date"]
            )
            if raw_by_cid and doc["circular_id"] in raw_by_cid:
                assert hashlib.sha256(raw_by_cid[doc["circular_id"]].read_bytes()).hexdigest() == doc["source_sha256"]

        payload, bundle, prepared = load_candidate_manifest_bundle(
            mpath, raw_artifacts_by_circular_id=raw_by_cid
        )
        assert bundle.verified_by == VERIFIED_BY_BSE
        assert bundle.verified_at == VERIFIED_AT_BSE
        assert prepared.assessments[0].coverage_status == CoverageStatus.COMPLETE
        if yr == 2023:
            assert prepared.manifest_sha256 == EXPECTED_BSE_2023_SHA
        elif yr == 2024:
            assert prepared.manifest_sha256 == EXPECTED_BSE_2024_SHA
        elif yr == 2025:
            assert prepared.manifest_sha256 == EXPECTED_BSE_2025_SHA

    # Tampered raw artifact must fail hash check
    with pytest.raises(CalendarDomainError, match="SHA-256 mismatch"):
        load_candidate_manifest_bundle(
            BSE_CANDIDATE_MANIFEST_PATHS[2023],
            raw_artifacts_by_circular_id={"20221208-31": b"<html>TAMPERED</html>"},
        )

    # Unofficial host rejected
    bad_host = json.loads(BSE_CANDIDATE_MANIFEST_PATHS[2023].read_text(encoding="utf-8"))
    bad_host["official_source_documents"][0]["source_url"] = "https://unofficial.example.com/holiday"
    p_host = tmp_path / "bse_bad_host.json"
    p_host.write_text(json.dumps(bad_host), encoding="utf-8")
    with pytest.raises(CalendarDomainError, match="Unofficial source host"):
        load_candidate_manifest_bundle(p_host)

    # Orphan superseded circular in BSE 2024 must be rejected
    bad_sup = json.loads(BSE_CANDIDATE_MANIFEST_PATHS[2024].read_text(encoding="utf-8"))
    bad_sup["official_source_documents"][2]["supersedes_circular_ids"] = []
    p_sup = tmp_path / "bse_orphan_sup.json"
    p_sup.write_text(json.dumps(bad_sup), encoding="utf-8")
    with pytest.raises(CalendarCoverageError, match="Superseded documents lack replacement"):
        load_candidate_manifest_bundle(p_sup)

    # Misclassifying Commodity/EGR evening on 2024-04-17 without superseding 20231212-40 conflicts fail-closed
    bad_egr = json.loads(BSE_CANDIDATE_MANIFEST_PATHS[2024].read_text(encoding="utf-8"))
    bad_egr["official_source_documents"][8]["records"].append(
        {
            "session_date": "2024-04-17",
            "session_type": "normal",
            "is_open": True,
            "verification_status": "verified",
            "applicable_segments": ["Commodity Derivatives"],
            "windows": bad_egr["official_source_documents"][8]["records"][0]["windows"],
            "notes": "Injected non-Equity record on Ram Navami",
        }
    )
    p_egr = tmp_path / "bse_egr_leak.json"
    p_egr.write_text(json.dumps(bad_egr), encoding="utf-8")
    with pytest.raises(CalendarDomainError, match="Conflicting un-superseded"):
        load_candidate_manifest_bundle(p_egr)


def test_bse_2023_to_2025_isolated_ingestion_sessions_and_egr_exclusion(tmp_path: Path) -> None:
    """Ingest BSE 2023-2025 inactive candidates in isolated DB and verify all semantics and guards."""
    _, db_url, engine, factory = _upgrade_temp_db(tmp_path, "bse_isolated.db")
    try:
        # Auto-activation forbidden
        with pytest.raises(CalendarCoverageError, match="forbids automatic activation"):
            ingest_candidate_manifest(
                factory,
                manifest_path=BSE_CANDIDATE_MANIFEST_PATHS[2023],
                activate=True,
            )

        seqs = {}
        for yr in (2023, 2024, 2025):
            r1 = ingest_candidate_manifest(
                factory,
                manifest_path=BSE_CANDIDATE_MANIFEST_PATHS[yr],
                expected_active_version_seq=1,
                activate=False,
                created_by="pytest_step4ka",
            )
            r2 = ingest_candidate_manifest(
                factory,
                manifest_path=BSE_CANDIDATE_MANIFEST_PATHS[yr],
                expected_active_version_seq=1,
                activate=False,
                created_by="pytest_step4ka",
            )
            assert r1.activated is False and r2.idempotent_reuse is True and r2.version_seq == r1.version_seq
            seqs[yr] = r1.version_seq
            vinfo = verify_candidate_snapshot(
                factory, manifest_path=BSE_CANDIDATE_MANIFEST_PATHS[yr], version_seq=r1.version_seq
            )
            assert vinfo["active_version_seq_unchanged"] == 1
            assert vinfo["cross_exchange_isolated"] is True
            assert vinfo["next_year_fail_closed"] is True

        assert seqs == {2023: 2, 2024: 3, 2025: 4}

        with session_scope(factory) as s:
            assert get_active_calendar_version(s).version_seq == 1
            cal_v1 = load_versioned_exchange_calendar(s, cache=None)
            with pytest.raises(CalendarCoverageError):
                cal_v1.is_trading_day("BSE", date(2023, 6, 28))

            # BSE 2023
            cal23 = load_versioned_exchange_calendar(s, version_seq=2, cache=None)
            assert _assert_year_open_count(cal23, "BSE", 2023) == (246, 119)
            s_jun28 = cal23.resolve_session("BSE", date(2023, 6, 28), require_verified_windows=True)
            assert s_jun28.is_open is True and s_jun28.session_type == SessionType.NORMAL and s_jun28.circular_id == "20230627-2"
            assert cal23.resolve_session("BSE", date(2023, 6, 29)).session_type == SessionType.CLOSED_HOLIDAY
            assert cal23.resolve_session("BSE", date(2023, 5, 2), require_verified_windows=True).normal_windows[0].session_site == "DR"
            assert cal23.is_trading_day("BSE", date(2023, 5, 6)) is False
            assert cal23.is_trading_day("BSE", date(2023, 12, 30)) is False
            assert cal23.is_trading_day("BSE", date(2023, 12, 31)) is False
            s_muh23 = cal23.resolve_session("BSE", date(2023, 11, 12), require_verified_windows=True)
            assert s_muh23.session_type == SessionType.MUHURAT
            assert (s_muh23.session_open_ist, s_muh23.session_close_ist) == (time(18, 15), time(19, 15))

            # BSE 2024: verify Equity vs Commodity/EGR separation on 2024-04-17 and 2024-06-17
            cal24 = load_versioned_exchange_calendar(s, version_seq=3, cache=None)
            assert _assert_year_open_count(cal24, "BSE", 2024) == (249, 117)
            for eq_hol in (date(2024, 4, 17), date(2024, 6, 17), date(2024, 1, 22), date(2024, 5, 20), date(2024, 11, 20)):
                sess_hol = cal24.resolve_session("BSE", eq_hol)
                assert sess_hol.is_open is False and sess_hol.session_type == SessionType.CLOSED_HOLIDAY
            assert cal24.resolve_session("BSE", date(2024, 4, 18), require_verified_windows=True).normal_windows[0].session_site == "PR"
            assert cal24.resolve_session("BSE", date(2024, 6, 18), require_verified_windows=True).normal_windows[0].session_site == "DR"
            assert cal24.resolve_session("BSE", date(2024, 4, 29), require_verified_windows=True).normal_windows[0].session_site == "PR"
            assert cal24.resolve_session("BSE", date(2024, 1, 20), require_verified_windows=True).normal_windows[0].session_site == "PR"
            for sp_dt in (date(2024, 3, 2), date(2024, 5, 18)):
                sp = cal24.resolve_session("BSE", sp_dt, require_verified_windows=True)
                assert sp.is_split_session is True
                assert cal24.is_timestamp_in_session("BSE", datetime(2024, sp_dt.month, sp_dt.day, 10, 30, tzinfo=MARKET_TZ), timeframe="15m") is False
                assert cal24.is_timestamp_in_session("BSE", datetime(2024, sp_dt.month, sp_dt.day, 12, 0, tzinfo=MARKET_TZ), timeframe="15m") is True
            s_muh24 = cal24.resolve_session("BSE", date(2024, 11, 1), require_verified_windows=True)
            assert (s_muh24.session_open_ist, s_muh24.session_close_ist) == (time(18, 0), time(19, 0))

            # BSE 2025
            cal25 = load_versioned_exchange_calendar(s, version_seq=4, cache=None)
            assert _assert_year_open_count(cal25, "BSE", 2025) == (249, 116)
            s_bud = cal25.resolve_session("BSE", date(2025, 2, 1), require_verified_windows=True)
            assert s_bud.is_open is True and s_bud.circular_id == "20241223-12"
            s_muh25 = cal25.resolve_session("BSE", date(2025, 10, 21), require_verified_windows=True)
            assert (s_muh25.session_open_ist, s_muh25.session_close_ist) == (time(13, 45), time(14, 45))
            assert cal25.resolve_session("BSE", date(2025, 12, 26), require_verified_windows=True).normal_windows[0].session_site == "DR"
            assert cal25.is_trading_day("BSE", date(2025, 12, 27)) is False
            assert cal25.is_trading_day("BSE", date(2025, 12, 28)) is False
            assert cal25.is_trading_day("BSE", date(2025, 3, 29)) is False
            assert cal25.is_trading_day("BSE", date(2025, 12, 13)) is False

            # Immutability triggers reject UPDATE/DELETE
            for stmt in (
                update(CalendarRegistryVersion).where(CalendarRegistryVersion.version_seq == 2).values(notes="tamper"),
                delete(ExchangeCalendarCoverage).where(ExchangeCalendarCoverage.version_seq == 3),
                delete(CalendarSessionOverride).where(CalendarSessionOverride.introduced_in_version_seq == 4),
                delete(CalendarSessionWindow).where(CalendarSessionWindow.introduced_in_version_seq == 2),
            ):
                with pytest.raises(DatabaseError):
                    s.execute(stmt)
            s.rollback()
    finally:
        engine.dispose()
        invalidate_calendar_cache()


def test_dual_exchange_nse_bse_consolidation_isolated(tmp_path: Path) -> None:
    """Create consolidated NSE+BSE 2023-2025 inactive candidate atop NSE consolidated base."""
    _, db_url, engine, factory = _upgrade_temp_db(tmp_path, "dual_con_isolated.db")
    try:
        nse_docs = []
        for yr in (2023, 2024, 2025):
            nse_docs.extend(load_candidate_manifest_bundle(NSE_CANDIDATE_MANIFEST_PATHS[yr])[1].documents)
        nse_base = ingest_official_calendar_bundle(
            factory,
            bundle=OfficialCalendarBundle(
                version_tag="nse-cm-2023-2025-consolidated-v1",
                documents=tuple(nse_docs),
                intended_status_by_exchange_year={
                    ("NSE", 2023): CoverageStatus.COMPLETE,
                    ("NSE", 2024): CoverageStatus.COMPLETE,
                    ("NSE", 2025): CoverageStatus.COMPLETE,
                },
                verified_by="step4b_step4c_verification",
                verified_at=datetime(2026, 12, 20, 9, 30, tzinfo=timezone.utc),
            ),
            base_version_seq=1,
            expected_active_version_seq=1,
            activate=False,
            replace_base_exchange_years=True,
        )
        assert nse_base.version_seq == 2

        bse_docs = []
        for yr in (2023, 2024, 2025):
            bse_docs.extend(load_candidate_manifest_bundle(BSE_CANDIDATE_MANIFEST_PATHS[yr])[1].documents)
        dual_bundle = OfficialCalendarBundle(
            version_tag=DUAL_CONSOLIDATED_TAG,
            documents=tuple(bse_docs),
            intended_status_by_exchange_year={
                ("BSE", 2023): CoverageStatus.COMPLETE,
                ("BSE", 2024): CoverageStatus.COMPLETE,
                ("BSE", 2025): CoverageStatus.COMPLETE,
            },
            verified_by=VERIFIED_BY_BSE,
            verified_at=VERIFIED_AT_BSE,
            notes="Dual-exchange NSE+BSE 2023-2025 inactive consolidated candidate",
        )

        # Activation forbidden while 2026 NSE=unverified & BSE=partial
        with pytest.raises(CalendarCoverageError):
            ingest_official_calendar_bundle(
                factory,
                bundle=replace(dual_bundle, version_tag="dual-cannot-activate"),
                base_version_seq=nse_base.version_seq,
                replace_base_exchange_years=True,
                activate=True,
            )

        dual = ingest_official_calendar_bundle(
            factory,
            bundle=dual_bundle,
            base_version_seq=nse_base.version_seq,
            expected_active_version_seq=1,
            activate=False,
            replace_base_exchange_years=True,
            dedupe_by_source_digest=True,
        )
        assert dual.version_seq == 3
        assert dual.manifest_sha256 == EXPECTED_DUAL_V10_SHA
        assert dual.source_bundle_sha256 == EXPECTED_DUAL_V10_BUNDLE_SHA
        assert dual.activated is False
        assert dual.override_count == 193

        # Idempotent retry
        rep = ingest_official_calendar_bundle(
            factory,
            bundle=dual_bundle,
            base_version_seq=nse_base.version_seq,
            replace_base_exchange_years=True,
            activate=False,
        )
        assert rep.version_seq == 3 and rep.idempotent_reuse is True

        with session_scope(factory) as s:
            assert get_active_calendar_version(s).version_seq == 1
            cal = load_versioned_exchange_calendar(s, version_seq=3, cache=None)
            for yr, exp_open in ((2023, 246), (2024, 249), (2025, 249)):
                assert _assert_year_open_count(cal, "BSE", yr) == _assert_year_open_count(cal, "NSE", yr)
                cur, end = date(yr, 1, 1), date(yr, 12, 31)
                cnt = 0
                while cur <= end:
                    b_open = cal.is_trading_day("BSE", cur)
                    assert b_open == cal.is_trading_day("NSE", cur), f"Parity mismatch on {cur}"
                    if b_open:
                        cnt += 1
                    cur = date.fromordinal(cur.toordinal() + 1)
                assert cnt == exp_open

            # 2026 & 2027 remain fail-closed
            for exch, dt in (("NSE", date(2026, 1, 15)), ("BSE", date(2026, 1, 15))):
                with pytest.raises(CalendarCoverageError):
                    cal.resolve_session(exch, dt)
            for exch, dt in (("NSE", date(2027, 1, 4)), ("BSE", date(2027, 1, 4))):
                with pytest.raises(UnverifiedCalendarHorizonError):
                    cal.resolve_session(exch, dt)

        # Verify read-only Calendar API
        app = create_app(
            settings=Settings(database_url=db_url, api_token="step4ka-api-token"),
            auto_create_schema=False,
        )
        with TestClient(app) as client:
            headers = {"Authorization": "Bearer step4ka-api-token"}
            st = client.get("/api/v1/calendar/status", headers=headers).json()
            assert st["active_version_seq"] == 1
            assert st["live_trading_enabled"] is False
            det = client.get("/api/v1/calendar/versions/3", headers=headers).json()
            assert det["is_active"] is False
            assert det["parent_version_seq"] == 2
            ex_map = {e["exchange"]: e for e in det["exchanges"]}
            assert ex_map["NSE"]["complete_years"] == [2023, 2024, 2025]
            assert ex_map["NSE"]["unverified_years"] == [2026]
            assert ex_map["BSE"]["complete_years"] == [2023, 2024, 2025]
            assert ex_map["BSE"]["partial_years"] == [2026]
    finally:
        engine.dispose()
        invalidate_calendar_cache()


def test_step4ka_live_db_preserves_v1_to_v6_and_verifies_bse_and_v10() -> None:
    """Verify persisted runtime DB v1..v10 integrity, preservation of v1..v6, and dual v10 state."""
    assert live_order_routing_enabled() is False
    assert SyntheticSampleCalendarAdapter().is_trading_day("SAMPLE", date(2026, 1, 15)) is True

    if not LIVE_DB_PATH.exists():
        pytest.skip("Runtime data/legendquant.db not present in workspace")

    ro = sqlite3.connect(f"file:{LIVE_DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        assert ro.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert ro.execute("PRAGMA foreign_key_check").fetchall() == []
        assert ro.execute("SELECT COUNT(*) FROM sqlite_master WHERE type='trigger'").fetchone()[0] == 13
        assert ro.execute("SELECT active_version_seq FROM calendar_registry_state").fetchone() == (1,)

        vers = {
            r[0]: (r[1], r[2], r[3])
            for r in ro.execute(
                "SELECT version_seq, version_tag, parent_version_seq, manifest_sha256 "
                "FROM calendar_registry_versions ORDER BY version_seq"
            ).fetchall()
        }
        for seq, expected in EXPECTED_HISTORICAL_SHAS.items():
            assert vers[seq] == expected, f"Version v{seq} tampered!"

        assert vers[7] == ("bse-eq-2023-candidate-v1", 1, EXPECTED_BSE_2023_SHA)
        assert vers[8] == ("bse-eq-2024-candidate-v1", 1, EXPECTED_BSE_2024_SHA)
        assert vers[9] == ("bse-eq-2025-candidate-v1", 1, EXPECTED_BSE_2025_SHA)
        assert vers[10] == (DUAL_CONSOLIDATED_TAG, 6, EXPECTED_DUAL_V10_SHA)

        dups10 = ro.execute(
            "SELECT exchange, session_date FROM calendar_version_overrides WHERE version_seq=10 "
            "GROUP BY exchange, session_date HAVING COUNT(*) > 1"
        ).fetchall()
        assert dups10 == []

        bse26_6 = ro.execute(
            "SELECT session_date, override_id FROM calendar_version_overrides "
            "WHERE version_seq=6 AND exchange='BSE' AND session_date >= '2026-01-01' ORDER BY session_date"
        ).fetchall()
        bse26_10 = ro.execute(
            "SELECT session_date, override_id FROM calendar_version_overrides "
            "WHERE version_seq=10 AND exchange='BSE' AND session_date >= '2026-01-01' ORDER BY session_date"
        ).fetchall()
        assert len(bse26_6) == 17 and bse26_10 == bse26_6
    finally:
        ro.close()

    engine = make_engine(f"sqlite:///{LIVE_DB_PATH.as_posix()}")
    factory = make_session_factory(engine)
    try:
        with session_scope(factory) as s:
            assert get_active_calendar_version(s).version_seq == 1
            snap6 = load_calendar_snapshot(s, version_seq=6, cache=None, verify_manifest=True)
            snap7 = load_calendar_snapshot(s, version_seq=7, cache=None, verify_manifest=True)
            snap8 = load_calendar_snapshot(s, version_seq=8, cache=None, verify_manifest=True)
            snap9 = load_calendar_snapshot(s, version_seq=9, cache=None, verify_manifest=True)
            snap10 = load_calendar_snapshot(s, version_seq=10, cache=None, verify_manifest=True)

            assert snap10.coverage_by_exchange["NSE"] == snap6.coverage_by_exchange["NSE"]
            assert compute_calendar_manifest_sha256(
                coverage=snap10.coverage_by_exchange["NSE"],
                overrides=[o for (e, _d), o in snap10.overrides.items() if e == "NSE"],
            ) == compute_calendar_manifest_sha256(
                coverage=snap6.coverage_by_exchange["NSE"],
                overrides=[o for (e, _d), o in snap6.overrides.items() if e == "NSE"],
            )
            for yr, ref_snap in ((2023, snap7), (2024, snap8), (2025, snap9)):
                slice_sha = compute_calendar_manifest_sha256(
                    coverage=[c for c in snap10.coverage_by_exchange["BSE"] if c.year == yr],
                    overrides=[o for (e, d), o in snap10.overrides.items() if e == "BSE" and d.year == yr],
                )
                assert slice_sha == ref_snap.version.manifest_sha256

            cal10 = load_versioned_exchange_calendar(s, version_seq=10, cache=None)
            for yr, exp_open in ((2023, 246), (2024, 249), (2025, 249)):
                cur, end = date(yr, 1, 1), date(yr, 12, 31)
                cnt = 0
                while cur <= end:
                    n_open = cal10.is_trading_day("NSE", cur)
                    b_open = cal10.is_trading_day("BSE", cur)
                    assert n_open == b_open, f"NSE/BSE mismatch on {cur}"
                    if b_open:
                        cnt += 1
                    cur = date.fromordinal(cur.toordinal() + 1)
                assert cnt == exp_open

            for exch, dt in (("NSE", date(2026, 2, 2)), ("BSE", date(2026, 2, 2))):
                with pytest.raises(CalendarCoverageError):
                    cal10.resolve_session(exch, dt)
            for exch, dt in (("NSE", date(2027, 1, 4)), ("BSE", date(2027, 1, 4))):
                with pytest.raises(UnverifiedCalendarHorizonError):
                    cal10.resolve_session(exch, dt)
    finally:
        engine.dispose()
        invalidate_calendar_cache()
