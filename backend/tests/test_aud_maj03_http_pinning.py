"""AUD-MAJ-03 regression tests: safe research-only HTTP calendar pinning, provenance, and runtime boundaries."""

from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.core.config import Settings
from app.database.session import make_engine, session_scope
from app.execution.live_disabled import live_order_routing_enabled
from app.main import create_app
from app.market_data.bars import Bar
from app.market_data.calendar import CoverageStatus, KNOWN_NSE_BSE_HOLIDAYS
from app.models.tables import Instrument, ResearchRun
from app.services import (
    CoverageRecordInput,
    activate_calendar_version,
    create_calendar_version,
    get_active_calendar_version,
    get_or_create_instrument,
    ingest_bars,
    invalidate_calendar_cache,
    load_versioned_exchange_calendar,
)
from calendar_test_helpers import TEST_FIXTURE_SHA256, TEST_VERIFIED_AT, seed_test_verified_calendar

REPO_ROOT = Path(__file__).resolve().parents[2]
AUTH_HEADERS = {"Authorization": "Bearer aud-maj-03-secret-token"}


def _upgrade_db(tmp_path: Path, name: str = "aud_maj03.db") -> tuple[Path, str]:
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    return db_path, url


def _client_for_url(url: str) -> tuple[TestClient, object]:
    settings = Settings(database_url=url, api_token="aud-maj-03-secret-token")
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine, auto_create_schema=False)
    return TestClient(app), engine


def _make_2024_nse_bars(
    symbol: str,
    cal,
    *,
    start_price: Decimal = Decimal("1000.00"),
    skip_dates: set[date] | None = None,
) -> list[Bar]:
    bars: list[Bar] = []
    cur = date(2024, 1, 1)
    idx = 0
    skipped = skip_dates or set()
    while cur <= date(2024, 12, 31):
        res = cal.resolve_session("NSE", cur)
        if res.is_open and cur not in skipped:
            wave = Decimal((idx % 7) - 3) * Decimal("1.25")
            px = (start_price + Decimal(idx) * Decimal("2.10") + wave).quantize(Decimal("0.01"))
            bars.append(
                Bar(
                    symbol=symbol,
                    exchange="NSE",
                    timeframe="1d",
                    bar_time=f"{cur.isoformat()}T09:15:00+05:30",
                    open=px,
                    high=(px + Decimal("6.00")).quantize(Decimal("0.01")),
                    low=(px - Decimal("4.50")).quantize(Decimal("0.01")),
                    close=(px + Decimal("1.75")).quantize(Decimal("0.01")),
                    volume=200_000 + idx * 750,
                    source="historical_csv",
                    quality_status="ok",
                )
            )
            idx += 1
        cur += timedelta(days=1)
    return bars


def test_aud_maj03_research_candidate_pinning_history_and_active_parity(tmp_path: Path) -> None:
    """Tests Section 9A & 9B: inactive candidate pinning vs active calendar parity & dynamic history."""
    _db_path, url = _upgrade_db(tmp_path, "cand_and_active.db")
    client, engine = _client_for_url(url)
    invalidate_calendar_cache()
    try:
        # Active v1 remains default (NSE unverified, BSE partial); seed inactive verified candidate v2
        cand_v2 = seed_test_verified_calendar(
            engine,
            exchanges=("NSE", "BSE"),
            years=(2024,),
            holidays=KNOWN_NSE_BSE_HOLIDAYS,
            version_tag="cand-nse-bse-2024-v2",
            activate=False,
        )
        assert cand_v2.version_seq == 2

        with session_scope(client.app.state.session_factory) as s:
            active_v1 = get_active_calendar_version(s)
            assert active_v1.version_seq == 1
            active_v1_tag = active_v1.version_tag
            cal2 = load_versioned_exchange_calendar(s, version_seq=cand_v2.version_seq)

            rel = get_or_create_instrument(
                s,
                symbol="RELIANCE",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
                sector="Energy",
                market_cap=Decimal("18500000000000.00"),
            )
            bench = get_or_create_instrument(
                s,
                symbol="NIFTY50",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
            )
            rel_bars = _make_2024_nse_bars("RELIANCE", cal2, start_price=Decimal("2400.00"))
            bench_bars = _make_2024_nse_bars("NIFTY50", cal2, start_price=Decimal("21000.00"))
            ingest_bars(
                s,
                rel_bars,
                instrument=rel,
                calendar_port=cal2,
                calendar_version_seq=cand_v2.version_seq,
                provenance="historical_import",
                check_missing_sessions=False,
            )
            ingest_bars(
                s,
                bench_bars,
                instrument=bench,
                calendar_port=cal2,
                calendar_version_seq=cand_v2.version_seq,
                provenance="historical_import",
            )
            rel_id, bench_id = rel.id, bench.id

            # Seed one legacy_pre_0007 historical ResearchRun row to verify None handling in history
            legacy_row = ResearchRun(
                run_type="backtest",
                strategy_code="sample_sma_volume",
                strategy_category="Baseline",
                universe_mode="real_only",
                symbols_json='["LEGACY@NSE"]',
                timeframe="1d",
                calendar_version_seq=None,
                calendar_version_tag=None,
                calendar_mode="legacy_pre_0007",
                summary_json="{}",
            )
            s.add(legacy_row)
            s.flush()
            legacy_run_id = legacy_row.id

        # Without pinning, all four research routes fail closed on active unverified v1
        for path, body in [
            ("/api/v1/research/scanner", {"exchanges": ["NSE"], "save_history": False}),
            ("/api/v1/research/backtest", {"strategy_code": "quant_momentum", "instrument_ids": [rel_id]}),
            ("/api/v1/research/walk-forward", {"strategy_code": "quant_momentum", "instrument_ids": [rel_id], "n_splits": 2}),
            ("/api/v1/research/compare", {"strategy_codes": ["quant_momentum", "quant_mean_reversion"], "instrument_ids": [rel_id]}),
        ]:
            fail_resp = client.post(path, json=body, headers=AUTH_HEADERS)
            assert fail_resp.status_code == 422
            assert fail_resp.json()["error_code"] == "calendar_coverage_incomplete"
            assert fail_resp.json()["version_seq"] == 1

        # A. Pin inactive verified candidate v2 across all four POST endpoints
        r_scan = client.post(
            "/api/v1/research/scanner",
            json={
                "exchanges": ["NSE"],
                "benchmark_instrument_id": bench_id,
                "save_history": True,
                "calendar_version_seq": cand_v2.version_seq,
            },
            headers=AUTH_HEADERS,
        )
        r_bt = client.post(
            "/api/v1/research/backtest",
            json={
                "strategy_code": "quant_momentum",
                "instrument_ids": [rel_id],
                "benchmark_instrument_id": bench_id,
                "calendar_version_seq": cand_v2.version_seq,
            },
            headers=AUTH_HEADERS,
        )
        r_wf = client.post(
            "/api/v1/research/walk-forward",
            json={
                "strategy_code": "quant_momentum",
                "instrument_ids": [rel_id],
                "benchmark_instrument_id": bench_id,
                "n_splits": 2,
                "calendar_version_seq": cand_v2.version_seq,
            },
            headers=AUTH_HEADERS,
        )
        r_cmp = client.post(
            "/api/v1/research/compare",
            json={
                "strategy_codes": ["quant_momentum", "quant_mean_reversion"],
                "instrument_ids": [rel_id],
                "benchmark_instrument_id": bench_id,
                "calendar_version_seq": cand_v2.version_seq,
            },
            headers=AUTH_HEADERS,
        )

        run_ids: list[str] = []
        for resp in (r_scan, r_bt, r_wf, r_cmp):
            assert resp.status_code == 200, resp.text
            data = resp.json()
            assert data["calendar_version_seq"] == cand_v2.version_seq
            assert data["calendar_version_tag"] == cand_v2.version_tag
            assert data["calendar_mode"] == "verified_registry"
            assert data["is_active_calendar"] is False
            joined_warn = " ".join(data["warnings"]).lower()
            assert f"version_seq={cand_v2.version_seq}" in joined_warn
            assert cand_v2.version_tag.lower() in joined_warn
            assert f"version_seq={active_v1.version_seq}" in joined_warn
            assert active_v1_tag.lower() in joined_warn
            assert "not promoted for runtime paper trading" in joined_warn
            assert data["run_id"]
            run_ids.append(data["run_id"])

        # Global active version MUST remain v1
        cal_status = client.get("/api/v1/calendar/status", headers=AUTH_HEADERS)
        assert cal_status.status_code == 200
        assert cal_status.json()["active_version_seq"] == 1

        # Persisted ResearchRun rows match v2 & contain no stale is_active_calendar snapshot in summary_json
        with session_scope(client.app.state.session_factory) as s:
            for rid in run_ids:
                row = s.get(ResearchRun, rid)
                assert row is not None
                assert row.calendar_version_seq == cand_v2.version_seq
                assert row.calendar_version_tag == cand_v2.version_tag
                assert row.calendar_mode == "verified_registry"
                parsed_summary = json.loads(row.summary_json)
                assert parsed_summary.get("is_active_calendar") is None

        # Research history dynamically marks candidate v2 runs as False & legacy run as None
        hist = client.get("/api/v1/research/runs", headers=AUTH_HEADERS).json()
        by_id = {r["id"]: r for r in hist}
        for rid in run_ids:
            assert by_id[rid]["calendar_version_seq"] == cand_v2.version_seq
            assert by_id[rid]["calendar_version_tag"] == cand_v2.version_tag
            assert by_id[rid]["calendar_mode"] == "verified_registry"
            assert by_id[rid]["is_active_calendar"] is False
            det = client.get(f"/api/v1/research/runs/{rid}", headers=AUTH_HEADERS).json()
            assert det["is_active_calendar"] is False

        assert by_id[legacy_run_id]["calendar_mode"] == "legacy_pre_0007"
        assert by_id[legacy_run_id]["is_active_calendar"] is None

        # B. Activate v2 in this isolated test DB and confirm active parity (True & zero candidate warning)
        activate_calendar_version(
            client.app.state.session_factory,
            target_version_seq=cand_v2.version_seq,
            activated_by="pytest",
            reason="Test active calendar parity",
        )
        invalidate_calendar_cache()

        # History dynamically flips previously saved v2 runs to is_active_calendar=True without DB edits
        hist_after = {r["id"]: r for r in client.get("/api/v1/research/runs", headers=AUTH_HEADERS).json()}
        for rid in run_ids:
            assert hist_after[rid]["is_active_calendar"] is True
        assert hist_after[legacy_run_id]["is_active_calendar"] is None

        # Explicit pinning of active v2 and omitted pinning both return is_active_calendar=True and no warning
        for seq_opt in (None, cand_v2.version_seq):
            extra = {"calendar_version_seq": seq_opt} if seq_opt is not None else {}
            a_scan = client.post(
                "/api/v1/research/scanner",
                json={"exchanges": ["NSE"], "benchmark_instrument_id": bench_id, "save_history": False, **extra},
                headers=AUTH_HEADERS,
            )
            a_bt = client.post(
                "/api/v1/research/backtest",
                json={"strategy_code": "quant_momentum", "instrument_ids": [rel_id], "benchmark_instrument_id": bench_id, **extra},
                headers=AUTH_HEADERS,
            )
            a_wf = client.post(
                "/api/v1/research/walk-forward",
                json={"strategy_code": "quant_momentum", "instrument_ids": [rel_id], "benchmark_instrument_id": bench_id, "n_splits": 2, **extra},
                headers=AUTH_HEADERS,
            )
            a_cmp = client.post(
                "/api/v1/research/compare",
                json={"strategy_codes": ["quant_momentum", "quant_mean_reversion"], "instrument_ids": [rel_id], "benchmark_instrument_id": bench_id, **extra},
                headers=AUTH_HEADERS,
            )
            for resp in (a_scan, a_bt, a_wf, a_cmp):
                assert resp.status_code == 200, resp.text
                body = resp.json()
                assert body["calendar_version_seq"] == cand_v2.version_seq
                assert body["calendar_version_tag"] == cand_v2.version_tag
                assert body["calendar_mode"] == "verified_registry"
                assert body["is_active_calendar"] is True
                assert all("not promoted for runtime paper trading" not in w.lower() for w in body["warnings"])

        # Missing/unavailable registry state during history read safely resolves is_active_calendar=None without 503
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE calendar_registry_state"))
        invalidate_calendar_cache()
        hist_missing_state = {r["id"]: r for r in client.get("/api/v1/research/runs", headers=AUTH_HEADERS).json()}
        assert hist_missing_state[run_ids[0]]["is_active_calendar"] is None
    finally:
        invalidate_calendar_cache()
        client.close()
        engine.dispose()


