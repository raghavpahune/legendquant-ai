"""Phase 4G-2 Step 3B tests: Read-only Calendar API endpoints & centralized HTTP error mapping."""

from datetime import date, datetime, time, timezone
from decimal import Decimal
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import APIRouter
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import text

from app.core.config import Settings
from app.database.session import make_engine, session_scope
from app.main import create_app
from app.market_data.bars import Bar
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    CalendarMode,
    CoverageStatus,
    RegistryNoActiveVersionError,
    RegistryUnavailableError,
    SessionType,
    SessionWindowType,
    SessionWindowUnverifiedError,
    SyntheticCalendarIsolationError,
    UnverifiedCalendarHorizonError,
    VerificationStatus,
)
from app.market_data.providers import MockMarketDataProvider
from app.services import (
    OverrideWindowInput,
    SessionOverrideInput,
    invalidate_calendar_cache,
)
from calendar_test_helpers import TEST_FIXTURE_SHA256, TEST_VERIFIED_AT, seed_test_verified_calendar

REPO_ROOT = Path(__file__).resolve().parents[2]


def _upgrade_db(tmp_path: Path, name: str = "cal_api_v1.db"):
    db_path = tmp_path / name
    url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")
    return db_path, url


def _client_for_url(
    url: str,
    *,
    api_token: str = "step3b-secret-token",
    auto_create_schema: bool = False,
) -> tuple[TestClient, object]:
    settings = Settings(database_url=url, api_token=api_token)
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine, auto_create_schema=auto_create_schema)
    return TestClient(app), engine


def test_calendar_api_requires_fail_closed_auth_and_exposes_no_mutations(tmp_path: Path) -> None:
    _db_path, url = _upgrade_db(tmp_path, "auth_ro.db")
    headers = {"Authorization": "Bearer step3b-secret-token"}

    # Token unset -> fail-closed 503
    c_unset, eng_unset = _client_for_url(url, api_token="")
    try:
        assert c_unset.get("/api/v1/calendar/status").status_code == 503
        assert c_unset.get("/api/v1/calendar/versions").status_code == 503
        assert c_unset.get("/api/v1/calendar/versions/1").status_code == 503
    finally:
        eng_unset.dispose()

    # Token required -> 401 when missing/wrong
    client, engine = _client_for_url(url)
    try:
        assert client.get("/api/v1/calendar/status").status_code == 401
        assert (
            client.get(
                "/api/v1/calendar/status",
                headers={"Authorization": "Bearer wrong-tok"},
            ).status_code
            == 401
        )

        # Verify OpenAPI spec exposes ONLY GET methods under /api/v1/calendar/*
        spec = client.get("/openapi.json").json()
        cal_paths = {
            path: methods
            for path, methods in spec["paths"].items()
            if path.startswith("/api/v1/calendar")
        }
        assert set(cal_paths.keys()) == {
            "/api/v1/calendar/status",
            "/api/v1/calendar/versions",
            "/api/v1/calendar/versions/{version_seq}",
        }
        for path, methods in cal_paths.items():
            assert list(methods.keys()) == ["get"], f"Unexpected write method on {path}"

        # Attempting POST/PUT/PATCH/DELETE against calendar routes fails with 404/405
        for method in ("POST", "PUT", "PATCH", "DELETE"):
            r1 = client.request(method, "/api/v1/calendar/status", json={}, headers=headers)
            r2 = client.request(method, "/api/v1/calendar/versions", json={}, headers=headers)
            r3 = client.request(method, "/api/v1/calendar/versions/1", json={}, headers=headers)
            assert r1.status_code in {404, 405}
            assert r2.status_code in {404, 405}
            assert r3.status_code in {404, 405}
            r4 = client.request(method, "/api/v1/calendar/versions/1/activate", json={}, headers=headers)
            assert r4.status_code in {404, 405}
    finally:
        engine.dispose()


