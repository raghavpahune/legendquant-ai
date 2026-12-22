"""Phase 4G-2 Step 4D: Independent NSE 2023-2025 candidate calendar verification tests.

These tests independently verify the three inactive NSE Equity candidate manifests
and snapshots against expected ledgers reconstructed from official NSE circulars,
without altering candidate manifests, Registry v1, or live runtime state.
"""

from __future__ import annotations

from datetime import date, datetime
import hashlib
import json
from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.database.session import make_engine, make_session_factory, session_scope
from app.main import create_app
from app.market_data.calendar import (
    CalendarCoverageError,
    SessionType,
    SessionWindowType,
    UnverifiedCalendarHorizonError,
)
from app.market_data.calendars import NSE_CANDIDATE_MANIFEST_PATHS
from app.services.calendar_ingestion import ingest_candidate_manifest, verify_candidate_snapshot
from app.services.calendar_registry import (
    get_active_calendar_version,
    invalidate_calendar_cache,
    load_calendar_snapshot,
    load_versioned_exchange_calendar,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE_DB_PATH = REPO_ROOT / "data" / "legendquant.db"

INDEPENDENT_EXPECTED_HOLIDAYS: dict[int, dict[str, tuple[str, str]]] = {
    2023: {
        "2023-01-26": ("Republic Day", "NSE/CMTR/54757"),
        "2023-03-07": ("Holi", "NSE/CMTR/54757"),
        "2023-03-30": ("Ram Navami", "NSE/CMTR/54757"),
        "2023-04-04": ("Mahavir Jayanti", "NSE/CMTR/54757"),
        "2023-04-07": ("Good Friday", "NSE/CMTR/54757"),
        "2023-04-14": ("Dr. Baba Saheb Ambedkar Jayanti", "NSE/CMTR/54757"),
        "2023-05-01": ("Maharashtra Day", "NSE/CMTR/54757"),
        "2023-06-29": ("Bakri Id (Id-Ul-Zuha)", "NSE/CMTR/57285"),
        "2023-08-15": ("Independence Day", "NSE/CMTR/54757"),
        "2023-09-19": ("Ganesh Chaturthi", "NSE/CMTR/54757"),
        "2023-10-02": ("Mahatma Gandhi Jayanti", "NSE/CMTR/54757"),
        "2023-10-24": ("Dussehra", "NSE/CMTR/54757"),
        "2023-11-14": ("Diwali-Balipratipada", "NSE/CMTR/54757"),
        "2023-11-27": ("Gurunanak Jayanti", "NSE/CMTR/54757"),
        "2023-12-25": ("Christmas", "NSE/CMTR/54757"),
    },
    2024: {
        "2024-01-22": ("Public Holiday under Negotiable Instruments Act", "NSE/CMTR/60338"),
        "2024-01-26": ("Republic Day", "NSE/CMTR/59722"),
        "2024-03-08": ("Mahashivratri", "NSE/CMTR/59722"),
        "2024-03-25": ("Holi", "NSE/CMTR/59722"),
        "2024-03-29": ("Good Friday", "NSE/CMTR/59722"),
        "2024-04-11": ("Id-Ul-Fitr (Ramadan Eid)", "NSE/CMTR/59722"),
        "2024-04-17": ("Shri Ram Navmi", "NSE/CMTR/59722"),
        "2024-05-01": ("Maharashtra Day", "NSE/CMTR/59722"),
        "2024-05-20": ("Parliamentary Elections", "NSE/CMTR/61518"),
        "2024-06-17": ("Bakri Id", "NSE/CMTR/59722"),
        "2024-07-17": ("Moharram", "NSE/CMTR/59722"),
        "2024-08-15": ("Independence Day/Parsi New Year", "NSE/CMTR/59722"),
        "2024-10-02": ("Mahatma Gandhi Jayanti", "NSE/CMTR/59722"),
        "2024-11-15": ("Gurunanak Jayanti", "NSE/CMTR/59722"),
        "2024-11-20": ("Assembly Elections in Maharashtra", "NSE/CMTR/64960"),
        "2024-12-25": ("Christmas", "NSE/CMTR/59722"),
    },
    2025: {
        "2025-02-26": ("Mahashivratri", "NSE/CMTR/65587"),
        "2025-03-14": ("Holi", "NSE/CMTR/65587"),
        "2025-03-31": ("Id-Ul-Fitr (Ramadan Eid)", "NSE/CMTR/65587"),
        "2025-04-10": ("Shri Mahavir Jayanti", "NSE/CMTR/65587"),
        "2025-04-14": ("Dr. Baba Saheb Ambedkar Jayanti", "NSE/CMTR/65587"),
        "2025-04-18": ("Good Friday", "NSE/CMTR/65587"),
        "2025-05-01": ("Maharashtra Day", "NSE/CMTR/65587"),
        "2025-08-15": ("Independence Day", "NSE/CMTR/65587"),
        "2025-08-27": ("Ganesh Chaturthi", "NSE/CMTR/65587"),
        "2025-10-02": ("Mahatma Gandhi Jayanti/Dussehra", "NSE/CMTR/65587"),
        "2025-10-22": ("Diwali-Balipratipada", "NSE/CMTR/65587"),
        "2025-11-05": ("Prakash Gurpurb Sri Guru Nanak Dev", "NSE/CMTR/65587"),
        "2025-12-25": ("Christmas", "NSE/CMTR/65587"),
    },
}


def _upgrade_temp_db(tmp_path: Path, name: str = "step4d_verify.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    return db_path, url, engine, make_session_factory(engine)


def _ingest_all_three(session_factory) -> dict[int, int]:
    seq_by_year: dict[int, int] = {}
    for yr in (2023, 2024, 2025):
        res = ingest_candidate_manifest(
            session_factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[yr],
            activate=False,
            created_by="pytest_step4d_audit",
        )
        seq_by_year[yr] = res.version_seq
    return seq_by_year


def _full_year_open_closed_counts(cal, year: int) -> tuple[int, int]:
    cur = date(year, 1, 1)
    end = date(year, 12, 31)
    open_n = 0
    closed_n = 0
    while cur <= end:
        sess = cal.resolve_session("NSE", cur, require_verified_windows=True)
        if sess.is_open:
            open_n += 1
        else:
            closed_n += 1
        cur = date.fromordinal(cur.toordinal() + 1)
    return open_n, closed_n


def test_step4d_independent_2023_ledger_and_detects_cmtr55911_site_discrepancy(tmp_path: Path):
    """Verify NSE 2023 holidays/Bakri Id/Muhurat while exposing the 2023-03-15 PR vs DR discrepancy."""
    _, _, engine, session_factory = _upgrade_temp_db(tmp_path, "audit_2023.db")
    try:
        seq_map = _ingest_all_three(session_factory)
        vseq = seq_map[2023]
        assert verify_candidate_snapshot(
            session_factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
            version_seq=vseq,
        )["active_version_seq_unchanged"] == 1

        manifest = json.loads(NSE_CANDIDATE_MANIFEST_PATHS[2023].read_text(encoding="utf-8"))
        actual_holidays = {h["date"]: (h["holiday_name"], h["circular_id"]) for h in manifest["trading_holidays"]}
        assert set(actual_holidays) == set(INDEPENDENT_EXPECTED_HOLIDAYS[2023])
        assert "2023-06-28" not in actual_holidays
        for hdate, (exp_name, exp_cid) in INDEPENDENT_EXPECTED_HOLIDAYS[2023].items():
            act_name, act_cid = actual_holidays[hdate]
            assert act_cid == exp_cid
            assert exp_name.lower() in act_name.lower()

        with session_scope(session_factory) as session:
            cal = load_versioned_exchange_calendar(session, version_seq=vseq)
            open_n, closed_n = _full_year_open_closed_counts(cal, 2023)
            assert (open_n, closed_n) == (246, 119)

            jun28 = cal.resolve_session("NSE", date(2023, 6, 28), require_verified_windows=True)
            assert jun28.is_open is True
            assert jun28.session_type == SessionType.NORMAL
            assert jun28.circular_id == "NSE/CMTR/57285"
            assert jun28.normal_windows[0].open_time_ist.strftime("%H:%M") == "09:15"
            assert jun28.normal_windows[0].close_time_ist.strftime("%H:%M") == "15:30"

            jun29 = cal.resolve_session("NSE", date(2023, 6, 29), require_verified_windows=True)
            assert jun29.is_open is False
            assert jun29.session_type == SessionType.CLOSED_HOLIDAY
            assert jun29.circular_id == "NSE/CMTR/57285"

            muhurat = cal.resolve_session("NSE", date(2023, 11, 12), require_verified_windows=True)
            assert muhurat.is_open is True
            assert muhurat.session_type == SessionType.MUHURAT
            assert muhurat.circular_id == "NSE/CMTR/59124"
            assert [(w.window_type, w.open_time_ist.strftime("%H:%M"), w.close_time_ist.strftime("%H:%M")) for w in muhurat.windows] == [
                (SessionWindowType.BLOCK_DEAL, "17:45", "18:00"),
                (SessionWindowType.PRE_OPEN, "18:00", "18:08"),
                (SessionWindowType.NORMAL, "18:15", "19:15"),
                (SessionWindowType.CLOSING, "19:25", "19:35"),
            ]

            # Step 4D audit documented 2023-03-15 DR->PR mismatch on immutable historical v2;
            # Step 4E updated the current 2023 manifest (nse-cm-2023-candidate-v2) to PR
            # while leaving immutable historical v2 intact in the runtime DB.
            mar15 = cal.resolve_session("NSE", date(2023, 3, 15), require_verified_windows=True)
            assert mar15.is_open is True
            assert mar15.circular_id == "NSE/CMTR/55911"
            assert [w.session_site for w in mar15.windows] == ["PR", "PR", "PR", "PR", "PR"]
    finally:
        engine.dispose()

    if LIVE_DB_PATH.exists():
        ro_conn = sqlite3.connect(f"file:{LIVE_DB_PATH.as_posix()}?mode=ro", uri=True)
        try:
            v2_sites = [
                r[0]
                for r in ro_conn.execute(
                    """
                    SELECT w.session_site
                    FROM calendar_version_overrides v
                    JOIN exchange_session_windows w ON w.override_id = v.override_id
                    WHERE v.version_seq = 2 AND v.session_date = '2023-03-15'
                    ORDER BY w.window_seq
                    """
                ).fetchall()
            ]
            assert v2_sites == ["DR", "DR", "DR", "DR", "DR"]
        finally:
            ro_conn.close()


def test_step4d_independent_2024_ledger_supersession_and_special_sessions(tmp_path: Path):
    """Verify NSE 2024 holidays, withdrawn MSD notices, split PR/DR sessions, and DR weeks."""
    _, _, engine, session_factory = _upgrade_temp_db(tmp_path, "audit_2024.db")
    try:
        seq_map = _ingest_all_three(session_factory)
        vseq = seq_map[2024]
        manifest = json.loads(NSE_CANDIDATE_MANIFEST_PATHS[2024].read_text(encoding="utf-8"))
        actual_holidays = {h["date"]: (h["holiday_name"], h["circular_id"]) for h in manifest["trading_holidays"]}
        assert set(actual_holidays) == set(INDEPENDENT_EXPECTED_HOLIDAYS[2024])
        for hdate, (exp_name, exp_cid) in INDEPENDENT_EXPECTED_HOLIDAYS[2024].items():
            act_name, act_cid = actual_holidays[hdate]
            assert act_cid == exp_cid
            assert exp_name.lower() in act_name.lower()

        by_cid = {d["circular_id"]: d for d in manifest["official_source_documents"]}
        for withdrawn_cid in ("NSE/MSD/59999", "NSE/MSD/60300", "NSE/MSD/60318"):
            assert by_cid[withdrawn_cid]["classification"] == "superseded"
            assert by_cid[withdrawn_cid]["records"] == []
        assert set(by_cid["NSE/MSD/60340"]["supersedes_circular_ids"]) == {
            "NSE/MSD/59999",
            "NSE/MSD/60300",
            "NSE/MSD/60318",
        }

        with session_scope(session_factory) as session:
            cal = load_versioned_exchange_calendar(session, version_seq=vseq)
            open_n, closed_n = _full_year_open_closed_counts(cal, 2024)
            assert (open_n, closed_n) == (249, 117)

            jan20 = cal.resolve_session("NSE", date(2024, 1, 20), require_verified_windows=True)
            assert jan20.is_open is True
            assert jan20.session_type == SessionType.SPECIAL_WEEKEND
            assert jan20.circular_id == "NSE/MSD/60340"
            assert all(w.session_site == "PR" for w in jan20.windows)
            assert jan20.normal_windows[0].open_time_ist.strftime("%H:%M") == "09:15"
            assert jan20.normal_windows[0].close_time_ist.strftime("%H:%M") == "15:30"

            jan22 = cal.resolve_session("NSE", date(2024, 1, 22), require_verified_windows=True)
            assert jan22.is_open is False
            assert jan22.session_type == SessionType.CLOSED_HOLIDAY
            assert jan22.circular_id == "NSE/CMTR/60338"

            for split_date, exp_cid in ((date(2024, 3, 2), "NSE/MSD/60677"), (date(2024, 5, 18), "NSE/MSD/61893")):
                sp = cal.resolve_session("NSE", split_date, require_verified_windows=True)
                assert sp.is_open is True
                assert sp.session_type == SessionType.SPECIAL_WEEKEND
                assert sp.circular_id == exp_cid
                assert [(w.open_time_ist.strftime("%H:%M"), w.close_time_ist.strftime("%H:%M"), w.session_site) for w in sp.normal_windows] == [
                    ("09:15", "10:00", "PR"),
                    ("11:30", "12:30", "DR"),
                ]

            # CMTR/61302 mock Saturday is 2024-03-23 (not 2024-03-30)
            mar23 = cal.resolve_session("NSE", date(2024, 3, 23), require_verified_windows=True)
            assert mar23.is_open is False
            assert mar23.session_type == SessionType.WEEKEND_CLOSED
            assert mar23.circular_id == "NSE/CMTR/61302"

            nov01 = cal.resolve_session("NSE", date(2024, 11, 1), require_verified_windows=True)
            assert nov01.session_type == SessionType.MUHURAT
            assert nov01.circular_id == "NSE/CMTR/64628"
            assert [(w.window_type, w.open_time_ist.strftime("%H:%M"), w.close_time_ist.strftime("%H:%M")) for w in nov01.windows] == [
                (SessionWindowType.BLOCK_DEAL, "17:30", "17:45"),
                (SessionWindowType.PRE_OPEN, "17:45", "18:00"),
                (SessionWindowType.NORMAL, "18:00", "19:00"),
                (SessionWindowType.CLOSING, "19:10", "19:20"),
            ]
    finally:
        engine.dispose()


def test_step4d_independent_2025_ledger_budget_and_muhurat_windows(tmp_path: Path):
    """Verify NSE 2025 holidays, Union Budget session, DR periods, and afternoon Muhurat windows."""
    _, _, engine, session_factory = _upgrade_temp_db(tmp_path, "audit_2025.db")
    try:
        seq_map = _ingest_all_three(session_factory)
        vseq = seq_map[2025]
        manifest = json.loads(NSE_CANDIDATE_MANIFEST_PATHS[2025].read_text(encoding="utf-8"))
        actual_holidays = {h["date"]: (h["holiday_name"], h["circular_id"]) for h in manifest["trading_holidays"]}
        assert set(actual_holidays) == set(INDEPENDENT_EXPECTED_HOLIDAYS[2025])
        for hdate, (exp_name, exp_cid) in INDEPENDENT_EXPECTED_HOLIDAYS[2025].items():
            act_name, act_cid = actual_holidays[hdate]
            assert act_cid == exp_cid
            assert exp_name.lower() in act_name.lower()

        with session_scope(session_factory) as session:
            cal = load_versioned_exchange_calendar(session, version_seq=vseq)
            open_n, closed_n = _full_year_open_closed_counts(cal, 2025)
            assert (open_n, closed_n) == (249, 116)

            feb01 = cal.resolve_session("NSE", date(2025, 2, 1), require_verified_windows=True)
            assert feb01.is_open is True
            assert feb01.session_type == SessionType.SPECIAL_WEEKEND
            assert feb01.circular_id == "NSE/CMTR/65729"
            assert feb01.normal_windows[0].open_time_ist.strftime("%H:%M") == "09:15"
            assert feb01.normal_windows[0].close_time_ist.strftime("%H:%M") == "15:30"

            oct21 = cal.resolve_session("NSE", date(2025, 10, 21), require_verified_windows=True)
            assert oct21.is_open is True
            assert oct21.session_type == SessionType.MUHURAT
            assert oct21.circular_id == "NSE/CMTR/70319"
            assert [(w.window_type, w.open_time_ist.strftime("%H:%M"), w.close_time_ist.strftime("%H:%M")) for w in oct21.windows] == [
                (SessionWindowType.BLOCK_DEAL, "13:15", "13:30"),
                (SessionWindowType.PRE_OPEN, "13:30", "13:45"),
                (SessionWindowType.NORMAL, "13:45", "14:45"),
                (SessionWindowType.CLOSING, "14:55", "15:05"),
            ]
            assert cal.is_timestamp_in_session("NSE", "2025-10-21T10:00:00+05:30", timeframe="1m") is False
            assert cal.is_timestamp_in_session("NSE", "2025-10-21T14:00:00+05:30", timeframe="1m") is True
    finally:
        engine.dispose()


def test_step4d_provenance_segment_host_and_chronology_invariants():
    """Verify official NSE hosts, segment isolation, non-fixture status, and pub<=ret chronology."""
    for yr, path in NSE_CANDIDATE_MANIFEST_PATHS.items():
        manifest = json.loads(path.read_text(encoding="utf-8"))
        assert manifest["exchange"] == "NSE"
        assert "Equity" in manifest["segment"] or "Capital Market" in manifest["segment"]
        assert manifest["calendar_year"] == yr
        assert manifest.get("is_test_fixture", False) is False
        docs = manifest["official_source_documents"]
        cids = {d["circular_id"] for d in docs}
        for doc in docs:
            assert doc["source_url"].startswith("https://nsearchives.nseindia.com/")
            assert not doc["circular_id"].startswith("NSE/CD/")
            assert len(doc["source_sha256"]) == 64
            pub = date.fromisoformat(doc["publication_date"])
            ret = date.fromisoformat(doc["retrieval_date"])
            assert pub <= ret
            assert doc["bytes"] > 0
            for sup in doc.get("supersedes_circular_ids", []):
                assert sup in cids


def test_step4d_readonly_candidate_inspection_preserves_v1_and_enforces_immutability(tmp_path: Path):
    """Verify read-only inspection via API and CalendarPort preserves v1 and fail-closed guards."""
    db_path, url, engine, session_factory = _upgrade_temp_db(tmp_path, "audit_api_ro.db")
    try:
        seq_map = _ingest_all_three(session_factory)
        with session_scope(session_factory) as session:
            active_before = get_active_calendar_version(session)
            assert active_before.version_seq == 1
            active_cal = load_versioned_exchange_calendar(session)
            with pytest.raises(CalendarCoverageError):
                active_cal.resolve_session("NSE", date(2024, 1, 20))
            for yr, vseq in seq_map.items():
                cal_v = load_versioned_exchange_calendar(session, version_seq=vseq)
                with pytest.raises(CalendarCoverageError):
                    cal_v.resolve_session("BSE", date(yr, 6, 28))
                with pytest.raises(UnverifiedCalendarHorizonError):
                    cal_v.resolve_session("NSE", date(yr + 1, 1, 5))
                with pytest.raises(UnverifiedCalendarHorizonError):
                    cal_v.resolve_session("NSE", date(2027, 1, 4))

        invalidate_calendar_cache()
        app = create_app(
            settings=Settings(database_url=url, api_token="step4d-verify-token"),
            auto_create_schema=False,
        )
        with TestClient(app) as client:
            headers = {"Authorization": "Bearer step4d-verify-token"}
            assert client.get("/api/v1/calendar/status", headers=headers).json()["active_version_seq"] == 1
            for yr, vseq in seq_map.items():
                resp = client.get(f"/api/v1/calendar/versions/{vseq}", headers=headers)
                assert resp.status_code == 200
                body = resp.json()
                assert body["version_seq"] == vseq
                assert body["is_active"] is False
                assert body["live_trading_enabled"] is False
                by_exch = {e["exchange"]: e for e in body["exchanges"]}
                assert by_exch["NSE"]["complete_years"] == [yr]
                assert by_exch["NSE"]["years"][0]["year"] == yr
                assert by_exch["NSE"]["years"][0]["coverage_status"] == "complete"
                assert by_exch["BSE"]["overall_status"] == "unverified"
                assert by_exch["BSE"]["complete_years"] == []
            assert client.get("/api/v1/calendar/status", headers=headers).json()["active_version_seq"] == 1

        if LIVE_DB_PATH.exists():
            ro_conn = sqlite3.connect(f"file:{LIVE_DB_PATH.as_posix()}?mode=ro", uri=True)
            try:
                cur = ro_conn.cursor()
                assert cur.execute("SELECT active_version_seq FROM calendar_registry_state").fetchone() == (1,)
                live_versions = dict(
                    cur.execute(
                        "SELECT version_seq, version_tag FROM calendar_registry_versions WHERE version_seq IN (1,2,3,4)"
                    ).fetchall()
                )
                assert live_versions == {
                    1: "cal-v1-initial-unverified-seed",
                    2: "nse-cm-2023-candidate-v1",
                    3: "nse-cm-2024-candidate-v1",
                    4: "nse-cm-2025-candidate-v1",
                }
            finally:
                ro_conn.close()
    finally:
        engine.dispose()
        invalidate_calendar_cache()
