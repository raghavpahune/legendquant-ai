"""API security tests: fail-closed auth, rate limiting, CORS, headers, and safe errors."""

from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.database.session import make_engine
from app.main import create_app


def _make_client(
    tmp_path: Path,
    *,
    api_token: str = "test-secret-token-xyz",
    rate_limit: int = 300,
    cors_origins: str = "http://127.0.0.1:5173,http://localhost:5173",
) -> tuple[TestClient, object]:
    db_path = tmp_path / "api_sec.db"
    url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(
        database_url=url,
        api_token=api_token,
        rate_limit_per_minute=rate_limit,
        cors_origins=cors_origins,
    )
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine)
    return TestClient(app), engine


def test_auth_fails_closed_when_api_token_unset(tmp_path: Path) -> None:
    client, engine = _make_client(tmp_path, api_token="")
    try:
        # Public liveness probe reports status without leaking sensitive data
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["live_trading_enabled"] is False

        # Protected endpoints fail closed (503) when API_TOKEN is unset
        for method, path in [
            ("GET", "/api/v1/health/details"),
            ("GET", "/api/v1/accounts"),
            ("POST", "/api/v1/accounts/demo/seed"),
            ("GET", "/api/v1/instruments"),
            ("GET", "/api/v1/strategies"),
            ("GET", "/api/v1/signals"),
            ("GET", "/api/v1/orders"),
            ("GET", "/api/v1/positions"),
            ("POST", "/api/v1/backtests/run"),
        ]:
            resp = client.request(method, path)
            assert resp.status_code == 503
            assert "not configured" in resp.json()["detail"].lower()
    finally:
        engine.dispose()


def test_auth_rejects_missing_and_invalid_bearer_tokens(tmp_path: Path) -> None:
    client, engine = _make_client(tmp_path, api_token="valid-token-123")
    try:
        r_missing = client.get("/api/v1/accounts")
        assert r_missing.status_code == 401
        assert r_missing.headers.get("www-authenticate") == "Bearer"

        r_wrong = client.get(
            "/api/v1/accounts", headers={"Authorization": "Bearer wrong-token"}
        )
        assert r_wrong.status_code == 401

        r_ok = client.get(
            "/api/v1/accounts", headers={"Authorization": "Bearer valid-token-123"}
        )
        assert r_ok.status_code == 200
    finally:
        engine.dispose()


def test_rate_limiter_enforces_limit_and_sets_security_headers(tmp_path: Path) -> None:
    client, engine = _make_client(tmp_path, api_token="valid-token-123", rate_limit=3)
    headers = {"Authorization": "Bearer valid-token-123"}
    try:
        for _ in range(3):
            r = client.get("/api/v1/accounts", headers=headers)
            assert r.status_code == 200
            assert r.headers["X-Content-Type-Options"] == "nosniff"
            assert r.headers["X-Frame-Options"] == "DENY"
            assert r.headers["Referrer-Policy"] == "no-referrer"
            assert r.headers["Cache-Control"] == "no-store"

        r_blocked = client.get("/api/v1/accounts", headers=headers)
        assert r_blocked.status_code == 429
        assert "Retry-After" in r_blocked.headers
    finally:
        engine.dispose()


def test_cors_allows_configured_origin_and_blocks_wildcard_or_untrusted_origin(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="Wildcard"):
        Settings(cors_origins="*").resolved_cors_origins()

    client, engine = _make_client(tmp_path, api_token="valid-token-123")
    try:
        allowed = client.options(
            "/api/v1/accounts",
            headers={
                "Origin": "http://127.0.0.1:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert allowed.status_code == 200
        assert allowed.headers.get("access-control-allow-origin") == "http://127.0.0.1:5173"

        disallowed = client.options(
            "/api/v1/accounts",
            headers={
                "Origin": "https://evil.example.com",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert disallowed.headers.get("access-control-allow-origin") is None
    finally:
        engine.dispose()


def test_request_validation_and_live_account_prohibition(tmp_path: Path) -> None:
    client, engine = _make_client(tmp_path, api_token="valid-token-123")
    headers = {"Authorization": "Bearer valid-token-123"}
    try:
        # Unknown extra field rejected (extra="forbid")
        extra = client.post(
            "/api/v1/accounts",
            json={"name": "paper", "initial_cash": "100000", "unexpected": True},
            headers=headers,
        )
        assert extra.status_code == 422

        # Attempt to create live account (is_paper=0) blocked with 403
        live = client.post(
            "/api/v1/accounts",
            json={"name": "live_attempt", "initial_cash": "100000", "is_paper": 0},
            headers=headers,
        )
        assert live.status_code == 403
        assert "live accounts are prohibited" in live.json()["detail"].lower()
    finally:
        engine.dispose()


def test_authenticate_session_health_details_with_and_without_lifespan(
    tmp_path: Path,
) -> None:
    """Reproduce UI Authenticate Session checks and verify DB session fallback."""
    url = f"sqlite:///{(tmp_path / 'auth_lifespan.db').as_posix()}"
    token = "LQ-LOCAL-DEV-2026-CHANGE-THIS"
    settings = Settings(database_url=url, api_token=token)

    # 1. With full ASGI lifespan (normal Uvicorn startup)
    app_with_lifespan = create_app(settings=settings)
    with TestClient(app_with_lifespan) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/health/details").status_code == 401
        assert (
            client.get(
                "/api/v1/health/details",
                headers={"Authorization": "Bearer wrong-token"},
            ).status_code
            == 401
        )
        details = client.get(
            "/api/v1/health/details",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert details.status_code == 200
        body = details.json()
        assert body["status"] == "ok"
        assert body["auth_configured"] is True
        assert body["database_dialect"] == "sqlite"
        assert body["live_trading_enabled"] is False
        assert token not in details.text
        assert (
            client.get(
                "/api/v1/accounts",
                headers={"Authorization": f"Bearer {token}"},
            ).status_code
            == 200
        )

    # 2. Without entering lifespan (previously raised TypeError -> HTTP 400)
    app_no_lifespan = create_app(settings=settings)
    raw_client = TestClient(app_no_lifespan)
    try:
        details_fallback = raw_client.get(
            "/api/v1/health/details",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert details_fallback.status_code == 200
        assert details_fallback.json()["database_dialect"] == "sqlite"
    finally:
        engine = getattr(app_no_lifespan.state, "engine", None)
        if engine is not None:
            engine.dispose()


def test_swagger_docs_redoc_and_openapi_endpoints_preserve_security(
    tmp_path: Path,
) -> None:
    secret_token = "swagger-docs-secret-token"
    client, engine = _make_client(tmp_path, api_token=secret_token)
    try:
        docs_resp = client.get("/docs")
        assert docs_resp.status_code == 200
        assert "/openapi.json" in docs_resp.text
        assert secret_token not in docs_resp.text

        redoc_resp = client.get("/redoc")
        assert redoc_resp.status_code == 200
        assert "/openapi.json" in redoc_resp.text
        assert secret_token not in redoc_resp.text

        schema_resp = client.get("/openapi.json")
        assert schema_resp.status_code == 200
        payload = schema_resp.json()
        assert "/api/v1/health" in payload["paths"]
        assert "/api/v1/strategies/catalog" in payload["paths"]
        assert secret_token not in schema_resp.text

        # Protected endpoints stay fail-closed even when docs are served
        assert client.get("/api/v1/strategies/catalog").status_code == 401
    finally:
        engine.dispose()