def test_aud_maj03_invalid_versions_on_empty_sample_and_real_dbs(tmp_path: Path) -> None:
    """Tests Section 9C: 404 on unknown version_seq (incl. empty & SAMPLE-only DBs) and 422 on seq <= 0."""
    _db_path, url = _upgrade_db(tmp_path, "invalid_versions.db")
    client, engine = _client_for_url(url)
    invalidate_calendar_cache()
    try:
        # 1. Empty DB: seq=999999 -> 404; seq<=0 -> 422
        r_cov_404 = client.get("/api/v1/market-data/coverage?calendar_version_seq=999999", headers=AUTH_HEADERS)
        assert r_cov_404.status_code == 404
        assert r_cov_404.json()["error_code"] == "calendar_version_not_found"

        for bad_q in (0, -1):
            assert client.get(f"/api/v1/market-data/coverage?calendar_version_seq={bad_q}", headers=AUTH_HEADERS).status_code == 422

        for path, payload in [
            ("/api/v1/research/scanner", {"exchanges": ["NSE"]}),
            ("/api/v1/research/scanner", {"provenance_mode": "synthetic_sample", "include_sample": True}),
            ("/api/v1/research/backtest", {"strategy_code": "quant_momentum"}),
            ("/api/v1/research/walk-forward", {"strategy_code": "quant_momentum", "n_splits": 2}),
            ("/api/v1/research/compare", {"strategy_codes": ["quant_momentum"]}),
        ]:
            r404 = client.post(path, json={**payload, "calendar_version_seq": 999999}, headers=AUTH_HEADERS)
            assert r404.status_code == 404, (path, r404.text)
            assert r404.json()["error_code"] == "calendar_version_not_found"
            for bad_seq in (0, -5):
                r422 = client.post(path, json={**payload, "calendar_version_seq": bad_seq}, headers=AUTH_HEADERS)
                assert r422.status_code == 422

        # 2. SAMPLE-only DB: unknown seq=999999 MUST NOT bypass validation
        assert client.post("/api/v1/market-data/ingest-sample", headers=AUTH_HEADERS).status_code == 200
        with session_scope(client.app.state.session_factory) as s:
            sample_id = s.query(Instrument).filter(Instrument.symbol == "LQDEMO").one().id

        r_cov_sample_404 = client.get("/api/v1/market-data/coverage?calendar_version_seq=999999", headers=AUTH_HEADERS)
        assert r_cov_sample_404.status_code == 404
        assert r_cov_sample_404.json()["error_code"] == "calendar_version_not_found"

        for path, payload in [
            ("/api/v1/research/scanner", {"provenance_mode": "synthetic_sample", "include_sample": True}),
            ("/api/v1/research/backtest", {"strategy_code": "sample_sma_volume", "instrument_ids": [sample_id], "include_sample": True}),
            ("/api/v1/research/walk-forward", {"strategy_code": "sample_sma_volume", "instrument_ids": [sample_id], "include_sample": True, "n_splits": 2}),
            ("/api/v1/research/compare", {"strategy_codes": ["sample_sma_volume"], "instrument_ids": [sample_id], "include_sample": True}),
        ]:
            r404 = client.post(path, json={**payload, "calendar_version_seq": 999999}, headers=AUTH_HEADERS)
            assert r404.status_code == 404, (path, r404.text)
            assert r404.json()["error_code"] == "calendar_version_not_found"
    finally:
        invalidate_calendar_cache()
        client.close()
        engine.dispose()


