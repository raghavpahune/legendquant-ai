"""Phase 4G-2 Step 4E tests verifying NSE 2023 PR correction, immutable v2 preservation, and v5 ingestion."""

from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime, time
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
from app.main import create_app
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    MARKET_TZ,
    SessionType,
    SessionWindowType,
    UnverifiedCalendarHorizonError,
)
from app.market_data.calendars import NSE_CANDIDATE_MANIFEST_PATHS
from app.models.tables import (
    CalendarRegistryAuditLog,
    CalendarRegistryState,
    CalendarRegistryVersion,
    CalendarSessionOverride,
    CalendarSessionWindow,
    CalendarVersionOverride,
)
from app.services.calendar_ingestion import (
    ingest_candidate_manifest,
    load_candidate_manifest_bundle,
    verify_candidate_snapshot,
)
from app.services.calendar_registry import (
    get_active_calendar_version,
    invalidate_calendar_cache,
    load_calendar_snapshot,
    load_versioned_exchange_calendar,
    resolve_exchange_calendar,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE_DB_PATH = REPO_ROOT / "data" / "legendquant.db"

EXPECTED_V1_MANIFEST_SHA256 = "bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0"
EXPECTED_V2_MANIFEST_SHA256 = "ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60"
EXPECTED_V2_BUNDLE_SHA256 = "0c7d924fe554dfc02f116f3444ae642e6e083136bdc12fc7cd4912332059d0ed"
EXPECTED_V3_MANIFEST_SHA256 = "9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f"
EXPECTED_V4_MANIFEST_SHA256 = "49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689"
EXPECTED_V5_MANIFEST_SHA256 = "cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb"
EXPECTED_V5_BUNDLE_SHA256 = "b7677f7cc411cbe499a3b933b27d0fc210bdd4cad0b151d93d044e64446063aa"


def _upgrade_temp_db(tmp_path: Path, name: str = "step4e_verify.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    return db_path, url, engine, make_session_factory(engine)


def _write_historical_v2_manifest(tmp_path: Path) -> Path:
    """Reconstruct exact pre-Step-4E NSE 2023 v1 manifest from current file for isolated v2->v5 tests."""
    payload = json.loads(NSE_CANDIDATE_MANIFEST_PATHS[2023].read_text(encoding="utf-8"))
    old = deepcopy(payload)
    old["version_tag"] = "nse-cm-2023-candidate-v1"
    old["notes"] = (
        "NSE 2023 Capital Market / Equity candidate calendar manifest built from verified "
        "Step 4B primary evidence. Not auto-activated."
    )
    for doc in old["official_source_documents"]:
        if doc["circular_id"] == "NSE/CMTR/55911":
            for rec in doc["records"]:
                if rec["session_date"] == "2023-03-15":
                    for w in rec["windows"]:
                        w["session_site"] = "DR"
                    rec["notes"] = "Live trading from DR site as per normal market timings (2023-03-15)"
    hist_path = tmp_path / "nse_2023_candidate_v1_historical.json"
    hist_path.write_text(json.dumps(old, indent=2), encoding="utf-8")
    return hist_path


def test_step4e_corrects_2023_pr_preserves_v2_v3_v4_and_ingests_immutable_v5_idempotently(
    tmp_path: Path,
) -> None:
    """Simulate full v1->v2->v3->v4->v5 lineage cleanly verifying immutability, hashes, windows, and idempotency."""
    _, url, engine, factory = _upgrade_temp_db(tmp_path, "step4e_full_lineage.db")
    try:
        hist_v2_path = _write_historical_v2_manifest(tmp_path)

        # Ingest v2 (historical failed NSE 2023), v3 (2024), v4 (2025) first.
        res_v2 = ingest_candidate_manifest(
            factory, manifest_path=hist_v2_path, expected_active_version_seq=1, activate=False
        )
        res_v3 = ingest_candidate_manifest(
            factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2024],
            expected_active_version_seq=1,
            activate=False,
        )
        res_v4 = ingest_candidate_manifest(
            factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2025],
            expected_active_version_seq=1,
            activate=False,
        )
        assert (res_v2.version_seq, res_v3.version_seq, res_v4.version_seq) == (2, 3, 4)
        assert res_v2.manifest_sha256 == EXPECTED_V2_MANIFEST_SHA256
        assert res_v2.source_bundle_sha256 == EXPECTED_V2_BUNDLE_SHA256
        assert res_v3.manifest_sha256 == EXPECTED_V3_MANIFEST_SHA256
        assert res_v4.manifest_sha256 == EXPECTED_V4_MANIFEST_SHA256

        # Ingest corrected v5 (nse-cm-2023-candidate-v2) linked to parent base_version_seq=2.
        res_v5 = ingest_candidate_manifest(
            factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
            base_version_seq=2,
            replace_base_exchange_years=True,
            expected_active_version_seq=1,
            activate=False,
            created_by="step4e_candidate_correction",
        )
        assert res_v5.version_seq == 5
        assert res_v5.version_tag == "nse-cm-2023-candidate-v2"
        assert res_v5.activated is False
        assert res_v5.idempotent_reuse is False
        assert res_v5.manifest_sha256 == EXPECTED_V5_MANIFEST_SHA256
        assert res_v5.manifest_sha256 != EXPECTED_V2_MANIFEST_SHA256
        assert res_v5.source_bundle_sha256 == EXPECTED_V5_BUNDLE_SHA256
        assert res_v5.source_bundle_sha256 != EXPECTED_V2_BUNDLE_SHA256

        # Repeating v5 ingestion is idempotent with both base_version_seq=2 and base_version_seq=None.
        rep_base = ingest_candidate_manifest(
            factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
            base_version_seq=2,
            replace_base_exchange_years=True,
            expected_active_version_seq=1,
            activate=False,
            created_by="step4e_candidate_correction",
        )
        assert rep_base.version_seq == 5
        assert rep_base.idempotent_reuse is True
        assert rep_base.activated is False

        rep_default = ingest_candidate_manifest(
            factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
            expected_active_version_seq=1,
            activate=False,
        )
        assert rep_default.version_seq == 5
        assert rep_default.idempotent_reuse is True

        # Same v2 tag with conflicting content is rejected safely without modifying v5 or state.
        tampered = json.loads(NSE_CANDIDATE_MANIFEST_PATHS[2023].read_text(encoding="utf-8"))
        tampered["notes"] = "Tampered collision check"
        for doc in tampered["official_source_documents"]:
            if doc["circular_id"] == "NSE/CMTR/55911":
                for rec in doc["records"]:
                    if rec["session_date"] == "2023-03-14":
                        for w in rec["windows"]:
                            w["session_site"] = "PR"
        tampered_path = tmp_path / "tampered_v2_tag.json"
        tampered_path.write_text(json.dumps(tampered), encoding="utf-8")
        with pytest.raises(CalendarConcurrencyError, match="already exists with different"):
            ingest_candidate_manifest(factory, manifest_path=tampered_path, activate=False)

        # verify_candidate_snapshot & manifest bundle confirm distinct reproducible hashes and v1 still active.
        _, _, prepared_v5_recheck = load_candidate_manifest_bundle(
            NSE_CANDIDATE_MANIFEST_PATHS[2023]
        )
        assert prepared_v5_recheck.manifest_sha256 == EXPECTED_V5_MANIFEST_SHA256
        assert prepared_v5_recheck.source_bundle_sha256 == EXPECTED_V5_BUNDLE_SHA256

        vinfo = verify_candidate_snapshot(
            factory, manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023], version_seq=5
        )
        assert vinfo["version_seq"] == 5
        assert vinfo["version_tag"] == "nse-cm-2023-candidate-v2"
        assert vinfo["manifest_sha256"] == EXPECTED_V5_MANIFEST_SHA256
        assert vinfo["active_version_seq_unchanged"] == 1
        assert vinfo["cross_exchange_isolated"] is True
        assert vinfo["next_year_fail_closed"] is True

        with session_scope(factory) as session:
            # Active Registry v1 remains completely unchanged.
            state = session.get(CalendarRegistryState, 1)
            assert state is not None
            assert state.active_version_seq == 1
            active_ver = get_active_calendar_version(session)
            assert active_ver.version_seq == 1
            assert active_ver.version_tag == "cal-v1-initial-unverified-seed"
            assert active_ver.manifest_sha256 == EXPECTED_V1_MANIFEST_SHA256

            # Parent linkage & snapshot digests across v1..v5.
            v2_row = session.get(CalendarRegistryVersion, 2)
            v3_row = session.get(CalendarRegistryVersion, 3)
            v4_row = session.get(CalendarRegistryVersion, 4)
            v5_row = session.get(CalendarRegistryVersion, 5)
            assert v2_row is not None and v2_row.parent_version_seq == 1 and v2_row.manifest_sha256 == EXPECTED_V2_MANIFEST_SHA256
            assert v3_row is not None and v3_row.parent_version_seq == 1 and v3_row.manifest_sha256 == EXPECTED_V3_MANIFEST_SHA256
            assert v4_row is not None and v4_row.parent_version_seq == 1 and v4_row.manifest_sha256 == EXPECTED_V4_MANIFEST_SHA256
            assert v5_row is not None and v5_row.parent_version_seq == 2 and v5_row.manifest_sha256 == EXPECTED_V5_MANIFEST_SHA256

            # Verify supersession link between v5's 2023-03-15 override and v2's 2023-03-15 override.
            v2_link = session.scalar(
                select(CalendarVersionOverride).where(
                    CalendarVersionOverride.version_seq == 2,
                    CalendarVersionOverride.session_date == date(2023, 3, 15),
                )
            )
            v5_link = session.scalar(
                select(CalendarVersionOverride).where(
                    CalendarVersionOverride.version_seq == 5,
                    CalendarVersionOverride.session_date == date(2023, 3, 15),
                )
            )
            assert v2_link is not None and v5_link is not None
            assert v5_link.supersedes_override_id == v2_link.override_id

            # Load v2 & v5 snapshots side-by-side: v2 keeps DR on 2023-03-15; v5 fixes to PR cleanly.
            cal_v2 = load_versioned_exchange_calendar(session, version_seq=2)
            cal_v5 = load_versioned_exchange_calendar(session, version_seq=5)
            s2_0315 = cal_v2.resolve_session("NSE", date(2023, 3, 15), require_verified_windows=True)
            s5_0315 = cal_v5.resolve_session("NSE", date(2023, 3, 15), require_verified_windows=True)
            assert [w.session_site for w in s2_0315.windows] == ["DR", "DR", "DR", "DR", "DR"]
            assert [w.session_site for w in s5_0315.windows] == ["PR", "PR", "PR", "PR", "PR"]
            assert [
                (w.window_type, w.open_time_ist, w.close_time_ist) for w in s5_0315.windows
            ] == [
                (SessionWindowType.BLOCK_DEAL, time(8, 45), time(9, 0)),
                (SessionWindowType.PRE_OPEN, time(9, 0), time(9, 8)),
                (SessionWindowType.NORMAL, time(9, 15), time(15, 30)),
                (SessionWindowType.BLOCK_DEAL, time(14, 5), time(14, 20)),
                (SessionWindowType.POST_CLOSE, time(15, 40), time(16, 0)),
            ]

            # Mar 13 & Mar 14 stay DR on both v2 and v5.
            for dr_day in (date(2023, 3, 13), date(2023, 3, 14)):
                s_dr = cal_v5.resolve_session("NSE", dr_day, require_verified_windows=True)
                assert [w.session_site for w in s_dr.windows] == ["DR", "DR", "DR", "DR", "DR"]

            # Bakri Id swap, 2023-11-12 Muhurat, and full-year open count remain exact in v5.
            assert cal_v5.is_trading_day("NSE", date(2023, 6, 28)) is True
            assert cal_v5.is_trading_day("NSE", date(2023, 6, 29)) is False
            muh = cal_v5.resolve_session("NSE", date(2023, 11, 12), require_verified_windows=True)
            assert muh.session_type == SessionType.MUHURAT
            assert (muh.session_open_ist, muh.session_close_ist) == (time(18, 15), time(19, 15))
            assert len(cal_v5.resolve_session_range("NSE", date(2023, 1, 1), date(2023, 12, 31)).trading_dates) == 246

            # Verify v3 (2024) keeps 2024-03-23 Sat mock & v4 (2025) preserves Budget/Muhurat unchanged.
            cal_v3 = load_versioned_exchange_calendar(session, version_seq=3)
            s_0323 = cal_v3.resolve_session("NSE", date(2024, 3, 23))
            assert s_0323.is_open is False
            assert s_0323.circular_id == "NSE/CMTR/61302"

            cal_v4 = load_versioned_exchange_calendar(session, version_seq=4)
            s_budget = cal_v4.resolve_session("NSE", date(2025, 2, 1), require_verified_windows=True)
            assert s_budget.is_open is True and s_budget.circular_id == "NSE/CMTR/65729"
            s_muh25 = cal_v4.resolve_session("NSE", date(2025, 10, 21), require_verified_windows=True)
            assert (s_muh25.session_open_ist, s_muh25.session_close_ist) == (time(13, 45), time(14, 45))

            # Verify fail-closed invariants on active v1, candidate v5, BSE, NSE 2026, and 2027.
            cal_v1 = load_versioned_exchange_calendar(session)
            for dt in (date(2023, 3, 15), date(2026, 2, 2)):
                with pytest.raises(CalendarCoverageError):
                    cal_v1.resolve_session("NSE", dt)
            for dt in (date(2023, 3, 15), date(2026, 1, 15)):
                with pytest.raises(CalendarCoverageError):
                    cal_v1.resolve_session("BSE", dt)
            with pytest.raises(CalendarCoverageError):
                cal_v5.resolve_session("BSE", date(2023, 3, 15))
            with pytest.raises(UnverifiedCalendarHorizonError):
                cal_v5.resolve_session("NSE", date(2026, 2, 2))
            with pytest.raises(UnverifiedCalendarHorizonError):
                cal_v5.resolve_session("NSE", date(2027, 1, 4))

            # Immutability triggers forbid updates/deletes on both v2 and v5.
            for stmt in (
                update(CalendarRegistryVersion).where(CalendarRegistryVersion.version_seq == 2).values(notes="mut"),
                update(CalendarRegistryVersion).where(CalendarRegistryVersion.version_seq == 5).values(notes="mut"),
                delete(CalendarSessionOverride).where(CalendarSessionOverride.introduced_in_version_seq == 2),
                delete(CalendarSessionWindow).where(CalendarSessionWindow.introduced_in_version_seq == 5),
            ):
                with pytest.raises(DatabaseError):
                    session.execute(stmt)
            session.rollback()

            # Consumer binding via resolve_exchange_calendar remains fail-closed on active v1.
            with pytest.raises(CalendarCoverageError):
                pinned = resolve_exchange_calendar(session, exchange="NSE")
                pinned.calendar.is_trading_day("NSE", date(2023, 3, 15))

        # Calendar API accurately reports v1 active, v2 preserved, and v5 corrected/inactive.
        invalidate_calendar_cache()
        app = create_app(
            settings=Settings(database_url=url, api_token="step4e-api-token"),
            auto_create_schema=False,
        )
        with TestClient(app) as client:
            headers = {"Authorization": "Bearer step4e-api-token"}
            st = client.get("/api/v1/calendar/status", headers=headers).json()
            assert st["active_version_seq"] == 1
            assert st["active_version_tag"] == "cal-v1-initial-unverified-seed"

            v2_api = client.get("/api/v1/calendar/versions/2", headers=headers).json()
            v5_api = client.get("/api/v1/calendar/versions/5", headers=headers).json()
            assert v2_api["is_active"] is False
            assert v2_api["manifest_sha256"] == EXPECTED_V2_MANIFEST_SHA256
            assert v5_api["is_active"] is False
            assert v5_api["parent_version_seq"] == 2
            assert v5_api["manifest_sha256"] == EXPECTED_V5_MANIFEST_SHA256
            v2_0315 = next(o for o in v2_api["overrides"] if o["session_date"] == "2023-03-15")
            v5_0315 = next(o for o in v5_api["overrides"] if o["session_date"] == "2023-03-15")
            assert [w["session_site"] for w in v2_0315["windows"]] == ["DR"] * 5
            assert [w["session_site"] for w in v5_0315["windows"]] == ["PR"] * 5
    finally:
        engine.dispose()
        invalidate_calendar_cache()


