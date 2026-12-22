"""Phase 4G-2 Step 4F-C regression tests for consolidation safety fixes in calendar_ingestion.py."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, time, timezone
import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
from unittest.mock import patch

from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import OperationalError

from app.database.session import make_engine, make_session_factory, session_scope
from app.execution.live_disabled import live_order_routing_enabled
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    RegistryUnavailableError,
    SessionType,
    SessionWindowType,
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
    CalendarVersionOverride,
    ExchangeCalendarCoverage,
)
from app.services.calendar_ingestion import (
    ingest_candidate_manifest,
    ingest_official_calendar_bundle,
    load_candidate_manifest_bundle,
    verify_candidate_snapshot,
)
from app.services.calendar_registry import (
    get_active_calendar_version,
    invalidate_calendar_cache,
    load_calendar_snapshot,
    load_versioned_exchange_calendar,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
LIVE_DB_PATH = REPO_ROOT / "data" / "legendquant.db"

EXPECTED_V1_SHA = "bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0"
EXPECTED_V2_SHA = "ea6d5130deedb11928989d8217e6995e22addd1cc0be6ca709a9cf947f93be60"
EXPECTED_V3_SHA = "9f3386e242e55446faf8d6c2e878c441f73f2c10e846bc2f057c1aebc4aac87f"
EXPECTED_V4_SHA = "49a180d5ac1eba72b7116cfbdd6d1e837782f1914a8a0edd8481b7957ca57689"
EXPECTED_V5_SHA = "cbde44ff66ef304258aee804d8072d30cd8549672db6dc01b3a0d46ae5719ebb"


def _upgrade_temp_db(tmp_path: Path, name: str = "step4fc.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    engine = make_engine(url)
    return db_path, url, engine, make_session_factory(engine)


def _db_table_counts(factory) -> tuple[int, int, int, int, int, int, int]:
    with session_scope(factory) as session:
        return (
            session.query(CalendarRegistryVersion).count(),
            session.query(ExchangeCalendarCoverage).count(),
            session.query(CalendarSessionOverride).count(),
            session.query(CalendarSessionWindow).count(),
            session.query(CalendarVersionOverride).count(),
            session.query(CalendarRegistryAuditLog).count(),
            session.get(CalendarRegistryState, 1).active_version_seq,
        )


def test_step4fc_blocker1_imports_cleanly_and_wraps_post_flush_db_and_os_errors_atomically(
    tmp_path: Path,
) -> None:
    """Blocker #1: fresh import has zero cycles; SQLAlchemyError & OSError roll back cleanly as RegistryUnavailableError."""
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            (
                "import app.services.calendar_ingestion as ci; "
                "from app.market_data.calendar import RegistryUnavailableError; "
                "assert ci.RegistryUnavailableError is RegistryUnavailableError"
            ),
        ],
        cwd=str(REPO_ROOT),
        env={**os.environ, "PYTHONPATH": str(REPO_ROOT / "backend")},
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr

    _, _, engine, factory = _upgrade_temp_db(tmp_path, "b1_errors.db")
    try:
        before_counts = _db_table_counts(factory)
        cause_db = OperationalError("INSERT", {}, Exception("simulated disk I/O error"))
        with patch("app.services.calendar_ingestion._record_audit", side_effect=cause_db):
            with pytest.raises(RegistryUnavailableError) as exc_db:
                ingest_candidate_manifest(
                    factory,
                    manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
                    activate=False,
                )
        assert exc_db.value.__cause__ is cause_db
        assert _db_table_counts(factory) == before_counts

        cause_os = OSError("simulated filesystem failure post-flush")
        with patch("app.services.calendar_ingestion._record_audit", side_effect=cause_os):
            with pytest.raises(RegistryUnavailableError) as exc_os:
                ingest_candidate_manifest(
                    factory,
                    manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
                    activate=False,
                )
        assert exc_os.value.__cause__ is cause_os
        assert _db_table_counts(factory) == before_counts

        # Unrelated programming error must NOT be swallowed into RegistryUnavailableError.
        with patch(
            "app.services.calendar_ingestion._record_audit",
            side_effect=RuntimeError("unexpected internal programming bug"),
        ):
            with pytest.raises(RuntimeError, match="unexpected internal programming bug"):
                ingest_candidate_manifest(
                    factory,
                    manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
                    activate=False,
                )
        assert _db_table_counts(factory) == before_counts
    finally:
        engine.dispose()