def test_aud_maj03_coverage_and_sample_isolation_mixed_and_unverified_candidates(tmp_path: Path) -> None:
    """Tests Section 9D, 9E & 9F: mixed coverage isolation, SAMPLE isolation, and unverified failure."""
    _db_path, url = _upgrade_db(tmp_path, "cov_iso.db")
    client, engine = _client_for_url(url)
    invalidate_calendar_cache()
    try:
        cand_v2 = seed_test_verified_calendar(
            engine,
            exchanges=("NSE", "BSE"),
            years=(2024,),
            holidays=KNOWN_NSE_BSE_HOLIDAYS,
            version_tag="cand-complete-2024",
            activate=False,
        )
        # Seed inactive partial/unverified v3 candidate
        with session_scope(client.app.state.session_factory) as s:
            factory = client.app.state.session_factory
        cand_v3 = create_calendar_version(
            factory,
            version_tag="cand-partial-2024-v3",
            coverage_records=[
                CoverageRecordInput(
                    exchange="NSE",
                    year=2024,
                    coverage_status=CoverageStatus.PARTIAL,
                    coverage_start_date=date(2024, 1, 1),
                    coverage_end_date=date(2024, 6, 30),
                    annual_circular_id="PARTIAL-NSE-2024",
                    annual_source_url="test://partial-nse-2024",
                    annual_source_sha256=TEST_FIXTURE_SHA256,
                    verified_by="pytest_fixture",
                    verified_at=TEST_VERIFIED_AT,
                )
            ],
            overrides=[],
            activate=False,
            created_by="pytest",
        )

        # Ingest LQDEMO@SAMPLE cleanly first (default SAMPLE coverage works without pinning)
        assert client.post("/api/v1/market-data/ingest-sample", headers=AUTH_HEADERS).status_code == 200
        cov_sample_only = client.get("/api/v1/market-data/coverage", headers=AUTH_HEADERS)
        assert cov_sample_only.status_code == 200
        assert isinstance(cov_sample_only.json(), list)
        assert cov_sample_only.json()[0]["calendar_mode"] == "synthetic_sample"
        assert cov_sample_only.json()[0]["calendar_version_seq"] is None
        assert cov_sample_only.json()[0]["calendar_version_tag"] is None
        assert cov_sample_only.json()[0]["is_active_calendar"] is None

        # Passing existing cand_v2 to SAMPLE-only coverage keeps LQDEMO under synthetic_sample (NEVER real provenance)
        cov_sample_with_v2 = client.get(
            f"/api/v1/market-data/coverage?calendar_version_seq={cand_v2.version_seq}",
            headers=AUTH_HEADERS,
        )
        assert cov_sample_with_v2.status_code == 200
        s_row = cov_sample_with_v2.json()[0]
        assert s_row["symbol"] == "LQDEMO"
        assert s_row["calendar_mode"] == "synthetic_sample"
        assert s_row["calendar_version_seq"] is None
        assert s_row["calendar_version_tag"] is None
        assert s_row["is_active_calendar"] is None

        # Seed RELIANCE@NSE with one genuine trading-day gap (2024-02-15) + FUTURE27@NSE for horizon test
        with session_scope(factory) as s:
            cal2 = load_versioned_exchange_calendar(s, version_seq=cand_v2.version_seq)
            sample_id = s.query(Instrument).filter(Instrument.symbol == "LQDEMO").one().id
            rel = get_or_create_instrument(
                s,
                symbol="RELIANCE",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
                sector="Energy",
                market_cap=Decimal("18500000000000.00"),
            )
            rel_bars = _make_2024_nse_bars(
                "RELIANCE", cal2, start_price=Decimal("2400.00"), skip_dates={date(2024, 2, 15)}
            )
            ingest_bars(
                s,
                rel_bars,
                instrument=rel,
                calendar_port=cal2,
                calendar_version_seq=cand_v2.version_seq,
                provenance="historical_import",
                check_missing_sessions=False,
            )
            rel_id = rel.id

        # D. Default unpinned coverage fails closed against active unverified v1
        cov_default = client.get("/api/v1/market-data/coverage", headers=AUTH_HEADERS)
        assert cov_default.status_code == 422
        assert cov_default.json()["error_code"] == "calendar_coverage_incomplete"

        # Coverage pinned to cand_v2 preserves JSON list & independent SAMPLE vs NSE provenance
        cov_pinned = client.get(
            f"/api/v1/market-data/coverage?calendar_version_seq={cand_v2.version_seq}",
            headers=AUTH_HEADERS,
        )
        assert cov_pinned.status_code == 200, cov_pinned.text
        items = cov_pinned.json()
        assert isinstance(items, list)
        by_sym = {i["symbol"]: i for i in items}
        assert by_sym["RELIANCE"]["calendar_version_seq"] == cand_v2.version_seq
        assert by_sym["RELIANCE"]["calendar_version_tag"] == cand_v2.version_tag
        assert by_sym["RELIANCE"]["calendar_mode"] == "verified_registry"
        assert by_sym["RELIANCE"]["is_active_calendar"] is False
        assert "2024-02-15" in by_sym["RELIANCE"]["missing_sessions"]

        assert by_sym["LQDEMO"]["calendar_mode"] == "synthetic_sample"
        assert by_sym["LQDEMO"]["calendar_version_seq"] is None
        assert by_sym["LQDEMO"]["calendar_version_tag"] is None
        assert by_sym["LQDEMO"]["is_active_calendar"] is None

        # E. Pure SAMPLE research with real calendar_version_seq rejects with HTTP 400
        for path, payload in [
            ("/api/v1/research/scanner", {"provenance_mode": "synthetic_sample", "include_sample": True}),
            ("/api/v1/research/backtest", {"strategy_code": "sample_sma_volume", "instrument_ids": [sample_id], "include_sample": True}),
            ("/api/v1/research/walk-forward", {"strategy_code": "sample_sma_volume", "instrument_ids": [sample_id], "include_sample": True, "n_splits": 2}),
            ("/api/v1/research/compare", {"strategy_codes": ["sample_sma_volume"], "instrument_ids": [sample_id], "include_sample": True}),
        ]:
            r400 = client.post(path, json={**payload, "calendar_version_seq": cand_v2.version_seq}, headers=AUTH_HEADERS)
            assert r400.status_code == 400, (path, r400.text)
            assert r400.json()["error_code"] == "synthetic_calendar_isolation_violation"

        # Existing SAMPLE-only research without pinning works cleanly (is_active_calendar=None)
        sample_bt = client.post(
            "/api/v1/research/backtest",
            json={
                "strategy_code": "sample_sma_volume",
                "instrument_ids": [sample_id],
                "include_sample": True,
            },
            headers=AUTH_HEADERS,
        )
        assert sample_bt.status_code == 200
        assert sample_bt.json()["calendar_mode"] == "synthetic_sample"
        assert sample_bt.json()["calendar_version_seq"] is None
        assert sample_bt.json()["is_active_calendar"] is None

        # Mixed SAMPLE + real NSE research with cand_v2 follows documented isolation rules
        mixed_bt = client.post(
            "/api/v1/research/backtest",
            json={
                "strategy_code": "sample_sma_volume",
                "instrument_ids": [rel_id, sample_id],
                "include_sample": True,
                "calendar_version_seq": cand_v2.version_seq,
            },
            headers=AUTH_HEADERS,
        )
        assert mixed_bt.status_code == 200, mixed_bt.text
        assert sorted(mixed_bt.json()["symbols"]) == ["LQDEMO@SAMPLE", "RELIANCE@NSE"]
        assert mixed_bt.json()["calendar_version_seq"] == cand_v2.version_seq
        assert mixed_bt.json()["calendar_mode"] == "verified_registry"
        assert mixed_bt.json()["is_active_calendar"] is False
        assert any("not promoted for runtime paper trading" in w.lower() for w in mixed_bt.json()["warnings"])

        # F. Unverified (v1) and partial (v3) candidates fail closed cleanly without fallback
        for bad_seq in (1, cand_v3.version_seq):
            assert client.get(f"/api/v1/market-data/coverage?calendar_version_seq={bad_seq}", headers=AUTH_HEADERS).status_code == 422
            for path, payload in [
                ("/api/v1/research/scanner", {"exchanges": ["NSE"]}),
                ("/api/v1/research/backtest", {"strategy_code": "quant_momentum", "instrument_ids": [rel_id]}),
                ("/api/v1/research/walk-forward", {"strategy_code": "quant_momentum", "instrument_ids": [rel_id], "n_splits": 2}),
                ("/api/v1/research/compare", {"strategy_codes": ["quant_momentum"], "instrument_ids": [rel_id]}),
            ]:
                r_unv = client.post(path, json={**payload, "calendar_version_seq": bad_seq}, headers=AUTH_HEADERS)
                assert r_unv.status_code == 422
                assert r_unv.json()["error_code"] == "calendar_coverage_incomplete"

        # Horizon beyond cand_v2 (2027 bar) with cand_v2 -> 422 unverified_calendar_horizon
        with session_scope(factory) as s:
            fut = get_or_create_instrument(
                s, symbol="FUTURE27", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            s.flush()
            fut_id = fut.id
            from datetime import datetime, timezone
            from app.models.tables import Candle

            s.add(
                Candle(
                    instrument_id=fut_id,
                    timeframe="1d",
                    bar_time=datetime(2027, 1, 4, 3, 45, tzinfo=timezone.utc),
                    open=Decimal("100"),
                    high=Decimal("105"),
                    low=Decimal("95"),
                    close=Decimal("102"),
                    volume=50_000,
                    source="historical_csv",
                    quality_status="ok",
                )
            )
        r_hor = client.get(
            f"/api/v1/market-data/coverage?calendar_version_seq={cand_v2.version_seq}",
            headers=AUTH_HEADERS,
        )
        assert r_hor.status_code == 422
        assert r_hor.json()["error_code"] == "unverified_calendar_horizon"
    finally:
        invalidate_calendar_cache()
        client.close()
        engine.dispose()


def test_aud_maj03_runtime_and_market_scan_boundaries_remain_active_only(tmp_path: Path) -> None:
    """Tests Section 9G: market-data/scan & trading/risk routes stay strictly locked to active calendar."""
    _db_path, url = _upgrade_db(tmp_path, "runtime_bounds.db")
    client, engine = _client_for_url(url)
    invalidate_calendar_cache()
    try:
        cand_v2 = seed_test_verified_calendar(
            engine,
            exchanges=("NSE", "BSE"),
            years=(2024,),
            holidays=KNOWN_NSE_BSE_HOLIDAYS,
            version_tag="cand-runtime-guard-v2",
            activate=False,
        )
        assert client.post("/api/v1/market-data/ingest-sample", headers=AUTH_HEADERS).status_code == 200
        demo_acct = client.post("/api/v1/accounts/demo/seed", json={}, headers=AUTH_HEADERS).json()["account"]

        with session_scope(client.app.state.session_factory) as s:
            cal2 = load_versioned_exchange_calendar(s, version_seq=cand_v2.version_seq)
            rel = get_or_create_instrument(
                s,
                symbol="RELIANCE",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
                market_cap=Decimal("18500000000000.00"),
            )
            rel_bars = _make_2024_nse_bars("RELIANCE", cal2, start_price=Decimal("2400.00"))
            ingest_bars(
                s,
                rel_bars[:30],
                instrument=rel,
                calendar_port=cal2,
                calendar_version_seq=cand_v2.version_seq,
                provenance="historical_import",
            )
            rel_id = rel.id

        # Market scan & runtime routes MUST reject calendar_version_seq via StrictModel (422 extra_forbidden)
        for path, body in [
            ("/api/v1/market-data/scan", {"timeframe": "1d", "calendar_version_seq": cand_v2.version_seq}),
            ("/api/v1/backtests/run", {"instrument_id": rel_id, "calendar_version_seq": cand_v2.version_seq}),
            ("/api/v1/signals/generate", {"instrument_id": rel_id, "strategy_code": "sample_sma_volume", "calendar_version_seq": cand_v2.version_seq}),
            ("/api/v1/risk/evaluate", {"account_id": demo_acct["id"], "instrument_id": rel_id, "calendar_version_seq": cand_v2.version_seq}),
            ("/api/v1/orders", {"account_id": demo_acct["id"], "instrument_id": rel_id, "side": "BUY", "quantity": 1, "limit_price": "100", "calendar_version_seq": cand_v2.version_seq}),
            ("/api/v1/positions/reconcile-corporate-actions", {"account_id": demo_acct["id"], "calendar_version_seq": cand_v2.version_seq}),
        ]:
            rej = client.post(path, json=body, headers=AUTH_HEADERS)
            assert rej.status_code == 422, (path, rej.text)
            detail_str = json.dumps(rej.json())
            assert "extra_forbidden" in detail_str or "Extra inputs are not permitted" in detail_str

        # Even with verified inactive v2 in DB, market-data/scan, backtests/run, signals, risk fail closed against active v1
        for path, body in [
            ("/api/v1/market-data/scan", {"timeframe": "1d"}),
            ("/api/v1/backtests/run", {"instrument_id": rel_id}),
            ("/api/v1/signals/generate", {"instrument_id": rel_id, "strategy_code": "sample_sma_volume"}),
            ("/api/v1/risk/evaluate", {"account_id": demo_acct["id"], "instrument_id": rel_id}),
        ]:
            r_active = client.post(path, json=body, headers=AUTH_HEADERS)
            assert r_active.status_code == 422, (path, r_active.text)
            assert r_active.json()["error_code"] == "calendar_coverage_incomplete"
            assert r_active.json()["version_seq"] == 1

        # Activate v2 -> POST /api/v1/market-data/scan now succeeds & reports active provenance per exchange
        activate_calendar_version(
            client.app.state.session_factory,
            target_version_seq=cand_v2.version_seq,
            activated_by="pytest",
            reason="Verify active scan",
        )
        invalidate_calendar_cache()
        scan_ok = client.post("/api/v1/market-data/scan", json={"timeframe": "1d"}, headers=AUTH_HEADERS)
        assert scan_ok.status_code == 200, scan_ok.text
        by_sym = {row["symbol"]: row for row in scan_ok.json()}
        assert by_sym["RELIANCE"]["calendar_version_seq"] == cand_v2.version_seq
        assert by_sym["RELIANCE"]["calendar_version_tag"] == cand_v2.version_tag
        assert by_sym["RELIANCE"]["calendar_mode"] == "verified_registry"
        assert by_sym["RELIANCE"]["is_active_calendar"] is True
        assert by_sym["LQDEMO"]["calendar_mode"] == "synthetic_sample"
        assert by_sym["LQDEMO"]["calendar_version_seq"] is None
        assert by_sym["LQDEMO"]["calendar_version_tag"] is None
        assert by_sym["LQDEMO"]["is_active_calendar"] is None

        # OpenAPI /api/v1/calendar/* remains GET-only & live trading permanently disabled
        spec = client.get("/openapi.json").json()
        for p, methods in spec["paths"].items():
            if p.startswith("/api/v1/calendar"):
                assert set(methods.keys()) == {"get"}
        assert live_order_routing_enabled() is False
        assert client.get("/api/v1/health").json()["live_trading_enabled"] is False
    finally:
        invalidate_calendar_cache()
        client.close()
        engine.dispose()


def test_aud_maj03_def_maj03_01_unrelated_schemas_omit_is_active_calendar(tmp_path: Path) -> None:
    """DEF-MAJ03-01: IngestionLogResponse, RiskDecisionResponse, JournalEntryResponse must not expose is_active_calendar."""
    _db_path, url = _upgrade_db(tmp_path, "def_maj03_01.db")
    client, engine = _client_for_url(url)
    invalidate_calendar_cache()
    try:
        spec = client.get("/openapi.json").json()
        schemas = spec["components"]["schemas"]

        # Unrelated operational OrmResponse schemas MUST NOT expose is_active_calendar
        for schema_name in ("IngestionLogResponse", "RiskDecisionResponse", "JournalEntryResponse"):
            assert "is_active_calendar" not in schemas[schema_name]["properties"], schema_name

        # Legitimate calendar-aware research & market-data schemas MUST retain is_active_calendar
        for schema_name in (
            "InstrumentCoverageResponse",
            "InstrumentScanResponse",
            "MultiStockScanSummaryResponse",
            "ResearchBacktestResponse",
            "WalkForwardResponse",
            "StrategyComparisonResponse",
            "ResearchRunSummaryResponse",
            "ResearchRunDetailResponse",
        ):
            assert "is_active_calendar" in schemas[schema_name]["properties"], schema_name

        # Trigger live HTTP endpoints returning IngestionLogResponse, RiskDecisionResponse, JournalEntryResponse
        seed_test_verified_calendar(
            engine,
            exchanges=("NSE", "BSE"),
            years=(2024,),
            holidays=KNOWN_NSE_BSE_HOLIDAYS,
            version_tag="def-maj03-01-v2",
            activate=True,
        )
        invalidate_calendar_cache()

        mock_p = client.app.state.provider_registry.get("mock")
        mock_p.register_series(
            symbol="RELIANCE",
            exchange="NSE",
            timeframe="1d",
            bars=[
                Bar(
                    symbol="RELIANCE",
                    exchange="NSE",
                    timeframe="1d",
                    bar_time="2024-02-05T09:15:00+05:30",
                    open=Decimal("2500"),
                    high=Decimal("2510"),
                    low=Decimal("2490"),
                    close=Decimal("2505"),
                    volume=10_000,
                    source="mock",
                    quality_status="ok",
                )
            ],
        )
        r_ing = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "RELIANCE", "exchange": "NSE"},
            headers=AUTH_HEADERS,
        )
        assert r_ing.status_code == 200, r_ing.text
        logs = client.get("/api/v1/market-data/ingestion-logs", headers=AUTH_HEADERS)
        assert logs.status_code == 200
        assert len(logs.json()) >= 1
        assert logs.json()[0]["calendar_mode"] == "verified_registry"
        assert "is_active_calendar" not in logs.json()[0]

        # Run full SAMPLE paper workflow + risk evaluation -> check RiskDecisionResponse & JournalEntryResponse
        r_paper = client.post("/api/v1/paper-trading/run-sample", json={}, headers=AUTH_HEADERS)
        assert r_paper.status_code == 200, r_paper.text
        acct_id = r_paper.json()["account_id"]

        with session_scope(client.app.state.session_factory) as s:
            sample_id = s.query(Instrument).filter(Instrument.symbol == "LQDEMO").one().id
        r_risk = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": acct_id, "instrument_id": sample_id},
            headers=AUTH_HEADERS,
        )
        assert r_risk.status_code == 200, r_risk.text
        assert "is_active_calendar" not in r_risk.json()["decision"]

        r_decs = client.get("/api/v1/risk/decisions", headers=AUTH_HEADERS)
        assert r_decs.status_code == 200
        assert len(r_decs.json()) >= 1
        assert "is_active_calendar" not in r_decs.json()[0]

        r_jrn = client.get(f"/api/v1/journal?account_id={acct_id}", headers=AUTH_HEADERS)
        assert r_jrn.status_code == 200
        assert len(r_jrn.json()) >= 1
        assert "is_active_calendar" not in r_jrn.json()[0]
    finally:
        invalidate_calendar_cache()
        client.close()
        engine.dispose()


