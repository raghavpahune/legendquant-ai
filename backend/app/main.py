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
    health,
    instruments,
    journal,
    market_data,
    orders,
    portfolio,
    positions,
    risk,
    signals,
    strategies,
)
from app.api.security import SecurityAndRateLimitMiddleware, SlidingWindowRateLimiter
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.database.session import create_schema, make_engine, make_session_factory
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
    configure_logging(api_token=resolved_settings.api_token, database_url=db_url)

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
    ):
        app.include_router(router)

    return app


app = create_app()