def test_v1_active_status_nse_unverified_and_bse_partial_representation(tmp_path: Path) -> None:
    _db_path, url = _upgrade_db(tmp_path, "v1_status.db")
    headers = {"Authorization": "Bearer step3b-secret-token"}
    client, engine = _client_for_url(url)
    try:
        resp = client.get("/api/v1/calendar/status", headers=headers)
        assert resp.status_code == 200
        assert resp.headers["Cache-Control"] == "no-store"
        body = resp.json()

        assert body["active_version_seq"] == 1
        assert body["active_version_tag"] == "cal-v1-initial-unverified-seed"
        assert len(body["manifest_sha256"]) == 64
        assert body["timezone"] == "Asia/Kolkata"
        assert body["calendar_mode"] == "verified_registry"
        assert body["live_trading_enabled"] is False
        assert body["override_count"] == 34

        exchs = {item["exchange"]: item for item in body["exchanges"]}
        assert set(exchs.keys()) == {"NSE", "BSE"}

        # NSE must honestly report unverified 2024-2026 and zero invented horizon
        nse = exchs["NSE"]
        assert nse["overall_status"] == "unverified"
        assert nse["max_verified_year"] is None
        assert nse["verified_start_date"] is None
        assert nse["verified_end_date"] is None
        assert nse["complete_years"] == []
        assert nse["partial_years"] == []
        assert nse["unverified_years"] == [2024, 2025, 2026]

        # BSE must honestly report partial 2023-2026 and zero verified horizon
        bse = exchs["BSE"]
        assert bse["overall_status"] == "partial"
        assert bse["max_verified_year"] is None
        assert bse["max_partial_year"] == 2026
        assert bse["verified_start_date"] is None
        assert bse["verified_end_date"] is None
        assert bse["complete_years"] == []
        assert bse["partial_years"] == [2023, 2024, 2025, 2026]
        assert bse["unverified_years"] == []

        # Query exchange filter isolates NSE or BSE cleanly
        nse_only = client.get("/api/v1/calendar/status?exchange=NSE", headers=headers).json()
        assert len(nse_only["exchanges"]) == 1
        assert nse_only["exchanges"][0]["exchange"] == "NSE"

        # Versions list + v1 detail (sorted oldest/newest overrides & windows)
        vers = client.get("/api/v1/calendar/versions", headers=headers)
        assert vers.status_code == 200
        v_list = vers.json()
        assert len(v_list) == 1
        assert v_list[0]["version_seq"] == 1
        assert v_list[0]["is_active"] is True

        v1 = client.get("/api/v1/calendar/versions/1?exchange=BSE", headers=headers)
        assert v1.status_code == 200
        v1_body = v1.json()
        assert v1_body["version_seq"] == 1
        assert v1_body["live_trading_enabled"] is False
        assert v1_body["override_count"] > 0
        assert all(ovr["exchange"] == "BSE" for ovr in v1_body["overrides"])
        assert any(
            ovr["session_date"] == "2024-05-18" and len(ovr["windows"]) == 7
            for ovr in v1_body["overrides"]
        )
        assert any(
            ovr["session_date"] == "2024-11-01" and ovr["session_type"] == "unverified_window"
            for ovr in v1_body["overrides"]
        )
    finally:
        engine.dispose()


def test_version_listing_details_and_unknown_version_handling(tmp_path: Path) -> None:
    _db_path, url = _upgrade_db(tmp_path, "multi_versions.db")
    headers = {"Authorization": "Bearer step3b-secret-token"}
    client, engine = _client_for_url(url)

    try:
        # Publish & activate test-only v2 covering 2024 NSE/BSE + a Saturday PR/DR override
        sat_ovr = SessionOverrideInput(
            exchange="NSE",
            session_date=date(2024, 3, 2),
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
            circular_id="PYTEST-PRDR-2024",
            source_url="test://pytest/prdr",
            source_sha256=TEST_FIXTURE_SHA256,
            verified_by="pytest_fixture",
            verified_at=TEST_VERIFIED_AT,
        )
        v2 = seed_test_verified_calendar(
            engine,
            years=(2024,),
            extra_overrides=[sat_ovr],
            version_tag="pytest-cal-v2-2024",
            activate=True,
        )
        assert v2.version_seq == 2

        versions_resp = client.get("/api/v1/calendar/versions", headers=headers)
        assert versions_resp.status_code == 200
        versions = versions_resp.json()
        assert [v["version_seq"] for v in versions] == [2, 1]
        assert versions[0]["is_active"] is True
        assert versions[1]["is_active"] is False

        v2_detail = client.get("/api/v1/calendar/versions/2", headers=headers)
        assert v2_detail.status_code == 200
        d2 = v2_detail.json()
        nse2 = next(e for e in d2["exchanges"] if e["exchange"] == "NSE")
        assert nse2["overall_status"] == "complete"
        assert nse2["max_verified_year"] == 2024
        assert nse2["verified_start_date"] == "2024-01-01"
        assert nse2["verified_end_date"] == "2024-12-31"

        prdr = next(
            o for o in d2["overrides"] if o["exchange"] == "NSE" and o["session_date"] == "2024-03-02"
        )
        assert [w["open_time_ist"] for w in prdr["windows"]] == ["09:15:00", "11:30:00"]
        assert [w["session_site"] for w in prdr["windows"]] == ["PR", "DR"]

        # Unknown requested version returns 404 with calendar_version_not_found
        missing = client.get("/api/v1/calendar/versions/9999", headers=headers)
        assert missing.status_code == 404
        assert missing.json()["error_code"] == "calendar_version_not_found"
        assert missing.json()["version_seq"] == 9999

        # Invalid version_seq path parameter fails fast with 422
        assert client.get("/api/v1/calendar/versions/0", headers=headers).status_code == 422
        assert client.get("/api/v1/calendar/versions/-5", headers=headers).status_code == 422

        # Unknown exchange string fails with 400 Bad Request
        bad_exch = client.get("/api/v1/calendar/status?exchange=NASDAQ", headers=headers)
        assert bad_exch.status_code == 400
    finally:
        engine.dispose()


