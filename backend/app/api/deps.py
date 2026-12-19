"""FastAPI dependencies for fail-closed auth and atomic database sessions."""

from collections.abc import Iterator

from fastapi import Depends, Header, HTTPException, Request
from sqlalchemy.orm import Session, sessionmaker

from app.api.security import verify_bearer_token
from app.core.config import Settings
from app.database.session import session_scope
from app.market_data.providers import ProviderRegistry, build_provider_registry


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_provider_registry(request: Request) -> ProviderRegistry:
    registry = getattr(request.app.state, "provider_registry", None)
    if registry is None:
        settings = getattr(request.app.state, "settings", None)
        if settings is None:
            from app.core.config import get_settings

            settings = get_settings()
        registry = build_provider_registry(settings)
        request.app.state.provider_registry = registry
    return registry


def get_session_factory(request: Request) -> sessionmaker[Session]:
    """Return the app's session factory, lazily initializing it if lifespan was skipped."""
    factory = getattr(request.app.state, "session_factory", None)
    if factory is None:
        from app.core.config import get_settings
        from app.database.session import create_schema, make_engine, make_session_factory

        settings = getattr(request.app.state, "settings", None) or get_settings()
        engine = getattr(request.app.state, "engine", None)
        if engine is None:
            engine = make_engine(settings.resolved_database_url())
            request.app.state.engine = engine
        create_schema(engine)
        factory = make_session_factory(engine)
        request.app.state.session_factory = factory
    return factory


def get_db_session(
    session_factory: sessionmaker[Session] = Depends(get_session_factory),
) -> Iterator[Session]:
    with session_scope(session_factory) as session:
        yield session


def require_api_auth(
    authorization: str | None = Header(default=None),
    settings: Settings = Depends(get_app_settings),
) -> str:
    ok, status_code, detail = verify_bearer_token(authorization, settings.api_token)
    if not ok:
        headers = {"WWW-Authenticate": "Bearer"} if status_code == 401 else None
        raise HTTPException(status_code=status_code, detail=detail, headers=headers)
    return "authenticated"