def test_step4fc_blocker2_replace_base_exchange_years_drops_stale_dates_without_touching_other_years_or_bse(
    tmp_path: Path,
) -> None:
    """Blocker #2: replacing (NSE, 2023) drops omitted stale dates while preserving NSE 2024, BSE, and base."""
    _, _, engine, factory = _upgrade_temp_db(tmp_path, "b2_stale_dates.db")
    try:
        # Build base multi-exchange + multi-year snapshot:
        # v1 (active, BSE 2023-2026 partial + 34 overrides) -> v2 (v1 + NSE 2024) -> v3 (v2 + NSE 2023 incl extra stale dates)
        res_nse24 = ingest_candidate_manifest(
            factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2024],
            base_version_seq=1,
            replace_base_exchange_years=True,
            activate=False,
        )
        assert res_nse24.version_seq == 2

        base_2023 = json.loads(NSE_CANDIDATE_MANIFEST_PATHS[2023].read_text(encoding="utf-8"))
        base_2023["version_tag"] = "nse-2023-with-stale-dates"
        # Inject an erroneous extra weekday closed_holiday on 2023-03-16 into NSE/CMTR/54757 summary + records
        base_2023["official_source_documents"][0]["records"].append(
            {
                "session_date": "2023-03-16",
                "session_type": "closed_holiday",
                "is_open": False,
                "verification_status": "verified",
                "applicable_segments": ["CM", "Equity"],
                "windows": [],
                "notes": "Erroneous stale holiday fixture to be dropped",
            }
        )
        base_2023["trading_holidays"].append(
            {
                "date": "2023-03-16",
                "day": "Thursday",
                "holiday_name": "Erroneous stale holiday fixture",
                "circular_id": "NSE/CMTR/54757",
                "source_sha256": base_2023["official_source_documents"][0]["source_sha256"],
                "applicable_segments": ["CM", "Equity"],
            }
        )
        p_base_stale = tmp_path / "nse_2023_stale.json"
        p_base_stale.write_text(json.dumps(base_2023), encoding="utf-8")

        res_base = ingest_candidate_manifest(
            factory,
            manifest_path=p_base_stale,
            base_version_seq=res_nse24.version_seq,
            replace_base_exchange_years=True,
            activate=False,
        )
        v_base = res_base.version_seq
        assert v_base == 3

        # Replacement NSE 2023 omits BOTH 2023-03-11 (weekend_closed) AND 2023-03-16 (erroneous holiday).
        repl_2023 = json.loads(NSE_CANDIDATE_MANIFEST_PATHS[2023].read_text(encoding="utf-8"))
        repl_2023["version_tag"] = "nse-2023-cleaned-replacement"
        for doc in repl_2023["official_source_documents"]:
            if doc["circular_id"] == "NSE/CMTR/55911":
                doc["records"] = [r for r in doc["records"] if r["session_date"] != "2023-03-11"]
        p_repl = tmp_path / "nse_2023_repl.json"
        p_repl.write_text(json.dumps(repl_2023), encoding="utf-8")

        res_repl = ingest_candidate_manifest(
            factory,
            manifest_path=p_repl,
            base_version_seq=v_base,
            replace_base_exchange_years=True,
            activate=False,
            created_by="step4fc_test",
        )
        v_repl = res_repl.version_seq
        assert v_repl == 4
        assert res_repl.activated is False

        with session_scope(factory) as session:
            # Active v1 remains unchanged and BSE untouched.
            assert get_active_calendar_version(session).version_seq == 1

            # Base v3 remains immutable with stale dates intact.
            snap_base = load_calendar_snapshot(session, version_seq=v_base, cache=None, verify_manifest=True)
            assert ("NSE", date(2023, 3, 11)) in snap_base.overrides
            assert ("NSE", date(2023, 3, 16)) in snap_base.overrides

            # Replaced v4 MUST NOT retain either omitted stale date from NSE 2023!
            snap_repl = load_calendar_snapshot(session, version_seq=v_repl, cache=None, verify_manifest=True)
            assert ("NSE", date(2023, 3, 11)) not in snap_repl.overrides
            assert ("NSE", date(2023, 3, 16)) not in snap_repl.overrides

            # Remaining 29 NSE 2023 dates (including 2023-03-15 PR, Bakri Id swap, Muhurat) remain present.
            nse_2023_keys = {k for k in snap_repl.overrides if k[0] == "NSE" and k[1].year == 2023}
            assert len(nse_2023_keys) == 29
            cal_repl = load_versioned_exchange_calendar(session, version_seq=v_repl)
            assert cal_repl.is_trading_day("NSE", date(2023, 3, 16)) is True
            assert [w.session_site for w in cal_repl.resolve_session("NSE", date(2023, 3, 15)).windows] == ["PR"] * 5
            assert cal_repl.is_trading_day("NSE", date(2023, 6, 28)) is True
            assert cal_repl.is_trading_day("NSE", date(2023, 6, 29)) is False
            assert cal_repl.is_trading_day("NSE", date(2023, 11, 12)) is True

            # Unrelated NSE 2024 & all BSE 2023-2026 records remain completely preserved.
            snap_v1 = load_calendar_snapshot(session, version_seq=1, cache=None, verify_manifest=True)
            bse_v1_keys = {k for k in snap_v1.overrides if k[0] == "BSE"}
            bse_repl_keys = {k for k in snap_repl.overrides if k[0] == "BSE"}
            assert bse_repl_keys == bse_v1_keys
            assert [c.coverage_status.value for c in snap_repl.coverage_by_exchange["BSE"]] == ["partial"] * 4

            nse_2024_orig = load_calendar_snapshot(session, version_seq=2, cache=None, verify_manifest=True)
            nse_2024_keys_orig = {k for k in nse_2024_orig.overrides if k[0] == "NSE" and k[1].year == 2024}
            nse_2024_keys_repl = {k for k in snap_repl.overrides if k[0] == "NSE" and k[1].year == 2024}
            assert nse_2024_keys_repl == nse_2024_keys_orig
            assert cal_repl.resolve_session("NSE", date(2024, 1, 20), require_verified_windows=True).is_open is True

            # Audit metadata clarifies carried coverage groups separately from ingested assessments.
            audit = session.scalar(
                select(CalendarRegistryAuditLog).where(
                    CalendarRegistryAuditLog.version_seq == v_repl,
                    CalendarRegistryAuditLog.action == "version_created",
                )
            )
            assert audit is not None
            ap = json.loads(audit.payload_json)
            assert ap["base_version_seq"] == v_base
            assert "NSE:2024" in ap["carried_coverage_groups"]
            assert "BSE:2024" in ap["carried_coverage_groups"]

        # Mid-transaction rollback leaves replacement completely clean.
        counts_before = _db_table_counts(factory)
        repl_fail = dict(repl_2023)
        repl_fail["version_tag"] = "nse-2023-repl-rollback"
        p_fail = tmp_path / "nse_2023_repl_fail.json"
        p_fail.write_text(json.dumps(repl_fail), encoding="utf-8")
        with patch(
            "app.services.calendar_ingestion._record_audit",
            side_effect=OperationalError("FLUSH", {}, Exception("simulated rollback")),
        ):
            with pytest.raises(RegistryUnavailableError):
                ingest_candidate_manifest(
                    factory,
                    manifest_path=p_fail,
                    base_version_seq=v_base,
                    replace_base_exchange_years=True,
                    dedupe_by_source_digest=False,
                    activate=False,
                )
        assert _db_table_counts(factory) == counts_before

        # Preserve replace_base_exchange_years=False conflict rejection behavior unchanged!
        repl_conflict = dict(repl_2023)
        repl_conflict["version_tag"] = "nse-2023-replace-false-conflict"
        p_conf = tmp_path / "nse_2023_conf.json"
        p_conf.write_text(json.dumps(repl_conflict), encoding="utf-8")
        with pytest.raises(CalendarDomainError) as conf_exc:
            ingest_candidate_manifest(
                factory,
                manifest_path=p_conf,
                base_version_seq=v_base,
                replace_base_exchange_years=False,
                activate=False,
            )
        assert conf_exc.value.error_code == "calendar_source_conflict"
    finally:
        engine.dispose()