def test_real_api_calendar_failure_mappings_unverified_horizon_window_and_isolation(
    tmp_path: Path,
) -> None:
    """Verify downstream API endpoints return deterministic 422/400/503 JSON for calendar errors."""
    _db_path, url = _upgrade_db(tmp_path, "api_fail_closed.db")
    headers = {"Authorization": "Bearer step3b-secret-token"}
    client, engine = _client_for_url(url)

    try:
        # 1. Registry v1 NSE=unverified & BSE=partial -> 422 Unprocessable Content on ingestion & scan
        mock_p: MockMarketDataProvider = client.app.state.provider_registry.get("mock")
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
        nse_ing = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "RELIANCE", "exchange": "NSE"},
            headers=headers,
        )
        assert nse_ing.status_code == 422
        nse_err = nse_ing.json()
        assert nse_err["error_code"] == "calendar_coverage_incomplete"
        assert nse_err["exchange"] == "NSE"
        assert nse_err["coverage_status"] == "unverified"
        assert nse_err["year"] == 2024

        # BSE partial coverage on 2024-02-05 -> 422 calendar_coverage_incomplete
        mock_p.register_series(
            symbol="BOM500325",
            exchange="BSE",
            timeframe="1d",
            bars=[
                Bar(
                    symbol="BOM500325",
                    exchange="BSE",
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
        bse_ing = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "BOM500325", "exchange": "BSE"},
            headers=headers,
        )
        assert bse_ing.status_code == 422
        assert bse_ing.json()["error_code"] == "calendar_coverage_incomplete"
        assert bse_ing.json()["exchange"] == "BSE"
        assert bse_ing.json()["coverage_status"] == "partial"

        # BSE 2024-11-01 has UNVERIFIED_WINDOW in v1 -> intraday ingest raises 422 session_window_unverified!
        mock_p.register_series(
            symbol="SENSEX",
            exchange="BSE",
            timeframe="5m",
            bars=[
                Bar(
                    symbol="SENSEX",
                    exchange="BSE",
                    timeframe="5m",
                    bar_time="2024-11-01T18:15:00+05:30",
                    open=Decimal("79000"),
                    high=Decimal("79100"),
                    low=Decimal("78900"),
                    close=Decimal("79050"),
                    volume=1000,
                    source="mock",
                    quality_status="ok",
                )
            ],
        )
        bse_win = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "SENSEX", "exchange": "BSE", "timeframe": "5m"},
            headers=headers,
        )
        assert bse_win.status_code == 422
        assert bse_win.json()["error_code"] == "session_window_unverified"
        assert bse_win.json()["exchange"] == "BSE"
        assert bse_win.json()["session_date"] == "2024-11-01"

        # Existing BSE candle on v1 causes scanner endpoint to fail closed with 422
        with session_scope(client.app.state.session_factory) as s:
            from app.models.tables import Candle, Instrument

            inst_bse = Instrument(
                symbol="BSEOLD", exchange="BSE", name="Legacy BSE", currency="INR", is_sample=0, provenance="historical_import"
            )
            s.add(inst_bse)
            s.flush()
            s.add(
                Candle(
                    instrument_id=inst_bse.id,
                    timeframe="1d",
                    bar_time=datetime(2024, 2, 5, 3, 45, tzinfo=timezone.utc),
                    open=Decimal("100"),
                    high=Decimal("105"),
                    low=Decimal("95"),
                    close=Decimal("102"),
                    volume=1000,
                    source="historical_csv",
                    quality_status="ok",
                )
            )

        bse_scan = client.post(
            "/api/v1/research/scanner",
            json={"exchanges": ["BSE"], "save_history": False},
            headers=headers,
        )
        assert bse_scan.status_code == 422
        assert bse_scan.json()["error_code"] == "calendar_coverage_incomplete"
        assert bse_scan.json()["exchange"] == "BSE"
        assert bse_scan.json()["coverage_status"] == "partial"

        # 2. Synthetic SAMPLE query on real registry routes raises 400 isolation error
        iso_status = client.get("/api/v1/calendar/status?exchange=SAMPLE", headers=headers)
        assert iso_status.status_code == 400
        assert iso_status.json()["error_code"] == "synthetic_calendar_isolation_violation"
        assert iso_status.json()["calendar_mode"] == "synthetic_sample"

        # 3. Meanwhile synthetic SAMPLE endpoints continue working cleanly with 200 OK & expose provenance
        demo_seed = client.post("/api/v1/accounts/demo/seed", json={}, headers=headers)
        assert demo_seed.status_code == 200
        demo_id = demo_seed.json()["account"]["id"]
        assert client.post("/api/v1/market-data/ingest-sample", headers=headers).status_code == 200
        bt = client.post("/api/v1/backtests/run", json={}, headers=headers)
        assert bt.status_code == 200
        assert bt.json()["bars_evaluated"] == 26
        assert client.get("/api/v1/health").json()["live_trading_enabled"] is False

        risk_sess = client.get(f"/api/v1/risk/session/{demo_id}", headers=headers)
        assert risk_sess.status_code == 200
        assert risk_sess.json()["calendar_mode"] == "synthetic_sample"
        assert risk_sess.json()["calendar_version_seq"] is None

        sample_scan = client.post(
            "/api/v1/research/scanner",
            json={"provenance_mode": "synthetic_sample", "include_sample": True, "save_history": True},
            headers=headers,
        )
        assert sample_scan.status_code == 200
        assert sample_scan.json()["calendar_mode"] == "synthetic_sample"
        runs = client.get("/api/v1/research/runs", headers=headers).json()
        assert runs[0]["calendar_mode"] == "synthetic_sample"

        # 4. Upgrade test fixture to complete 2024 -> valid 2024 NSE succeeds with verified_registry provenance,
        # while 2027 request fails with 422 UnverifiedCalendarHorizonError
        v_2024 = seed_test_verified_calendar(engine, years=(2024,), version_tag="pytest-horizon-2024")
        nse_ok = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "RELIANCE", "exchange": "NSE"},
            headers=headers,
        )
        assert nse_ok.status_code == 200
        logs = client.get("/api/v1/market-data/ingestion-logs?symbol=RELIANCE", headers=headers).json()
        assert logs[0]["calendar_mode"] == "verified_registry"
        assert logs[0]["calendar_version_seq"] == v_2024.version_seq
        assert logs[0]["calendar_version_tag"] == v_2024.version_tag

        mock_p.register_series(
            symbol="FUTURE27",
            exchange="NSE",
            timeframe="1d",
            bars=[
                Bar(
                    symbol="FUTURE27",
                    exchange="NSE",
                    timeframe="1d",
                    bar_time="2027-01-04T09:15:00+05:30",
                    open=Decimal("500"),
                    high=Decimal("505"),
                    low=Decimal("495"),
                    close=Decimal("502"),
                    volume=5000,
                    source="mock",
                    quality_status="ok",
                )
            ],
        )
        hor_resp = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "FUTURE27", "exchange": "NSE"},
            headers=headers,
        )
        assert hor_resp.status_code == 422
        assert hor_resp.json()["error_code"] == "unverified_calendar_horizon"
        assert hor_resp.json()["details"]["coverage_end_date"] == "2024-12-31"
    finally:
        engine.dispose()