def test_step4e_live_runtime_db_preserves_v1_to_v5_state_and_readonly_invariants() -> None:
    """Verify the actual local runtime database (data/legendquant.db) read-only after Step 4E."""
    if not LIVE_DB_PATH.exists():
        pytest.skip("Runtime data/legendquant.db not present in workspace")

    ro_conn = sqlite3.connect(f"file:{LIVE_DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        assert ro_conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert ro_conn.execute("PRAGMA foreign_key_check").fetchall() == []
        assert ro_conn.execute("SELECT active_version_seq FROM calendar_registry_state").fetchone() == (1,)

        versions = {
            row[0]: row
            for row in ro_conn.execute(
                "SELECT version_seq, version_tag, parent_version_seq, manifest_sha256 FROM calendar_registry_versions ORDER BY version_seq"
            ).fetchall()
        }
        assert versions[1][1:] == ("cal-v1-initial-unverified-seed", None, EXPECTED_V1_MANIFEST_SHA256)
        assert versions[2][1:] == ("nse-cm-2023-candidate-v1", 1, EXPECTED_V2_MANIFEST_SHA256)
        assert versions[3][1:] == ("nse-cm-2024-candidate-v1", 1, EXPECTED_V3_MANIFEST_SHA256)
        assert versions[4][1:] == ("nse-cm-2025-candidate-v1", 1, EXPECTED_V4_MANIFEST_SHA256)
        assert versions[5][1:] == ("nse-cm-2023-candidate-v2", 2, EXPECTED_V5_MANIFEST_SHA256)

        v2_sites = [
            r[0]
            for r in ro_conn.execute(
                "SELECT w.session_site FROM calendar_version_overrides v JOIN exchange_session_windows w ON w.override_id = v.override_id WHERE v.version_seq = 2 AND v.session_date = '2023-03-15' ORDER BY w.window_seq"
            ).fetchall()
        ]
        v5_sites = [
            r[0]
            for r in ro_conn.execute(
                "SELECT w.session_site FROM calendar_version_overrides v JOIN exchange_session_windows w ON w.override_id = v.override_id WHERE v.version_seq = 5 AND v.session_date = '2023-03-15' ORDER BY w.window_seq"
            ).fetchall()
        ]
        assert v2_sites == ["DR", "DR", "DR", "DR", "DR"]
        assert v5_sites == ["PR", "PR", "PR", "PR", "PR"]
    finally:
        ro_conn.close()

    # Load snapshots strictly via SQLAlchemy engine on the real DB read-only-intent & confirm no changes.
    engine = make_engine(f"sqlite:///{LIVE_DB_PATH.as_posix()}")
    factory = make_session_factory(engine)
    try:
        vinfo = verify_candidate_snapshot(
            factory, manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023], version_seq=5
        )
        assert vinfo["version_seq"] == 5
        assert vinfo["manifest_sha256"] == EXPECTED_V5_MANIFEST_SHA256
        assert vinfo["active_version_seq_unchanged"] == 1

        with session_scope(factory) as session:
            assert load_calendar_snapshot(session, version_seq=2, verify_manifest=True).version.manifest_sha256 == EXPECTED_V2_MANIFEST_SHA256
            assert load_calendar_snapshot(session, version_seq=3, verify_manifest=True).version.manifest_sha256 == EXPECTED_V3_MANIFEST_SHA256
            assert load_calendar_snapshot(session, version_seq=4, verify_manifest=True).version.manifest_sha256 == EXPECTED_V4_MANIFEST_SHA256
            assert load_calendar_snapshot(session, version_seq=5, verify_manifest=True).version.manifest_sha256 == EXPECTED_V5_MANIFEST_SHA256
    finally:
        engine.dispose()
        invalidate_calendar_cache()