def test_step4fc_blocker3_post_merge_idempotency_provenance_and_concurrency_safety(
    tmp_path: Path,
) -> None:
    """Blocker #3: verifies standalone & NSE+BSE merged retries, altered payload/provenance rejection, and concurrency."""
    _, db_url, engine, factory = _upgrade_temp_db(tmp_path, "b3_idemp_conc.db")
    try:
        # 1. Standalone NSE-only ingest + retry idempotent_reuse=True
        r_nse = ingest_candidate_manifest(
            factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
            activate=False,
        )
        r_nse_rep = ingest_candidate_manifest(
            factory,
            manifest_path=NSE_CANDIDATE_MANIFEST_PATHS[2023],
            activate=False,
        )
        assert r_nse.version_seq == 2 and r_nse.idempotent_reuse is False
        assert r_nse_rep.version_seq == 2 and r_nse_rep.idempotent_reuse is True

        # 2. NSE + BSE merged layered ingestion against base v1 (carrying BSE partial + NSE 2024-2026 unverified)
        m_layered = json.loads(NSE_CANDIDATE_MANIFEST_PATHS[2023].read_text(encoding="utf-8"))
        m_layered["version_tag"] = "nse-2023-bse-layered-v1"
        p_layered = tmp_path / "layered.json"
        p_layered.write_text(json.dumps(m_layered), encoding="utf-8")

        r_lay1 = ingest_candidate_manifest(
            factory,
            manifest_path=p_layered,
            base_version_seq=1,
            replace_base_exchange_years=True,
            activate=False,
        )
        v_lay = r_lay1.version_seq
        assert v_lay == 3 and r_lay1.idempotent_reuse is False
        assert r_lay1.override_count == 64  # 30 NSE 2023 + 34 BSE v1 overrides

        # Retry identical merged call -> MUST reuse idempotently (previously failed with CalendarConcurrencyError!)
        r_lay2 = ingest_candidate_manifest(
            factory,
            manifest_path=p_layered,
            base_version_seq=1,
            replace_base_exchange_years=True,
            activate=False,
        )
        assert r_lay2.version_seq == v_lay and r_lay2.idempotent_reuse is True
        assert r_lay2.override_count == 64

        # Retry same merged call under new version_tag -> dedupe_by_source_digest reuses v_lay cleanly!
        m_layered_retag = dict(m_layered)
        m_layered_retag["version_tag"] = "nse-2023-bse-layered-v1-dedupe"
        p_retag = tmp_path / "layered_retag.json"
        p_retag.write_text(json.dumps(m_layered_retag), encoding="utf-8")
        r_lay_dedupe = ingest_candidate_manifest(
            factory,
            manifest_path=p_retag,
            base_version_seq=1,
            replace_base_exchange_years=True,
            activate=False,
        )
        assert r_lay_dedupe.version_seq == v_lay and r_lay_dedupe.idempotent_reuse is True

        counts_stable = _db_table_counts(factory)

        # 3. Same tag with altered session payload MUST fail closed with CalendarConcurrencyError
        m_alt_payload = json.loads(p_layered.read_text(encoding="utf-8"))
        for doc in m_alt_payload["official_source_documents"]:
            if doc["circular_id"] == "NSE/CMTR/55911":
                for rec in doc["records"]:
                    if rec["session_date"] == "2023-03-14":
                        for w in rec["windows"]:
                            w["session_site"] = "PR"
        p_alt_payload = tmp_path / "alt_payload.json"
        p_alt_payload.write_text(json.dumps(m_alt_payload), encoding="utf-8")
        with pytest.raises(CalendarConcurrencyError, match="already exists with different"):
            ingest_candidate_manifest(
                factory,
                manifest_path=p_alt_payload,
                base_version_seq=1,
                replace_base_exchange_years=True,
                activate=False,
            )
        assert _db_table_counts(factory) == counts_stable

        # 4. Same tag with IDENTICAL session records/manifest_sha256 but ALTERED provenance MUST fail closed!
        m_alt_prov = json.loads(p_layered.read_text(encoding="utf-8"))
        m_alt_prov["official_source_documents"][3]["source_url"] = (
            "https://nsearchives.nseindia.com/content/circulars/CMTR55911_ALTERED.pdf"
        )
        p_alt_prov = tmp_path / "alt_prov.json"
        p_alt_prov.write_text(json.dumps(m_alt_prov), encoding="utf-8")
        # Wait: source_url is also on override, changing manifest_sha256 AND source_bundle_sha256;
        # also test publication/title change on a document with records=[] or document_title change!
        with pytest.raises(CalendarConcurrencyError, match="already exists with different"):
            ingest_candidate_manifest(
                factory,
                manifest_path=p_alt_prov,
                base_version_seq=1,
                replace_base_exchange_years=True,
                activate=False,
            )
        m_alt_title = json.loads(p_layered.read_text(encoding="utf-8"))
        m_alt_title["official_source_documents"][3]["document_title"] = "Altered Circular Title Provenance"
        p_alt_title = tmp_path / "alt_title.json"
        p_alt_title.write_text(json.dumps(m_alt_title), encoding="utf-8")
        with pytest.raises(CalendarConcurrencyError, match="already exists with different"):
            ingest_candidate_manifest(
                factory,
                manifest_path=p_alt_title,
                base_version_seq=1,
                replace_base_exchange_years=True,
                activate=False,
            )
        assert _db_table_counts(factory) == counts_stable

        # 5. Concurrent identical calls against base v1 create exactly ONE version cleanly!
        m_conc_ok = json.loads(p_layered.read_text(encoding="utf-8"))
        m_conc_ok["version_tag"] = "nse-2023-bse-concurrent-ok"
        p_conc_ok = tmp_path / "conc_ok.json"
        p_conc_ok.write_text(json.dumps(m_conc_ok), encoding="utf-8")

        eng1, eng2 = make_engine(db_url), make_engine(db_url)
        fac1, fac2 = make_session_factory(eng1), make_session_factory(eng2)
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                f1 = pool.submit(
                    ingest_candidate_manifest,
                    fac1,
                    manifest_path=p_conc_ok,
                    base_version_seq=1,
                    replace_base_exchange_years=True,
                    dedupe_by_source_digest=False,
                    activate=False,
                )
                f2 = pool.submit(
                    ingest_candidate_manifest,
                    fac2,
                    manifest_path=p_conc_ok,
                    base_version_seq=1,
                    replace_base_exchange_years=True,
                    dedupe_by_source_digest=False,
                    activate=False,
                )
                results = [f1.result(), f2.result()]
            assert {r.version_seq for r in results} == {4}
            assert sorted(r.idempotent_reuse for r in results) == [False, True]
            assert _db_table_counts(factory)[0] == 4

            # 6. Concurrent conflicting payloads under same tag -> 1 winner + 1 CalendarConcurrencyError
            m_c1 = json.loads(p_layered.read_text(encoding="utf-8"))
            m_c1["version_tag"] = "nse-2023-bse-concurrent-conflict"
            p_c1 = tmp_path / "conc_c1.json"
            p_c1.write_text(json.dumps(m_c1), encoding="utf-8")
            m_c2 = json.loads(p_alt_payload.read_text(encoding="utf-8"))
            m_c2["version_tag"] = "nse-2023-bse-concurrent-conflict"
            p_c2 = tmp_path / "conc_c2.json"
            p_c2.write_text(json.dumps(m_c2), encoding="utf-8")

            with ThreadPoolExecutor(max_workers=2) as pool:
                fc1 = pool.submit(
                    ingest_candidate_manifest,
                    fac1,
                    manifest_path=p_c1,
                    base_version_seq=1,
                    replace_base_exchange_years=True,
                    dedupe_by_source_digest=False,
                    activate=False,
                )
                fc2 = pool.submit(
                    ingest_candidate_manifest,
                    fac2,
                    manifest_path=p_c2,
                    base_version_seq=1,
                    replace_base_exchange_years=True,
                    dedupe_by_source_digest=False,
                    activate=False,
                )
                winners, errors = [], []
                for fut in (fc1, fc2):
                    try:
                        winners.append(fut.result().version_seq)
                    except CalendarConcurrencyError as exc:
                        errors.append(exc)
            assert winners == [5] and len(errors) == 1
            assert _db_table_counts(factory)[0] == 5
        finally:
            eng1.dispose()
            eng2.dispose()

        # Registry v1 remains active & activate=True on v1-layered (incomplete BSE/NSE) remains fail closed!
        m_act = json.loads(p_layered.read_text(encoding="utf-8"))
        m_act["version_tag"] = "should-not-activate-partial"
        p_act = tmp_path / "partial_act.json"
        p_act.write_text(json.dumps(m_act), encoding="utf-8")
        _, act_bundle, _ = load_candidate_manifest_bundle(p_act)
        with pytest.raises(CalendarCoverageError):
            ingest_official_calendar_bundle(
                factory,
                bundle=act_bundle,
                base_version_seq=1,
                replace_base_exchange_years=True,
                activate=True,
            )
        with session_scope(factory) as session:
            assert get_active_calendar_version(session).version_seq == 1
    finally:
        engine.dispose()
        invalidate_calendar_cache()