def test_empty_registry_and_unavailable_db_and_redaction_safety(tmp_path: Path) -> None:
    """No active version -> 503; dropped/corrupt DB state -> 503 without leaking secrets or SQL."""
    db_path = tmp_path / "unseeded_cal.db"
    url = f"sqlite:///{db_path.as_posix()}"
    secret_tok = "ultra-secret-calendar-token"
    headers = {"Authorization": f"Bearer {secret_tok}"}

    client, engine = _client_for_url(url, api_token=secret_tok, auto_create_schema=True)
    try:
        # Unseeded DB -> versions is empty list, /status fails closed with 503
        v_empty = client.get("/api/v1/calendar/versions", headers=headers)
        assert v_empty.status_code == 200 and v_empty.json() == []

        status_missing = client.get("/api/v1/calendar/status", headers=headers)
        assert status_missing.status_code == 503
        assert status_missing.json()["error_code"] == "calendar_no_active_version"
        assert url not in status_missing.text
        assert secret_tok not in status_missing.text

        # Drop state table to simulate DB infrastructure failure -> 503 with redacted safe message
        invalidate_calendar_cache()
        with engine.begin() as conn:
            conn.execute(text("DROP TABLE calendar_registry_state"))

        unavail = client.get("/api/v1/calendar/status", headers=headers)
        assert unavail.status_code == 503
        ubody = unavail.json()
        assert ubody["error_code"] == "calendar_registry_unavailable"
        assert ubody["detail"] == "Exchange calendar registry service is temporarily unavailable."
        assert "calendar_registry_state" not in unavail.text
        assert "sqlite" not in unavail.text.lower()
        assert secret_tok not in unavail.text
    finally:
        invalidate_calendar_cache()
        engine.dispose()


