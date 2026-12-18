"""Alembic migration environment supporting SQLite (batch mode) and PostgreSQL."""

from logging.config import fileConfig
from pathlib import Path
import sys

from alembic import context
from sqlalchemy import text

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.database.base import Base
from app.database.session import make_engine
from app.models import tables as _tables  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _resolve_url() -> str:
    x_args = context.get_x_argument(as_dictionary=True)
    if x_args.get("db_url"):
        return str(x_args["db_url"]).strip()
    configured = (config.get_main_option("sqlalchemy.url") or "").strip()
    if configured:
        return configured
    return get_settings().resolved_database_url()


def run_migrations_offline() -> None:
    url = _resolve_url()
    is_sqlite = url.startswith("sqlite")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=is_sqlite,
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = _resolve_url()
    connectable = make_engine(url)
    is_sqlite = url.startswith("sqlite")

    with connectable.connect() as connection:
        if is_sqlite:
            # SQLite PRAGMA foreign_keys only changes outside an active transaction.
            raw_conn = connection.connection.dbapi_connection
            cur = raw_conn.cursor()
            cur.execute("PRAGMA foreign_keys=OFF")
            cur.close()

        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=is_sqlite,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()

        if is_sqlite:
            raw_conn = connection.connection.dbapi_connection
            cur = raw_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.close()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
