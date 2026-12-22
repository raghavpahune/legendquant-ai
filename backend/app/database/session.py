"""Engine setup shared by the app, tests, and Alembic."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.database.base import Base
from app.database.calendar_triggers import install_calendar_immutability_triggers
from app.models import tables as _tables  # noqa: F401  (register metadata)


def _ensure_sqlite_parent(url: str) -> None:
    if not url.startswith("sqlite:///"):
        return
    path = url.removeprefix("sqlite:///")
    if path in {"", ":memory:"} or path.startswith(":memory:") or path.startswith("file:"):
        return
    Path(path).parent.mkdir(parents=True, exist_ok=True)


@event.listens_for(Engine, "connect")
def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:
    module = getattr(dbapi_connection.__class__, "__module__", "")
    if module.startswith("sqlite3"):
        # Disable pysqlite's implicit transaction heuristics so explicit BEGIN +
        # SAVEPOINT/ROLLBACK behave atomically with SQLAlchemy session_scope.
        dbapi_connection.isolation_level = None
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA busy_timeout=5000")
        cursor.close()


@event.listens_for(Engine, "begin")
def _emit_sqlite_begin(conn) -> None:
    if conn.dialect.name == "sqlite":
        if conn.get_execution_options().get("sqlite_immediate", False):
            conn.exec_driver_sql("BEGIN IMMEDIATE")
        else:
            conn.exec_driver_sql("BEGIN")


def make_engine(url: str) -> Engine:
    _ensure_sqlite_parent(url)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    return create_engine(url, future=True, connect_args=connect_args)


def make_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


@contextmanager
def _session_tx(
    session_factory: sessionmaker[Session],
    *,
    sqlite_immediate: bool = False,
) -> Iterator[Session]:
    """Provide an atomic transactional scope with explicit commit/rollback."""
    session = session_factory()
    try:
        if sqlite_immediate and getattr(session.get_bind().dialect, "name", "") == "sqlite":
            session.connection(execution_options={"sqlite_immediate": True})
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


@contextmanager
def session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Provide an atomic transactional scope with explicit commit/rollback."""
    with _session_tx(session_factory, sqlite_immediate=False) as session:
        yield session


@contextmanager
def immediate_session_scope(session_factory: sessionmaker[Session]) -> Iterator[Session]:
    """Provide a write-serialized transactional scope (BEGIN IMMEDIATE on SQLite)."""
    with _session_tx(session_factory, sqlite_immediate=True) as session:
        yield session


def create_schema(engine: Engine) -> None:
    Base.metadata.create_all(engine)
    install_calendar_immutability_triggers(engine)
