"""FastAPI application entrypoint for LegendQuant AI paper-trading backend."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.engine import Engine

from app import __version__
from app.api.routers import (
    accounts,
    backtests,
    calendar,
    health,
    instruments,
    journal,
    market_data,
    orders,
    portfolio,
    positions,
    research,
    risk,
    signals,
    strategies,
)
from app.api.security import SecurityAndRateLimitMiddleware, SlidingWindowRateLimiter
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, redact_text
from app.database.session import create_schema, make_engine, make_session_factory
from app.market_data.calendar import (
    CalendarConcurrencyError,
    CalendarCoverageError,
    CalendarDomainError,
    RegistryNoActiveVersionError,
    RegistryUnavailableError,
    SessionWindowUnverifiedError,
    SyntheticCalendarIsolationError,
    UnverifiedCalendarHorizonError,
)
from app.market_data.providers import (
    MarketDataProviderError,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    build_provider_registry,
)
from app.services.exceptions import (
    DemoAccountProtectionError,
    DuplicateOrderError,
    DuplicateSignalError,
    InsufficientCashError,
    LiveAccountForbiddenError,
    PersistenceError,
    ProvenanceMismatchError,
)

logger = logging.getLogger("legendquant.api")


def create_app(
    *,
    settings: Settings | None = None,
    engine: Engine | None = None,
    auto_create_schema: bool = True,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    db_url = resolved_settings.resolved_database_url()
    configure_logging(
        api_token=resolved_settings.api_token,
        database_url=db_url,
        extra_secrets=resolved_settings.sensitive_secrets(),
    )

    owns_engine = engine is None
    db_engine = engine
    session_factory = None
    if db_engine is not None:
        if auto_create_schema:
            create_schema(db_engine)
        session_factory = make_session_factory(db_engine)

    @asynccontextmanager
    async def lifespan(app_instance: FastAPI):
        nonlocal db_engine, session_factory
        if db_engine is None:
            db_engine = make_engine(db_url)
            if auto_create_schema:
                create_schema(db_engine)
            session_factory = make_session_factory(db_engine)
            app_instance.state.engine = db_engine
            app_instance.state.session_factory = session_factory
        try:
            yield
        finally:
            if owns_engine and db_engine is not None:
                db_engine.dispose()

    app = FastAPI(
        title="LegendQuant AI Paper-Trading API",
        version=__version__,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.state.engine = db_engine
    app.state.session_factory = session_factory
    app.state.provider_registry = build_provider_registry(resolved_settings)

    cors_origins = resolved_settings.resolved_cors_origins()
    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=False,
            allow_methods=["GET", "POST", "PUT", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type"],
        )

    limiter = SlidingWindowRateLimiter(resolved_settings.rate_limit_per_minute)
    app.add_middleware(SecurityAndRateLimitMiddleware, limiter=limiter)

    def _safe_error_detail(exc: Exception) -> str:
        secrets = [db_url, *resolved_settings.sensitive_secrets()]
        if resolved_settings.api_token:
            secrets.append(resolved_settings.api_token)
        return redact_text(str(exc), secrets)

    def _sanitize_value(val: object) -> object:
        if isinstance(val, str):
            secrets = [db_url, *resolved_settings.sensitive_secrets()]
            if resolved_settings.api_token:
                secrets.append(resolved_settings.api_token)
            return redact_text(val, secrets)
        if isinstance(val, dict):
            return {str(k): _sanitize_value(v) for k, v in val.items()}
        if isinstance(val, list):
            return [_sanitize_value(v) for v in val]
        return val

    def _calendar_http_status(exc: CalendarDomainError) -> int:
        if isinstance(exc, SyntheticCalendarIsolationError):
            return 400
        if isinstance(exc, CalendarConcurrencyError):
            return 409
        if isinstance(exc, RegistryNoActiveVersionError):
            if exc.error_code == "calendar_version_not_found":
                return 404
            return 503
        if isinstance(exc, RegistryUnavailableError):
            return 503
        if isinstance(
            exc,
            (
                UnverifiedCalendarHorizonError,
                SessionWindowUnverifiedError,
                CalendarCoverageError,
            ),
        ):
            return 422
        if exc.error_code == "calendar_immutability_violation":
            return 409
        return 400

    @app.exception_handler(UnverifiedCalendarHorizonError)
    @app.exception_handler(SessionWindowUnverifiedError)
    @app.exception_handler(CalendarCoverageError)
    @app.exception_handler(RegistryNoActiveVersionError)
    @app.exception_handler(RegistryUnavailableError)
    @app.exception_handler(CalendarConcurrencyError)
    @app.exception_handler(SyntheticCalendarIsolationError)
    @app.exception_handler(CalendarDomainError)
    async def _handle_calendar_domain_error(
        _request: Request, exc: CalendarDomainError
    ):
        status_code = _calendar_http_status(exc)
        raw_payload = exc.to_payload()
        # Never expose raw database driver/SQL/connection strings on infrastructure unavailability
        if isinstance(exc, RegistryUnavailableError) and not isinstance(
            exc, RegistryNoActiveVersionError
        ):
            logger.warning("Calendar registry unavailable: %s", _safe_error_detail(exc))
            detail = "Exchange calendar registry service is temporarily unavailable."
            safe_details: dict[str, object] = {}
        else:
            detail = _safe_error_detail(exc)
            sanitized_details = _sanitize_value(raw_payload.get("details") or {})
            safe_details = sanitized_details if isinstance(sanitized_details, dict) else {}

        return JSONResponse(
            status_code=status_code,
            content={
                "detail": detail,
                "error_code": raw_payload.get("error_code"),
                "exchange": raw_payload.get("exchange"),
                "session_date": raw_payload.get("session_date"),
                "year": raw_payload.get("year"),
                "version_seq": raw_payload.get("version_seq"),
                "version_tag": raw_payload.get("version_tag"),
                "coverage_status": raw_payload.get("coverage_status"),
                "calendar_mode": raw_payload.get("calendar_mode"),
                "details": safe_details,
            },
        )

    @app.exception_handler(ProviderNotConfiguredError)
    async def _handle_provider_unconfigured(
        _request: Request, exc: ProviderNotConfiguredError
    ):
        return JSONResponse(status_code=503, content={"detail": _safe_error_detail(exc)})

    @app.exception_handler(ProviderRateLimitError)
    async def _handle_provider_rate_limit(
        _request: Request, exc: ProviderRateLimitError
    ):
        return JSONResponse(
            status_code=429,
            content={"detail": _safe_error_detail(exc)},
            headers={"Retry-After": str(exc.retry_after_seconds)},
        )

    @app.exception_handler(MarketDataProviderError)
    async def _handle_provider_error(_request: Request, exc: MarketDataProviderError):
        return JSONResponse(status_code=502, content={"detail": _safe_error_detail(exc)})

    @app.exception_handler(LiveAccountForbiddenError)
    async def _handle_live_forbidden(_request: Request, exc: LiveAccountForbiddenError):
        return JSONResponse(status_code=403, content={"detail": str(exc)})

    @app.exception_handler(DuplicateSignalError)
    @app.exception_handler(DuplicateOrderError)
    async def _handle_conflict(_request: Request, exc: PersistenceError):
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(DemoAccountProtectionError)
    @app.exception_handler(ProvenanceMismatchError)
    @app.exception_handler(InsufficientCashError)
    @app.exception_handler(ValueError)
    @app.exception_handler(TypeError)
    async def _handle_bad_request(_request: Request, exc: Exception):
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(LookupError)
    async def _handle_not_found(_request: Request, exc: LookupError):
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(RequestValidationError)
    async def _handle_validation_error(_request: Request, exc: RequestValidationError):
        # Return sanitized structural field errors without echoing sensitive inputs
        safe_errors = [
            {"loc": err.get("loc"), "msg": err.get("msg"), "type": err.get("type")}
            for err in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": safe_errors})

    @app.exception_handler(Exception)
    async def _handle_unexpected(_request: Request, exc: Exception):
        logger.exception("Unhandled API error: %s", type(exc).__name__)
        return JSONResponse(status_code=500, content={"detail": "Internal server error."})

    for router in (
        health.router,
        calendar.router,
        accounts.router,
        instruments.router,
        market_data.router,
        strategies.router,
        signals.router,
        risk.router,
        orders.router,
        positions.router,
        portfolio.router,
        journal.router,
        backtests.router,
        research.router,
    ):
        app.include_router(router)

    return app


app = create_app()
