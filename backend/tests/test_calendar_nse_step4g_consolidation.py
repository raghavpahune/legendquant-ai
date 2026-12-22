"""Phase 4G-2 Step 4G tests for multi-year NSE 2023-2025 calendar consolidation."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, datetime, time, timezone
from pathlib import Path
import sqlite3

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.database.session import make_engine, make_session_factory, session_scope
from app.execution.live_disabled import live_order_routing_enabled
from app.main import create_app
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CoverageStatus,
    MARKET_TZ,
    SessionType,
    SyntheticSampleCalendarAdapter,
    UnverifiedCalendarHorizonError,
)
from app.market_data.calendars import NSE_CANDIDATE_MANIFEST_PATHS
from app.models.tables import (
    CalendarRegistryAuditLog,
    CalendarRegistryVersion,
    CalendarVersionOverride,
)
from app.services.calendar_ingestion import (
    OfficialCalendarBundle,
    ingest_candidate_manifest,
    ingest_official_calendar_bundle,
    load_candidate_manifest_bundle,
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

CONSOLIDATED_TAG = "nse-cm-2023-2025-consolidated-v1"
VERIFIED_BY = "step4b_step4c_verification"
VERIFIED_AT = datetime(2026, 12, 20, 9, 30, tzinfo=timezone.utc)

EXPECTED_V1_SHA = "bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0"
EXPECTED_V2_SHA = "ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60"
EXPECTED_V3_SHA = "9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f"
EXPECTED_V4_SHA = "49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689"
EXPECTED_V5_SHA = "cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb"
EXPECTED_V6_MANIFEST_SHA = "276c4017376964a719cd3df0379c9b3769c871e9584b25a215b317a821aad1c4"
EXPECTED_V6_BUNDLE_SHA = "accf8bbae1c250b4ee54e16c539d7f73025a594f8e542f1595d32368fe2da9df"


def _upgrade_temp_db(tmp_path: Path, name: str = "step4g.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    return db_path, url, engine, make_session_factory(engine)


def _build_consolidated_bundle(*, version_tag: str = CONSOLIDATED_TAG) -> OfficialCalendarBundle:
    docs = []
    for yr in (2023, 2024, 2025):
        _, bundle, prepared = load_candidate_manifest_bundle(NSE_CANDIDATE_MANIFEST_PATHS[yr])
        assert bundle.verified_by == VERIFIED_BY
        assert bundle.verified_at == VERIFIED_AT
        assert len(prepared.assessments) == 1
        assert prepared.assessments[0].coverage_status == CoverageStatus.COMPLETE
        docs.extend(bundle.documents)
    return OfficialCalendarBundle(
        version_tag=version_tag,
        documents=tuple(docs),
        intended_status_by_exchange_year={
            ("NSE", 2023): CoverageStatus.COMPLETE,
            ("NSE", 2024): CoverageStatus.COMPLETE,
            ("NSE", 2025): CoverageStatus.COMPLETE,
        },
        verified_by=VERIFIED_BY,
        verified_at=VERIFIED_AT,
        notes=(
            "Consolidated inactive NSE CM 2023-2025 candidate (from verified v5/2023, v3/2024, "
            "v4/2025 official manifests; 28 docs) layered onto Registry v1 preserving BSE partial "
            "(2023-2026) and NSE 2026 unverified."
        ),
    )


def _assert_year_resolution_parity(cal_consolidated, cal_reference, year: int) -> tuple[int, int]:
    cur, end = date(year, 1, 1), date(year, 12, 31)
    open_cnt = closed_cnt = 0
    while cur <= end:
        got = cal_consolidated.resolve_session("NSE", cur, require_verified_windows=False)
        ref = cal_reference.resolve_session("NSE", cur, require_verified_windows=False)
        assert (
            got.is_open,
            got.session_type,
            got.verification_status,
            got.circular_id,
            got.source_url,
            got.notes,
            got.windows,
        ) == (
            ref.is_open,
            ref.session_type,
            ref.verification_status,
            ref.circular_id,
            ref.source_url,
            ref.notes,
            ref.windows,
        ), f"Parity mismatch on NSE {cur.isoformat()}"
        if got.is_open:
            open_cnt += 1
        else:
            closed_cnt += 1
        cur = date.fromordinal(cur.toordinal() + 1)
    return open_cnt, closed_cnt


def test_step4g_consolidated_nse_2023_to_2025_preserves_bse_v1_parity_and_guards(
    tmp_path: Path,
) -> None:
    """Consolidated candidate matches v5/v3/v4 day-for-day, preserves v1 BSE links, and stays fail-closed."""
    _, db_url, engine, factory = _upgrade_temp_db(tmp_path, "consolidated_isolated.db")
    try:
        # Ingest standalone single-year candidates first to verify side-by-side parity & immutability.
        r23 = ingest_candidate_manifest(factory, manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023], activate=False)
        r24 = ingest_candidate_manifest(factory, manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2024], activate=False)
        r25 = ingest_candidate_manifest(factory, manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2025], activate=False)
        assert (r23.version_seq, r24.version_seq, r25.version_seq) == (2, 3, 4)

        bundle = _build_consolidated_bundle()
        res = ingest_official_calendar_bundle(
            factory,
            bundle=bundle,
            base_version_seq=1,
            expected_active_version_seq=1,
            activate=False,
            allow_partial_publication=False,
            allow_test_fixtures=False,
            replace_base_exchange_years=True,
            dedupe_by_source_digest=True,
            created_by="step4g_nse_consolidation",
        )
        assert res.version_seq == 5
        assert res.version_tag == CONSOLIDATED_TAG
        assert res.manifest_sha256 == EXPECTED_V6_MANIFEST_SHA
        assert res.source_bundle_sha256 == EXPECTED_V6_BUNDLE_SHA
        assert res.idempotent_reuse is False
        assert res.activated is False
        assert res.override_count == 122

        # Idempotent retry (same tag & dedupe under new tag) reuses v5 cleanly without new snapshot.
        rep = ingest_official_calendar_bundle(
            factory,
            bundle=bundle,
            base_version_seq=1,
            replace_base_exchange_years=True,
            activate=False,
        )
        assert rep.version_seq == 5 and rep.idempotent_reuse is True and rep.activated is False

        rep_dedupe = ingest_official_calendar_bundle(
            factory,
            bundle=replace(bundle, version_tag="nse-cm-2023-2025-dedupe-check"),
            base_version_seq=1,
            replace_base_exchange_years=True,
            dedupe_by_source_digest=True,
            activate=False,
        )
        assert rep_dedupe.version_seq == 5 and rep_dedupe.idempotent_reuse is True

        # Tampered provenance on same tag must reject fail closed.
        bad_docs = list(bundle.documents)
        bad_docs[0] = replace(bad_docs[0], document_title="Tampered Circular Title")
        with pytest.raises(CalendarConcurrencyError):
            ingest_official_calendar_bundle(
                factory,
                bundle=replace(bundle, documents=tuple(bad_docs)),
                base_version_seq=1,
                replace_base_exchange_years=True,
                activate=False,
            )

        # Attempting activation against v1-layered BSE partial + NSE 2026 unverified must reject.
        with pytest.raises(CalendarCoverageError):
            ingest_official_calendar_bundle(
                factory,
                bundle=replace(bundle, version_tag="nse-cm-2023-2025-cannot-activate"),
                base_version_seq=1,
                replace_base_exchange_years=True,
                activate=True,
            )

        with session_scope(factory) as session:
            assert get_active_calendar_version(session).version_seq == 1
            snap1 = load_calendar_snapshot(session, version_seq=1, cache=None, verify_manifest=True)
            snap23 = load_calendar_snapshot(session, version_seq=r23.version_seq, cache=None, verify_manifest=True)
            snap24 = load_calendar_snapshot(session, version_seq=r24.version_seq, cache=None, verify_manifest=True)
            snap25 = load_calendar_snapshot(session, version_seq=r25.version_seq, cache=None, verify_manifest=True)
            snap_con = load_calendar_snapshot(session, version_seq=5, cache=None, verify_manifest=True)

            # Slice canonical hashes match standalone candidates exactly.
            for yr, ref_snap in ((2023, snap23), (2024, snap24), (2025, snap25)):
                slice_sha = compute_calendar_manifest_sha256(
                    coverage=[c for c in snap_con.coverage_by_exchange["NSE"] if c.year == yr],
                    overrides=[o for (e, d), o in snap_con.overrides.items() if e == "NSE" and d.year == yr],
                )
                assert slice_sha == ref_snap.version.manifest_sha256

            # BSE partial coverage & exact override_ids preserved from v1.
            assert snap_con.coverage_by_exchange["BSE"] == snap1.coverage_by_exchange["BSE"]
            bse1 = dict(
                session.execute(
                    select(CalendarVersionOverride.session_date, CalendarVersionOverride.override_id)
                    .where(CalendarVersionOverride.version_seq == 1, CalendarVersionOverride.exchange == "BSE")
                ).all()
            )
            bse_con = dict(
                session.execute(
                    select(CalendarVersionOverride.session_date, CalendarVersionOverride.override_id)
                    .where(CalendarVersionOverride.version_seq == 5, CalendarVersionOverride.exchange == "BSE")
                ).all()
            )
            assert len(bse1) == 34 and bse_con == bse1

            cal_con = load_versioned_exchange_calendar(session, version_seq=5, cache=None)
            assert _assert_year_resolution_parity(
                cal_con, load_versioned_exchange_calendar(session, version_seq=r23.version_seq, cache=None), 2023
            ) == (246, 119)
            assert _assert_year_resolution_parity(
                cal_con, load_versioned_exchange_calendar(session, version_seq=r24.version_seq, cache=None), 2024
            ) == (249, 117)
            assert _assert_year_resolution_parity(
                cal_con, load_versioned_exchange_calendar(session, version_seq=r25.version_seq, cache=None), 2025
            ) == (249, 116)

            # Spot verified sessions across all 3 years
            mar15 = cal_con.resolve_session("NSE", date(2023, 3, 15), require_verified_windows=True)
            assert [w.session_site for w in mar15.windows] == ["PR"] * 5
            assert cal_con.is_trading_day("NSE", date(2023, 6, 28)) is True
            assert cal_con.is_trading_day("NSE", date(2023, 6, 29)) is False
            assert cal_con.resolve_session("NSE", date(2023, 11, 12), require_verified_windows=True).session_open_ist == time(18, 15)
            assert cal_con.is_trading_day("NSE", date(2024, 1, 20)) is True
            assert cal_con.is_trading_day("NSE", date(2024, 1, 22)) is False
            assert cal_con.resolve_session("NSE", date(2024, 3, 2), require_verified_windows=True).is_split_session is True
            assert cal_con.resolve_session("NSE", date(2024, 5, 18), require_verified_windows=True).is_split_session is True
            assert cal_con.is_trading_day("NSE", date(2024, 5, 20)) is False
            assert cal_con.is_trading_day("NSE", date(2024, 11, 20)) is False
            assert cal_con.is_trading_day("NSE", date(2025, 2, 1)) is True
            assert cal_con.is_timestamp_in_session(
                "NSE", datetime(2025, 10, 21, 14, 0, tzinfo=MARKET_TZ), timeframe="15m"
            ) is True

            # Unsupported horizons fail closed.
            with pytest.raises(CalendarCoverageError):
                cal_con.resolve_session("NSE", date(2026, 1, 15))
            with pytest.raises(UnverifiedCalendarHorizonError):
                cal_con.resolve_session("NSE", date(2027, 1, 4))
            with pytest.raises(CalendarCoverageError):
                cal_con.resolve_session("BSE", date(2024, 1, 20))

            audit = session.scalar(
                select(CalendarRegistryAuditLog).where(
                    CalendarRegistryAuditLog.version_seq == 5,
                    CalendarRegistryAuditLog.action == "version_created",
                )
            )
            assert audit is not None
            import json
            ap = json.loads(audit.payload_json)
            assert ap["base_version_seq"] == 1
            assert ap["carried_coverage_groups"] == ["BSE:2023", "BSE:2024", "BSE:2025", "BSE:2026", "NSE:2026"]
            assert len(ap["documents"]) == 28
            assert len(ap["assessments"]) == 3

        # API exposes inactive consolidated version cleanly while active remains v1.
        app = create_app(
            settings=Settings(
                database_url=db_url,
                api_token="STEP4G-TEST-API-TOKEN",
                cors_allowed_origins=("http://127.0.0.1:5173",),
            )
        )
        headers = {"Authorization": "Bearer STEP4G-TEST-API-TOKEN"}
        with TestClient(app) as client:
            st = client.get("/api/v1/calendar/status", headers=headers).json()
            assert st["active_version_seq"] == 1
            assert st["live_trading_enabled"] is False
            det = client.get("/api/v1/calendar/versions/5", headers=headers).json()
            assert det["is_active"] is False
            assert det["parent_version_seq"] == 1
            assert det["override_count"] == 122
            ex_map = {e["exchange"]: e for e in det["exchanges"]}
            assert ex_map["NSE"]["complete_years"] == [2023, 2024, 2025]
            assert ex_map["NSE"]["unverified_years"] == [2026]
            assert ex_map["BSE"]["partial_years"] == [2023, 2024, 2025, 2026]
    finally:
        engine.dispose()
        invalidate_calendar_cache()


def test_step4g_live_db_preserves_v1_to_v5_and_verifies_consolidated_v6() -> None:
    """Verify persisted runtime DB v1..v6 integrity, parity, fail-closed bounds, and inactive v6."""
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
            r[0]: r
            for r in ro.execute(
                "SELECT version_seq, version_tag, parent_version_seq, manifest_sha256 "
                "FROM calendar_registry_versions WHERE version_seq IN (1, 2, 3, 4, 5, 6) ORDER BY version_seq"
            ).fetchall()
        }
        assert vers == {
            1: (1, "cal-v1-initial-unverified-seed", None, EXPECTED_V1_SHA),
            2: (2, "nse-cm-2023-candidate-v1", 1, EXPECTED_V2_SHA),
            3: (3, "nse-cm-2024-candidate-v1", 1, EXPECTED_V3_SHA),
            4: (4, "nse-cm-2025-candidate-v1", 1, EXPECTED_V4_SHA),
            5: (5, "nse-cm-2023-candidate-v2", 2, EXPECTED_V5_SHA),
            6: (6, CONSOLIDATED_TAG, 1, EXPECTED_V6_MANIFEST_SHA),
        }

        dups = ro.execute(
            "SELECT exchange, session_date FROM calendar_version_overrides WHERE version_seq=6 "
            "GROUP BY exchange, session_date HAVING COUNT(*) > 1"
        ).fetchall()
        assert dups == []

        bse1 = ro.execute(
            "SELECT session_date, override_id FROM calendar_version_overrides "
            "WHERE version_seq=1 AND exchange='BSE' ORDER BY session_date"
        ).fetchall()
        bse6 = ro.execute(
            "SELECT session_date, override_id FROM calendar_version_overrides "
            "WHERE version_seq=6 AND exchange='BSE' ORDER BY session_date"
        ).fetchall()
        assert len(bse1) == 34 and bse6 == bse1
    finally:
        ro.close()

    engine = make_engine(f"sqlite:///{LIVE_DB_PATH.as_posix()}")
    factory = make_session_factory(engine)
    try:
        with session_scope(factory) as session:
            assert get_active_calendar_version(session).version_seq == 1
            snap_v1 = load_calendar_snapshot(session, version_seq=1, cache=None, verify_manifest=True)
            snap_v3 = load_calendar_snapshot(session, version_seq=3, cache=None, verify_manifest=True)
            snap_v4 = load_calendar_snapshot(session, version_seq=4, cache=None, verify_manifest=True)
            snap_v5 = load_calendar_snapshot(session, version_seq=5, cache=None, verify_manifest=True)
            snap_v6 = load_calendar_snapshot(session, version_seq=6, cache=None, verify_manifest=True)

            assert snap_v6.version.manifest_sha256 == EXPECTED_V6_MANIFEST_SHA
            assert snap_v6.coverage_by_exchange["BSE"] == snap_v1.coverage_by_exchange["BSE"]

            for yr, ref_snap in ((2023, snap_v5), (2024, snap_v3), (2025, snap_v4)):
                slice_sha = compute_calendar_manifest_sha256(
                    coverage=[c for c in snap_v6.coverage_by_exchange["NSE"] if c.year == yr],
                    overrides=[o for (e, d), o in snap_v6.overrides.items() if e == "NSE" and d.year == yr],
                )
                assert slice_sha == ref_snap.version.manifest_sha256

            cal6 = load_versioned_exchange_calendar(session, version_seq=6, cache=None)
            assert _assert_year_resolution_parity(
                cal6, load_versioned_exchange_calendar(session, version_seq=5, cache=None), 2023
            ) == (246, 119)
            assert _assert_year_resolution_parity(
                cal6, load_versioned_exchange_calendar(session, version_seq=3, cache=None), 2024
            ) == (249, 117)
            assert _assert_year_resolution_parity(
                cal6, load_versioned_exchange_calendar(session, version_seq=4, cache=None), 2025
            ) == (249, 116)

            with pytest.raises(CalendarCoverageError):
                cal6.resolve_session("NSE", date(2026, 2, 2))
            with pytest.raises(UnverifiedCalendarHorizonError):
                cal6.resolve_session("NSE", date(2027, 1, 4))
            with pytest.raises(CalendarCoverageError):
                cal6.resolve_session("BSE", date(2024, 1, 20))
    finally:
        engine.dispose()
        invalidate_calendar_cache()