def test_step4fc_live_db_v1_to_v5_fail_closed_and_live_trading_invariants() -> None:
    """Confirm local runtime DB v1..v5, fail-closed guards, SAMPLE isolation, and live trading disabled."""
    assert live_order_routing_enabled() is False
    assert SyntheticSampleCalendarAdapter().is_trading_day("SAMPLE", date(2026, 1, 15)) is True

    if not LIVE_DB_PATH.exists():
        return

    ro = sqlite3.connect(f"file:{LIVE_DB_PATH.as_posix()}?mode=ro", uri=True)
    try:
        assert ro.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert ro.execute("PRAGMA foreign_key_check").fetchall() == []
        assert len(ro.execute("SELECT name FROM sqlite_master WHERE type='trigger'").fetchall()) == 13
        assert ro.execute("SELECT active_version_seq FROM calendar_registry_state").fetchone() == (1,)
        rows = {
            r[0]: r
            for r in ro.execute(
                "SELECT version_seq, version_tag, parent_version_seq, manifest_sha256 "
                "FROM calendar_registry_versions WHERE version_seq IN (1, 2, 3, 4, 5) ORDER BY version_seq"
            ).fetchall()
        }
        assert rows == {
            1: (1, "cal-v1-initial-unverified-seed", None, EXPECTED_V1_SHA),
            2: (2, "nse-cm-2023-candidate-v1", 1, EXPECTED_V2_SHA),
            3: (3, "nse-cm-2024-candidate-v1", 1, EXPECTED_V3_SHA),
            4: (4, "nse-cm-2025-candidate-v1", 1, EXPECTED_V4_SHA),
            5: (5, "nse-cm-2023-candidate-v2", 2, EXPECTED_V5_SHA),
        }
    finally:
        ro.close()

    eng = make_engine(f"sqlite:///{LIVE_DB_PATH.as_posix()}")
    try:
        with session_scope(make_session_factory(eng)) as session:
            cal_v1 = load_versioned_exchange_calendar(session)
            for dt in (date(2023, 3, 15), date(2026, 2, 2), date(2027, 1, 4)):
                with pytest.raises(CalendarCoverageError):
                    cal_v1.resolve_session("NSE", dt)
            with pytest.raises(CalendarCoverageError):
                cal_v1.resolve_session("BSE", date(2024, 1, 20))

            cal_v5 = load_versioned_exchange_calendar(session, version_seq=5)
            with pytest.raises(CalendarCoverageError):
                cal_v5.resolve_session("BSE", date(2023, 3, 15))
            with pytest.raises(UnverifiedCalendarHorizonError):
                cal_v5.resolve_session("NSE", date(2026, 2, 2))
            with pytest.raises(UnverifiedCalendarHorizonError):
                cal_v5.resolve_session("NSE", date(2027, 1, 4))
    finally:
        eng.dispose()
        invalidate_calendar_cache()