def test_all_calendar_domain_exception_mappings_and_unrelated_errors_unaffected(
    tmp_path: Path,
) -> None:
    """Test every CalendarDomainError subclass directly through the centralized app exception handler."""
    url = f"sqlite:///{(tmp_path / 'exc_matrix.db').as_posix()}"
    secret_tok = "secret-api-tok-matrix"
    db_secret = "postgresql://user:supersecret@db.internal:5432/prod"
    settings = Settings(database_url=url, api_token=secret_tok, kite_api_key="kite-secret-val")
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine)

    probe_router = APIRouter(prefix="/__test_calendar_exc")

    @probe_router.get("/coverage")
    def _cov():
        raise CalendarCoverageError(
            f"Unverified NSE calendar with token {secret_tok}",
            exchange="NSE",
            year=2025,
            coverage_status=CoverageStatus.UNVERIFIED,
            details={"bad": f"leak {secret_tok}"},
        )

    @probe_router.get("/horizon")
    def _horizon():
        raise UnverifiedCalendarHorizonError(
            "Beyond verified 2026 horizon",
            exchange="BSE",
            session_date=date(2027, 1, 4),
            coverage_end_date=date(2026, 12, 31),
        )

    @probe_router.get("/window")
    def _window():
        raise SessionWindowUnverifiedError(
            "Muhurat intraday window unverified",
            exchange="BSE",
            session_date=date(2025, 10, 21),
        )

    @probe_router.get("/unavailable")
    def _unavail():
        raise RegistryUnavailableError(
            f"Driver failed connecting to {db_secret}",
            details={"dsn": db_secret},
        )

    @probe_router.get("/no-active")
    def _no_active():
        raise RegistryNoActiveVersionError("No active version configured")

    @probe_router.get("/concurrency")
    def _concurrency():
        raise CalendarConcurrencyError(
            "Competing version write",
            expected_version_seq=1,
            actual_version_seq=2,
        )

    @probe_router.get("/isolation")
    def _isolation():
        raise SyntheticCalendarIsolationError(
            "Cannot use SAMPLE adapter on NSE",
            exchange="NSE",
            calendar_mode=CalendarMode.SYNTHETIC_SAMPLE,
        )

    @probe_router.get("/immutability")
    def _immutability():
        raise CalendarDomainError(
            "Immutable version cannot be altered",
            error_code="calendar_immutability_violation",
        )

    @probe_router.get("/domain-base")
    def _base():
        raise CalendarDomainError("Generic calendar domain failure")

    @probe_router.get("/unrelated-value-error")
    def _val_err():
        raise ValueError("Ordinary bad request")

    @probe_router.get("/unrelated-lookup-error")
    def _lookup_err():
        raise LookupError("Ordinary missing record")

    app.include_router(probe_router)
    client = TestClient(app)

    try:
        cases = [
            ("/__test_calendar_exc/coverage", 422, "calendar_coverage_incomplete"),
            ("/__test_calendar_exc/horizon", 422, "unverified_calendar_horizon"),
            ("/__test_calendar_exc/window", 422, "session_window_unverified"),
            ("/__test_calendar_exc/unavailable", 503, "calendar_registry_unavailable"),
            ("/__test_calendar_exc/no-active", 503, "calendar_no_active_version"),
            ("/__test_calendar_exc/concurrency", 409, "calendar_concurrency_conflict"),
            ("/__test_calendar_exc/isolation", 400, "synthetic_calendar_isolation_violation"),
            ("/__test_calendar_exc/immutability", 409, "calendar_immutability_violation"),
            ("/__test_calendar_exc/domain-base", 400, "calendar_domain_error"),
        ]
        for path, expected_status, expected_code in cases:
            resp = client.get(path)
            assert resp.status_code == expected_status, f"{path}: {resp.status_code} {resp.text}"
            payload = resp.json()
            assert payload["error_code"] == expected_code
            assert "detail" in payload and isinstance(payload["detail"], str)
            assert secret_tok not in resp.text
            assert db_secret not in resp.text

        # Unrelated exceptions retain existing non-calendar HTTP status codes cleanly
        assert client.get("/__test_calendar_exc/unrelated-value-error").status_code == 400
        assert client.get("/__test_calendar_exc/unrelated-lookup-error").status_code == 404
    finally:
        engine.dispose()