def test_aud_maj03_def_maj03_02_sample_only_scanner_provenance(tmp_path: Path) -> None:
    """DEF-MAJ03-02: scanner never stamps SAMPLE-only results with real registry calendar provenance."""
    _db_path, url = _upgrade_db(tmp_path, "def_maj03_02.db")
    client, engine = _client_for_url(url)
    invalidate_calendar_cache()
    try:
        cand_v2 = seed_test_verified_calendar(
            engine,
            exchanges=("NSE", "BSE"),
            years=(2024,),
            holidays=KNOWN_NSE_BSE_HOLIDAYS,
            version_tag="def-maj03-02-cand-v2",
            activate=False,
        )
        cand_v3_partial = create_calendar_version(
            client.app.state.session_factory,
            version_tag="def-maj03-02-partial-v3",
            coverage_records=[
                CoverageRecordInput(
                    exchange="NSE",
                    year=2024,
                    coverage_status=CoverageStatus.PARTIAL,
                    coverage_start_date=date(2024, 1, 1),
                    coverage_end_date=date(2024, 6, 30),
                    annual_circular_id="PARTIAL-NSE-2024",
                    annual_source_url="test://partial-nse-2024",
                    annual_source_sha256=TEST_FIXTURE_SHA256,
                    verified_by="pytest_fixture",
                    verified_at=TEST_VERIFIED_AT,
                )
            ],
            overrides=[],
            activate=False,
            created_by="pytest",
        )

        # Empty DB: unknown seq -> 404; valid seq on NSE scope with 0 instruments -> legacy_pre_0007
        r_empty_404 = client.post(
            "/api/v1/research/scanner",
            json={"exchanges": ["NSE"], "calendar_version_seq": 999999},
            headers=AUTH_HEADERS,
        )
        assert r_empty_404.status_code == 404
        assert r_empty_404.json()["error_code"] == "calendar_version_not_found"

        r_empty_v2 = client.post(
            "/api/v1/research/scanner",
            json={"exchanges": ["NSE"], "calendar_version_seq": cand_v2.version_seq, "save_history": False},
            headers=AUTH_HEADERS,
        )
        assert r_empty_v2.status_code == 200
        assert r_empty_v2.json()["matched_instruments"] == 0
        assert r_empty_v2.json()["calendar_mode"] == "legacy_pre_0007"
        assert r_empty_v2.json()["calendar_version_seq"] is None
        assert r_empty_v2.json()["calendar_version_tag"] is None
        assert r_empty_v2.json()["is_active_calendar"] is None
        assert r_empty_v2.json()["warnings"] == []

        # Ingest ONLY LQDEMO@SAMPLE (zero real NSE/BSE instruments in DB)
        assert client.post("/api/v1/market-data/ingest-sample", headers=AUTH_HEADERS).status_code == 200

        # Unknown seq on SAMPLE-only DB under provenance_mode="all" MUST still return 404
        r_sample_404 = client.post(
            "/api/v1/research/scanner",
            json={
                "provenance_mode": "all",
                "include_sample": True,
                "calendar_version_seq": 999999,
            },
            headers=AUTH_HEADERS,
        )
        assert r_sample_404.status_code == 404
        assert r_sample_404.json()["error_code"] == "calendar_version_not_found"

        # Reported defect scenario: SAMPLE-only DB + provenance_mode="all" + include_sample=True + valid v2
        r_all_sample = client.post(
            "/api/v1/research/scanner",
            json={
                "provenance_mode": "all",
                "include_sample": True,
                "calendar_version_seq": cand_v2.version_seq,
                "save_history": True,
            },
            headers=AUTH_HEADERS,
        )
        assert r_all_sample.status_code == 200, r_all_sample.text
        body = r_all_sample.json()
        assert body["scanned_instruments"] == 1
        assert body["matched_instruments"] == 1
        assert body["results"][0]["symbol"] == "LQDEMO"
        assert body["calendar_mode"] == "synthetic_sample"
        assert body["calendar_version_seq"] is None
        assert body["calendar_version_tag"] is None
        assert body["is_active_calendar"] is None
        assert all("candidate calendar" not in w.lower() for w in body["warnings"])
        assert all("not promoted for runtime paper trading" not in w.lower() for w in body["warnings"])
        sample_run_id = body["run_id"]
        assert sample_run_id is not None

        # Persisted ResearchRun & dynamic history also keep synthetic_sample with None fields
        with session_scope(client.app.state.session_factory) as s:
            saved = s.get(ResearchRun, sample_run_id)
            assert saved is not None
            assert saved.calendar_mode == "synthetic_sample"
            assert saved.calendar_version_seq is None
            assert saved.calendar_version_tag is None

        hist_item = client.get(f"/api/v1/research/runs/{sample_run_id}", headers=AUTH_HEADERS).json()
        assert hist_item["calendar_mode"] == "synthetic_sample"
        assert hist_item["calendar_version_seq"] is None
        assert hist_item["calendar_version_tag"] is None
        assert hist_item["is_active_calendar"] is None

        # Pure SAMPLE scopes: unpinned returns clean synthetic_sample; explicit real pin raises 400
        for pure_payload in (
            {"provenance_mode": "synthetic_sample", "include_sample": True, "save_history": False},
            {"exchanges": ["SAMPLE"], "include_sample": True, "save_history": False},
        ):
            r_pure_ok = client.post("/api/v1/research/scanner", json=pure_payload, headers=AUTH_HEADERS)
            assert r_pure_ok.status_code == 200
            pj = r_pure_ok.json()
            assert pj["calendar_mode"] == "synthetic_sample"
            assert pj["calendar_version_seq"] is None
            assert pj["calendar_version_tag"] is None
            assert pj["is_active_calendar"] is None

            r_pure_400 = client.post(
                "/api/v1/research/scanner",
                json={**pure_payload, "calendar_version_seq": cand_v2.version_seq},
                headers=AUTH_HEADERS,
            )
            assert r_pure_400.status_code == 400
            assert r_pure_400.json()["error_code"] == "synthetic_calendar_isolation_violation"

        # Add an empty real NSE instrument (0 candles): still only SAMPLE bars evaluated -> synthetic_sample
        with session_scope(client.app.state.session_factory) as s:
            get_or_create_instrument(
                s, symbol="ZERONSE", exchange="NSE", is_sample=False, provenance="historical_import"
            )

        r_empty_real_plus_sample = client.post(
            "/api/v1/research/scanner",
            json={
                "provenance_mode": "all",
                "include_sample": True,
                "calendar_version_seq": cand_v2.version_seq,
                "save_history": False,
            },
            headers=AUTH_HEADERS,
        )
        assert r_empty_real_plus_sample.status_code == 200
        ej = r_empty_real_plus_sample.json()
        assert ej["matched_instruments"] == 1
        assert ej["calendar_mode"] == "synthetic_sample"
        assert ej["calendar_version_seq"] is None
        assert ej["calendar_version_tag"] is None
        assert ej["is_active_calendar"] is None
        assert all("not promoted for runtime paper trading" not in w.lower() for w in ej["warnings"])

        # Add real RELIANCE@NSE bars -> mixed (all+include_sample) & real-only MUST now evaluate v2 & fail closed on v3
        with session_scope(client.app.state.session_factory) as s:
            cal2 = load_versioned_exchange_calendar(s, version_seq=cand_v2.version_seq)
            rel = get_or_create_instrument(
                s,
                symbol="RELIANCE",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
                sector="Energy",
                market_cap=Decimal("18500000000000.00"),
            )
            rel_bars = _make_2024_nse_bars("RELIANCE", cal2, start_price=Decimal("2400.00"))
            ingest_bars(
                s,
                rel_bars[:35],
                instrument=rel,
                calendar_port=cal2,
                calendar_version_seq=cand_v2.version_seq,
                provenance="historical_import",
                check_missing_sessions=False,
            )

        # Mixed REAL + SAMPLE with verified candidate v2 -> verified_registry, seq=2, tag=v2, is_active=False + warning
        r_mixed = client.post(
            "/api/v1/research/scanner",
            json={
                "provenance_mode": "all",
                "include_sample": True,
                "calendar_version_seq": cand_v2.version_seq,
                "save_history": True,
            },
            headers=AUTH_HEADERS,
        )
        assert r_mixed.status_code == 200, r_mixed.text
        mj = r_mixed.json()
        assert mj["matched_instruments"] == 2
        assert {item["symbol"] for item in mj["results"]} == {"LQDEMO", "RELIANCE"}
        assert mj["calendar_mode"] == "verified_registry"
        assert mj["calendar_version_seq"] == cand_v2.version_seq
        assert mj["calendar_version_tag"] == cand_v2.version_tag
        assert mj["is_active_calendar"] is False
        assert any("not promoted for runtime paper trading" in w.lower() for w in mj["warnings"])
        mixed_run_id = mj["run_id"]

        # Mixed REAL + SAMPLE with incomplete partial v3 -> MUST fail closed 422
        r_mixed_v3 = client.post(
            "/api/v1/research/scanner",
            json={
                "provenance_mode": "all",
                "include_sample": True,
                "calendar_version_seq": cand_v3_partial.version_seq,
            },
            headers=AUTH_HEADERS,
        )
        assert r_mixed_v3.status_code == 422
        assert r_mixed_v3.json()["error_code"] == "calendar_coverage_incomplete"

        # REAL-only scope with v2 -> verified_registry candidate; with incomplete v3 -> 422
        r_real = client.post(
            "/api/v1/research/scanner",
            json={
                "provenance_mode": "real_only",
                "include_sample": False,
                "calendar_version_seq": cand_v2.version_seq,
                "save_history": False,
            },
            headers=AUTH_HEADERS,
        )
        assert r_real.status_code == 200
        rj = r_real.json()
        assert rj["matched_instruments"] == 1
        assert rj["results"][0]["symbol"] == "RELIANCE"
        assert rj["calendar_mode"] == "verified_registry"
        assert rj["calendar_version_seq"] == cand_v2.version_seq
        assert rj["calendar_version_tag"] == cand_v2.version_tag
        assert rj["is_active_calendar"] is False
        assert any("not promoted for runtime paper trading" in w.lower() for w in rj["warnings"])

        r_real_v3 = client.post(
            "/api/v1/research/scanner",
            json={
                "provenance_mode": "real_only",
                "calendar_version_seq": cand_v3_partial.version_seq,
            },
            headers=AUTH_HEADERS,
        )
        assert r_real_v3.status_code == 422
        assert r_real_v3.json()["error_code"] == "calendar_coverage_incomplete"

        # Activate v2 -> dynamic history updates mixed run to True while SAMPLE-only run remains None
        activate_calendar_version(
            client.app.state.session_factory,
            target_version_seq=cand_v2.version_seq,
            activated_by="pytest",
            reason="Verify dynamic history on mixed vs sample scanner runs",
        )
        invalidate_calendar_cache()
        runs_by_id = {r["id"]: r for r in client.get("/api/v1/research/runs", headers=AUTH_HEADERS).json()}
        assert runs_by_id[mixed_run_id]["is_active_calendar"] is True
        assert runs_by_id[sample_run_id]["is_active_calendar"] is None
    finally:
        invalidate_calendar_cache()
        client.close()
        engine.dispose()