def test_aud_maj_02_backtests_run_enforces_calendar_validation_and_sample_isolation(
    tmp_path: Path,
) -> None:
    """AUD-MAJ-02: POST /api/v1/backtests/run fails closed on unverified real exchanges & enforces calendar rules."""
    from datetime import timedelta
    from unittest.mock import patch

    from app.api.routers.backtests import execute_validated_backtest
    from app.api.schemas import BacktestRunRequest, BacktestRunResponse
    from app.market_data.calendar import (
        MARKET_TZ,
        SyntheticSampleCalendarAdapter,
        VersionedExchangeCalendar,
    )
    from app.models.tables import Candle, Instrument
    from app.services import get_or_create_instrument, load_versioned_exchange_calendar

    _db_path, url = _upgrade_db(tmp_path, "aud_maj_02_backtests.db")
    client, engine = _client_for_url(url)
    headers = {"Authorization": "Bearer step3b-secret-token"}

    def _seed_candles(inst_id: str, dates: list[date], *, timeframe: str = "1d", ist_time: time = time(9, 15)) -> None:
        with session_scope(client.app.state.session_factory) as s:
            for idx, d in enumerate(dates):
                if idx == len(dates) - 2:
                    op, cl, vol = Decimal("100.00"), Decimal("110.00"), 100_000
                elif idx == len(dates) - 1:
                    op, cl, vol = Decimal("109.50"), Decimal("110.00"), 100_000
                else:
                    op, cl, vol = Decimal("100.00"), Decimal("100.00"), 10_000
                s.add(
                    Candle(
                        instrument_id=inst_id,
                        timeframe=timeframe,
                        bar_time=datetime(d.year, d.month, d.day, ist_time.hour, ist_time.minute, tzinfo=MARKET_TZ).astimezone(timezone.utc),
                        open=op,
                        high=max(op, cl) + Decimal("2.00"),
                        low=min(op, cl) - Decimal("1.00"),
                        close=cl,
                        volume=vol,
                        source="historical_csv",
                        quality_status="ok",
                    )
                )

    try:
        assert client.post("/api/v1/market-data/ingest-sample", headers=headers).status_code == 200

        with session_scope(client.app.state.session_factory) as s:
            sample_inst = s.query(Instrument).filter(Instrument.symbol == "LQDEMO").one()
            nse_1d = get_or_create_instrument(
                s, symbol="RELIANCE", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            nse_5m = get_or_create_instrument(
                s, symbol="TCS", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            bse_1d = get_or_create_instrument(
                s, symbol="BOM500325", exchange="BSE", is_sample=False, provenance="historical_import"
            )
            bse_unv_win = get_or_create_instrument(
                s, symbol="BOM500112", exchange="BSE", is_sample=False, provenance="historical_import"
            )
            nse_bad_holiday = get_or_create_instrument(
                s, symbol="INFY", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            nse_missing_gap = get_or_create_instrument(
                s, symbol="HDFCBANK", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            nse_out_of_session = get_or_create_instrument(
                s, symbol="SBIN", exchange="NSE", is_sample=False, provenance="historical_import"
            )
            # Inconsistent is_sample=1 + NSE
            corrupt_sample_flag = Instrument(
                symbol="FAKE_SAMPLE",
                exchange="NSE",
                name="Fake Sample",
                currency="INR",
                is_sample=1,
                provenance="historical_import",
            )
            # Inconsistent is_sample=0 + SAMPLE
            corrupt_real_flag = Instrument(
                symbol="FAKE_REAL",
                exchange="SAMPLE",
                name="Fake Real",
                currency="INR",
                is_sample=0,
                provenance="historical_import",
            )
            unsupported_exch = Instrument(
                symbol="AAPL",
                exchange="NASDAQ",
                name="Apple Inc",
                currency="USD",
                is_sample=0,
                provenance="historical_import",
            )
            s.add_all([corrupt_sample_flag, corrupt_real_flag, unsupported_exch])
            s.flush()
            ids = {
                "sample": sample_inst.id,
                "nse_1d": nse_1d.id,
                "nse_5m": nse_5m.id,
                "bse_1d": bse_1d.id,
                "bse_unv_win": bse_unv_win.id,
                "nse_bad_holiday": nse_bad_holiday.id,
                "nse_missing_gap": nse_missing_gap.id,
                "nse_out_of_session": nse_out_of_session.id,
                "corrupt_sample": corrupt_sample_flag.id,
                "corrupt_real": corrupt_real_flag.id,
                "unsupported_exch": unsupported_exch.id,
            }

        # Seed candles for 2024 weekdays crossing Republic Day holiday (2024-01-26)
        valid_2024_dates = [
            date(2024, 1, d) for d in (12, 15, 16, 17, 18, 19, 22, 23, 24, 25, 29, 30)
        ]
        _seed_candles(ids["nse_1d"], valid_2024_dates, timeframe="1d")
        _seed_candles(ids["nse_5m"], [date(2024, 1, 25), date(2024, 1, 29)], timeframe="5m", ist_time=time(10, 0))
        _seed_candles(ids["bse_1d"], [date(2024, 1, 25), date(2024, 1, 29)], timeframe="1d")
        _seed_candles(ids["bse_unv_win"], [date(2024, 11, 1)], timeframe="1d")
        _seed_candles(ids["nse_bad_holiday"], [date(2024, 1, 25), date(2024, 1, 26)], timeframe="1d")
        _seed_candles(
            ids["nse_missing_gap"],
            [date(2024, 1, d) for d in (12, 15, 16, 17, 18, 19, 22, 23, 24, 29, 30)],  # misses trading day Jan 25
            timeframe="1d",
        )
        _seed_candles(ids["nse_out_of_session"], [date(2024, 1, 25)], timeframe="5m", ist_time=time(16, 0))
        _seed_candles(ids["corrupt_sample"], [date(2024, 1, 25)], timeframe="1d")
        _seed_candles(ids["corrupt_real"], [date(2024, 1, 25)], timeframe="1d")
        _seed_candles(ids["unsupported_exch"], [date(2024, 1, 25)], timeframe="1d")

        # 5A & 5D: Active v1 fails closed before simulation on real NSE/BSE 1d and 5m, while SAMPLE still passes
        with patch("app.api.routers.backtests.simulate") as mock_sim:
            r_nse_1d = client.post("/api/v1/backtests/run", json={"instrument_id": ids["nse_1d"], "timeframe": "1d"}, headers=headers)
            assert r_nse_1d.status_code == 422
            assert r_nse_1d.json()["error_code"] == "calendar_coverage_incomplete"
            assert r_nse_1d.json()["exchange"] == "NSE"
            assert r_nse_1d.json()["coverage_status"] == "unverified"

            r_nse_5m = client.post("/api/v1/backtests/run", json={"instrument_id": ids["nse_5m"], "timeframe": "5m"}, headers=headers)
            assert r_nse_5m.status_code == 422
            assert r_nse_5m.json()["error_code"] == "calendar_coverage_incomplete"
            assert r_nse_5m.json()["exchange"] == "NSE"

            r_bse_1d = client.post("/api/v1/backtests/run", json={"instrument_id": ids["bse_1d"], "timeframe": "1d"}, headers=headers)
            assert r_bse_1d.status_code == 422
            assert r_bse_1d.json()["error_code"] == "calendar_coverage_incomplete"
            assert r_bse_1d.json()["exchange"] == "BSE"
            assert r_bse_1d.json()["coverage_status"] == "partial"

            r_bse_unv = client.post("/api/v1/backtests/run", json={"instrument_id": ids["bse_unv_win"], "timeframe": "1d"}, headers=headers)
            assert r_bse_unv.status_code == 422
            assert r_bse_unv.json()["error_code"] == "session_window_unverified"
            assert r_bse_unv.json()["exchange"] == "BSE"

            r_bad_flag = client.post("/api/v1/backtests/run", json={"instrument_id": ids["corrupt_sample"], "timeframe": "1d"}, headers=headers)
            assert r_bad_flag.status_code == 400
            assert r_bad_flag.json()["error_code"] == "synthetic_calendar_isolation_violation"

            r_bad_real = client.post("/api/v1/backtests/run", json={"instrument_id": ids["corrupt_real"], "timeframe": "1d"}, headers=headers)
            assert r_bad_real.status_code == 400
            assert r_bad_real.json()["error_code"] == "synthetic_calendar_isolation_violation"

            r_unsup = client.post("/api/v1/backtests/run", json={"instrument_id": ids["unsupported_exch"], "timeframe": "1d"}, headers=headers)
            assert r_unsup.status_code == 400

            mock_sim.assert_not_called()

        # SAMPLE CSV default and SAMPLE by instrument_id work cleanly under active v1
        r_sample_default = client.post("/api/v1/backtests/run", json={}, headers=headers)
        assert r_sample_default.status_code == 200
        assert r_sample_default.json()["bars_evaluated"] == 26
        assert len(r_sample_default.json()["trades"]) == 1
        assert set(r_sample_default.json().keys()) == set(BacktestRunResponse.model_fields.keys())

        r_sample_id = client.post("/api/v1/backtests/run", json={"instrument_id": ids["sample"], "timeframe": "1d"}, headers=headers)
        assert r_sample_id.status_code == 200
        assert r_sample_id.json()["bars_evaluated"] == 26

        r_sample_bad_tf = client.post("/api/v1/backtests/run", json={"timeframe": "5m"}, headers=headers)
        assert r_sample_bad_tf.status_code == 400

        # 5B & 5C: Activate verified complete 2024 calendar fixture (includes Jan 26 holiday)
        seed_test_verified_calendar(
            engine,
            exchanges=("NSE", "BSE"),
            years=(2024,),
            holidays=(date(2024, 1, 26),),
            version_tag="pytest-maj02-2024",
            activate=True,
        )
        invalidate_calendar_cache()

        # Valid 2024 NSE 1d crossing Republic Day succeeds without false holiday missing-session rejection
        r_valid_1d = client.post("/api/v1/backtests/run", json={"instrument_id": ids["nse_1d"], "timeframe": "1d"}, headers=headers)
        assert r_valid_1d.status_code == 200, r_valid_1d.text
        assert r_valid_1d.json()["bars_evaluated"] == len(valid_2024_dates)
        assert r_valid_1d.json()["data_issues"] == []
        assert r_valid_1d.json()["entry_order_count"] == 1
        assert "calendar_version_seq" not in r_valid_1d.json()

        # Valid 2024 NSE 5m inside trading window succeeds
        r_valid_5m = client.post("/api/v1/backtests/run", json={"instrument_id": ids["nse_5m"], "timeframe": "5m"}, headers=headers)
        assert r_valid_5m.status_code == 200
        assert r_valid_5m.json()["data_issues"] == []

        # Genuine missing trading session (Jan 25) is reported via ExchangeCalendarPort & blocks entry
        r_gap = client.post("/api/v1/backtests/run", json={"instrument_id": ids["nse_missing_gap"], "timeframe": "1d"}, headers=headers)
        assert r_gap.status_code == 200
        assert r_gap.json()["data_issues"] == ["missing trading sessions: 2024-01-25"]
        assert r_gap.json()["entry_order_count"] == 0

        # Non-trading holiday bar and out-of-session 5m bar reject before simulation
        r_hol = client.post("/api/v1/backtests/run", json={"instrument_id": ids["nse_bad_holiday"], "timeframe": "1d"}, headers=headers)
        assert r_hol.status_code == 400
        assert "non_trading_session:2024-01-26" in r_hol.json()["detail"]

        r_oos = client.post("/api/v1/backtests/run", json={"instrument_id": ids["nse_out_of_session"], "timeframe": "5m"}, headers=headers)
        assert r_oos.status_code == 400
        assert "out_of_session_intraday:" in r_oos.json()["detail"]

        # Beyond verified 2024 horizon -> 422 UnverifiedCalendarHorizonError; UNVERIFIED_WINDOW -> 422
        with session_scope(client.app.state.session_factory) as s:
            future_inst = get_or_create_instrument(s, symbol="FUTURE27", exchange="NSE", is_sample=False, provenance="historical_import")
            s.flush()
            future_id = future_inst.id
        _seed_candles(future_id, [date(2027, 1, 4)], timeframe="1d")
        r_future = client.post("/api/v1/backtests/run", json={"instrument_id": future_id, "timeframe": "1d"}, headers=headers)
        assert r_future.status_code == 422
        assert r_future.json()["error_code"] == "unverified_calendar_horizon"

        # Service-level wrong version_seq & cross-calendar isolation probes
        with session_scope(client.app.state.session_factory) as s:
            with pytest.raises(RegistryNoActiveVersionError) as bad_ver_exc:
                execute_validated_backtest(
                    s,
                    BacktestRunRequest(instrument_id=ids["nse_1d"], timeframe="1d"),
                    settings=client.app.state.settings,
                    calendar_version_seq=999,
                )
            assert bad_ver_exc.value.error_code == "calendar_version_not_found"

            with pytest.raises(SyntheticCalendarIsolationError):
                execute_validated_backtest(
                    s,
                    BacktestRunRequest(instrument_id=ids["nse_1d"], timeframe="1d"),
                    settings=client.app.state.settings,
                    calendar_port=SyntheticSampleCalendarAdapter(),
                )

            real_cal = load_versioned_exchange_calendar(s)
            assert isinstance(real_cal, VersionedExchangeCalendar)
            with pytest.raises(SyntheticCalendarIsolationError):
                execute_validated_backtest(
                    s,
                    BacktestRunRequest(timeframe="1d"),
                    settings=client.app.state.settings,
                    calendar_port=real_cal,
                )

        # Missing active calendar (empty unseeded registry) -> HTTP 503 calendar_no_active_version
        empty_url = f"sqlite:///{(tmp_path / 'aud_maj_02_empty_cal.db').as_posix()}"
        empty_client, empty_engine = _client_for_url(empty_url, auto_create_schema=True)
        try:
            with session_scope(empty_client.app.state.session_factory) as s_empty:
                unseeded_inst = get_or_create_instrument(
                    s_empty, symbol="RELIANCE", exchange="NSE", is_sample=False, provenance="historical_import"
                )
                s_empty.flush()
                s_empty.add(
                    Candle(
                        instrument_id=unseeded_inst.id,
                        timeframe="1d",
                        bar_time=datetime(2024, 1, 25, 3, 45, tzinfo=timezone.utc),
                        open=Decimal("100"),
                        high=Decimal("102"),
                        low=Decimal("99"),
                        close=Decimal("101"),
                        volume=10_000,
                        source="historical_csv",
                        quality_status="ok",
                    )
                )
                unseeded_id = unseeded_inst.id

            invalidate_calendar_cache()
            r_no_cal = empty_client.post(
                "/api/v1/backtests/run",
                json={"instrument_id": unseeded_id, "timeframe": "1d"},
                headers=headers,
            )
            assert r_no_cal.status_code == 503
            assert r_no_cal.json()["error_code"] == "calendar_no_active_version"

            # Unavailable registry table -> HTTP 503 calendar_registry_unavailable (redacted)
            with empty_engine.begin() as conn:
                conn.execute(text("DROP TABLE calendar_registry_state"))
            invalidate_calendar_cache()
            r_unavail = empty_client.post(
                "/api/v1/backtests/run",
                json={"instrument_id": unseeded_id, "timeframe": "1d"},
                headers=headers,
            )
            assert r_unavail.status_code == 503
            assert r_unavail.json()["error_code"] == "calendar_registry_unavailable"
            assert "sqlite" not in r_unavail.text.lower()
        finally:
            invalidate_calendar_cache()
            empty_engine.dispose()
    finally:
        engine.dispose()