def test_aud_maj03_new_maj03_01_zero_candle_real_instrument_provenance(tmp_path: Path) -> None:
    """NEW-MAJ03-01: zero-candle REAL instruments never poison SAMPLE-only research provenance."""
    from datetime import timedelta
    from app.market_data.calendar import SyntheticSampleCalendarAdapter

    _db_path, url = _upgrade_db(tmp_path, "new_maj03_01.db")
    client, engine = _client_for_url(url)
    invalidate_calendar_cache()
    try:
        cand_v2 = seed_test_verified_calendar(
            engine,
            exchanges=("NSE", "BSE"),
            years=(2024,),
            holidays=KNOWN_NSE_BSE_HOLIDAYS,
            version_tag="new-maj03-01-cand-v2",
            activate=False,
        )
        cand_v3_partial = create_calendar_version(
            client.app.state.session_factory,
            version_tag="new-maj03-01-partial-v3",
            coverage_records=[
                CoverageRecordInput(
                    exchange="NSE",
                    year=2024,
                    coverage_status=CoverageStatus.PARTIAL,
                    coverage_start_date=date(2024, 1, 1),
                    coverage_end_date=date(2024, 6, 30),
                    annual_circular_id="PARTIAL-NSE-2024",
                    annual_source_url="test://partial-nse-2024",
                    annual_source_sha256=TEST_FIXTURE_SHA256,
                    verified_by="pytest_fixture",
                    verified_at=TEST_VERIFIED_AT,
                )
            ],
            overrides=[],
            activate=False,
            created_by="pytest",
        )

        # Ingest ONLY LQDEMO@SAMPLE, then add zero-candle REAL instruments.
        assert client.post("/api/v1/market-data/ingest-sample", headers=AUTH_HEADERS).status_code == 200
        with session_scope(client.app.state.session_factory) as s:
            sample_id = s.query(Instrument).filter(Instrument.symbol == "LQDEMO").one().id
            zero_nse = get_or_create_instrument(
                s, symbol="ZERONSE", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            zero_bench = get_or_create_instrument(
                s, symbol="ZEROBENCH", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            zero_id = zero_nse.id
            zero_bench_id = zero_bench.id

        sample_run_ids: list[str] = []

        # Case A1: Upfront unknown calendar_version_seq -> 404; pure SAMPLE scope + real pin -> 400.
        r_404 = client.post(
            "/api/v1/research/backtest",
            json={
                "strategy_code": "sample_sma_volume",
                "include_sample": True,
                "calendar_version_seq": 999999,
            },
            headers=AUTH_HEADERS,
        )
        assert r_404.status_code == 404
        assert r_404.json()["error_code"] == "calendar_version_not_found"

        r_pure_400 = client.post(
            "/api/v1/research/backtest",
            json={
                "strategy_code": "sample_sma_volume",
                "instrument_ids": [sample_id],
                "include_sample": True,
                "calendar_version_seq": cand_v2.version_seq,
            },
            headers=AUTH_HEADERS,
        )
        assert r_pure_400.status_code == 400
        assert r_pure_400.json()["error_code"] == "synthetic_calendar_isolation_violation"

        # Case A2: Zero-candle REAL instruments alongside LQDEMO@SAMPLE under BOTH unpinned active v1
        # (where NSE is unverified) and explicit cand_v2 MUST evaluate only LQDEMO@SAMPLE and
        # report synthetic_sample with sequence, tag, active status all null and no candidate warning.
        endpoints_lqdemo_payloads = [
            ("/api/v1/research/backtest", {"strategy_code": "sample_sma_volume", "include_sample": True}),
            (
                "/api/v1/research/compare",
                {"strategy_codes": ["sample_sma_volume", "quant_momentum"], "include_sample": True},
            ),
        ]
        for extra in (
            {},
            {"calendar_version_seq": cand_v2.version_seq},
            {"instrument_ids": [zero_id, sample_id]},
            {"instrument_ids": [zero_id, sample_id], "calendar_version_seq": cand_v2.version_seq},
        ):
            for path, base_payload in endpoints_lqdemo_payloads:
                resp = client.post(path, json={**base_payload, **extra}, headers=AUTH_HEADERS)
                assert resp.status_code == 200, (path, extra, resp.text)
                body = resp.json()
                assert body["calendar_mode"] == "synthetic_sample", (path, extra, body)
                assert body["calendar_version_seq"] is None, (path, extra, body)
                assert body["calendar_version_tag"] is None, (path, extra, body)
                assert body["is_active_calendar"] is None, (path, extra, body)
                assert all(
                    "not promoted for runtime paper trading" not in w.lower() for w in body.get("warnings", [])
                )
                assert sorted(body["symbols"]) == ["LQDEMO@SAMPLE"]
                sample_run_ids.append(body["run_id"])
                with session_scope(client.app.state.session_factory) as s:
                    saved = s.get(ResearchRun, body["run_id"])
                    assert saved is not None
                    assert saved.calendar_mode == "synthetic_sample"
                    assert saved.calendar_version_seq is None
                    assert saved.calendar_version_tag is None

        # Even before walk-forward sufficiency passes (26 SAMPLE dates), zero-candle REAL does NOT cause 422.
        r_wf_short = client.post(
            "/api/v1/research/walk-forward",
            json={
                "strategy_code": "sample_sma_volume",
                "instrument_ids": [zero_id, sample_id],
                "include_sample": True,
                "n_splits": 2,
                "calendar_version_seq": cand_v2.version_seq,
            },
            headers=AUTH_HEADERS,
        )
        assert r_wf_short.status_code == 400
        assert "total dates" in r_wf_short.json()["detail"].lower()

        # Case B: Zero-candle REAL benchmark fails cleanly without claiming provenance.
        for path, base_payload in [
            *endpoints_lqdemo_payloads,
            ("/api/v1/research/walk-forward", {"strategy_code": "sample_sma_volume", "include_sample": True, "n_splits": 2}),
        ]:
            r_zbench = client.post(
                path,
                json={
                    **base_payload,
                    "benchmark_instrument_id": zero_bench_id,
                    "calendar_version_seq": cand_v2.version_seq,
                },
                headers=AUTH_HEADERS,
            )
            assert r_zbench.status_code == 400, (path, r_zbench.text)
            assert "no '1d' candles" in r_zbench.json()["detail"].lower()

        # Seed a longer synthetic SAMPLE series (SMPLWF@SAMPLE, 70 weekday bars) to exercise walk-forward 200 OK.
        sample_cal = SyntheticSampleCalendarAdapter()
        with session_scope(client.app.state.session_factory) as s:
            sample_wf = get_or_create_instrument(
                s, symbol="SMPLWF", exchange="SAMPLE", is_sample=True, provenance="synthetic_sample"
            )
            wf_bars: list[Bar] = []
            cur_d = date(2025, 1, 1)
            bar_idx = 0
            while len(wf_bars) < 70:
                if cur_d.weekday() < 5:
                    px = (Decimal("500.00") + Decimal(bar_idx) * Decimal("1.50")).quantize(Decimal("0.01"))
                    wf_bars.append(
                        Bar(
                            symbol="SMPLWF",
                            exchange="SAMPLE",
                            timeframe="1d",
                            bar_time=f"{cur_d.isoformat()}T09:15:00+05:30",
                            open=px,
                            high=(px + Decimal("3.00")).quantize(Decimal("0.01")),
                            low=(px - Decimal("2.00")).quantize(Decimal("0.01")),
                            close=(px + Decimal("1.00")).quantize(Decimal("0.01")),
                            volume=100_000 + bar_idx * 500,
                            source="sample_file",
                            quality_status="ok",
                        )
                    )
                    bar_idx += 1
                cur_d += timedelta(days=1)
            ingest_bars(
                s,
                wf_bars,
                instrument=sample_wf,
                calendar_port=sample_cal,
                provenance="synthetic_sample",
                check_missing_sessions=False,
            )
            sample_wf_id = sample_wf.id

        # Case A3: Walk-forward with SAMPLE-only evaluated bars + zero-candle REAL instrument -> synthetic_sample.
        for extra, expect_wf_syms in (
            ({}, ["LQDEMO@SAMPLE", "SMPLWF@SAMPLE"]),
            ({"calendar_version_seq": cand_v2.version_seq}, ["LQDEMO@SAMPLE", "SMPLWF@SAMPLE"]),
            ({"instrument_ids": [zero_id, sample_wf_id]}, ["SMPLWF@SAMPLE"]),
            (
                {"instrument_ids": [zero_id, sample_wf_id], "calendar_version_seq": cand_v2.version_seq},
                ["SMPLWF@SAMPLE"],
            ),
        ):
            rwf = client.post(
                "/api/v1/research/walk-forward",
                json={"strategy_code": "sample_sma_volume", "include_sample": True, "n_splits": 2, **extra},
                headers=AUTH_HEADERS,
            )
            assert rwf.status_code == 200, (extra, rwf.text)
            wfj = rwf.json()
            assert wfj["calendar_mode"] == "synthetic_sample", (extra, wfj)
            assert wfj["calendar_version_seq"] is None, (extra, wfj)
            assert wfj["calendar_version_tag"] is None, (extra, wfj)
            assert wfj["is_active_calendar"] is None, (extra, wfj)
            assert all("not promoted for runtime paper trading" not in w.lower() for w in wfj.get("warnings", []))
            assert sorted(wfj["symbols"]) == expect_wf_syms
            sample_run_ids.append(wfj["run_id"])
            with session_scope(client.app.state.session_factory) as s:
                saved_wf = s.get(ResearchRun, wfj["run_id"])
                assert saved_wf is not None
                assert saved_wf.calendar_mode == "synthetic_sample"
                assert saved_wf.calendar_version_seq is None
                assert saved_wf.calendar_version_tag is None

        # Seed a populated NIFTY50@NSE benchmark and RELIANCE@NSE equity series.
        with session_scope(client.app.state.session_factory) as s:
            cal2 = load_versioned_exchange_calendar(s, version_seq=cand_v2.version_seq)
            nifty = get_or_create_instrument(
                s,
                symbol="NIFTY50",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
                sector="Index",
            )
            ingest_bars(
                s,
                _make_2024_nse_bars("NIFTY50", cal2, start_price=Decimal("22000.00")),
                instrument=nifty,
                calendar_port=cal2,
                calendar_version_seq=cand_v2.version_seq,
                provenance="historical_import",
                check_missing_sessions=False,
            )
            rel = get_or_create_instrument(
                s,
                symbol="RELIANCE",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
                sector="Energy",
                market_cap=Decimal("18500000000000.00"),
            )
            ingest_bars(
                s,
                _make_2024_nse_bars("RELIANCE", cal2, start_price=Decimal("2400.00")),
                instrument=rel,
                calendar_port=cal2,
                calendar_version_seq=cand_v2.version_seq,
                provenance="historical_import",
                check_missing_sessions=False,
            )
            nifty_id = nifty.id
            rel_id = rel.id

        real_run_ids: list[str] = []
        all_three_endpoints = [
            ("/api/v1/research/backtest", {"strategy_code": "sample_sma_volume", "include_sample": True}),
            (
                "/api/v1/research/compare",
                {"strategy_codes": ["sample_sma_volume", "quant_momentum"], "include_sample": True},
            ),
            (
                "/api/v1/research/walk-forward",
                {"strategy_code": "sample_sma_volume", "include_sample": True, "n_splits": 2},
            ),
        ]

        # Case C: Genuinely evaluated REAL benchmark alongside SAMPLE contributes REAL provenance & fail-closed checks.
        for bad_seq in (None, cand_v3_partial.version_seq):
            payload = {
                "strategy_code": "sample_sma_volume",
                "instrument_ids": [sample_wf_id],
                "include_sample": True,
                "benchmark_instrument_id": nifty_id,
            }
            if bad_seq is not None:
                payload["calendar_version_seq"] = bad_seq
            r_fail = client.post("/api/v1/research/backtest", json=payload, headers=AUTH_HEADERS)
            assert r_fail.status_code == 422, (bad_seq, r_fail.text)
            assert r_fail.json()["error_code"] == "calendar_coverage_incomplete"

        for path, base_payload in all_three_endpoints:
            r_bench_ok = client.post(
                path,
                json={
                    **base_payload,
                    "instrument_ids": [sample_wf_id],
                    "benchmark_instrument_id": nifty_id,
                    "calendar_version_seq": cand_v2.version_seq,
                },
                headers=AUTH_HEADERS,
            )
            assert r_bench_ok.status_code == 200, (path, r_bench_ok.text)
            bj = r_bench_ok.json()
            assert bj["calendar_mode"] == "verified_registry"
            assert bj["calendar_version_seq"] == cand_v2.version_seq
            assert bj["calendar_version_tag"] == cand_v2.version_tag
            assert bj["is_active_calendar"] is False
            assert any("not promoted for runtime paper trading" in w.lower() for w in bj["warnings"])
            real_run_ids.append(bj["run_id"])

        # Case D: Genuinely evaluated REAL-only & mixed REAL+SAMPLE+ZERO retain verified_registry provenance.
        for inst_selection, expect_syms in (
            ([rel_id], ["RELIANCE@NSE"]),
            ([zero_id, rel_id, sample_wf_id], ["RELIANCE@NSE", "SMPLWF@SAMPLE"]),
        ):
            for path, base_payload in all_three_endpoints:
                r_ok = client.post(
                    path,
                    json={
                        **base_payload,
                        "instrument_ids": inst_selection,
                        "calendar_version_seq": cand_v2.version_seq,
                    },
                    headers=AUTH_HEADERS,
                )
                assert r_ok.status_code == 200, (inst_selection, path, r_ok.text)
                oj = r_ok.json()
                assert oj["calendar_mode"] == "verified_registry"
                assert oj["calendar_version_seq"] == cand_v2.version_seq
                assert oj["calendar_version_tag"] == cand_v2.version_tag
                assert oj["is_active_calendar"] is False
                assert any("not promoted for runtime paper trading" in w.lower() for w in oj["warnings"])
                assert sorted(oj["symbols"]) == expect_syms
                real_run_ids.append(oj["run_id"])

        # Activating cand_v2 updates dynamic history to True ONLY for real_run_ids, keeping sample_run_ids None.
        activate_calendar_version(
            client.app.state.session_factory,
            target_version_seq=cand_v2.version_seq,
            activated_by="pytest",
            reason="Verify NEW-MAJ03-01 dynamic history semantics",
        )
        invalidate_calendar_cache()
        runs_by_id = {r["id"]: r for r in client.get("/api/v1/research/runs", headers=AUTH_HEADERS).json()}
        for rid in sample_run_ids:
            assert runs_by_id[rid]["calendar_mode"] == "synthetic_sample"
            assert runs_by_id[rid]["calendar_version_seq"] is None
            assert runs_by_id[rid]["calendar_version_tag"] is None
            assert runs_by_id[rid]["is_active_calendar"] is None
        for rid in real_run_ids:
            assert runs_by_id[rid]["calendar_mode"] == "verified_registry"
            assert runs_by_id[rid]["calendar_version_seq"] == cand_v2.version_seq
            assert runs_by_id[rid]["calendar_version_tag"] == cand_v2.version_tag
            assert runs_by_id[rid]["is_active_calendar"] is True
    finally:
        invalidate_calendar_cache()
        client.close()
        engine.dispose()
