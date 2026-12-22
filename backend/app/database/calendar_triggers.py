"""Database-level immutability triggers for the persistent exchange calendar registry.

Supports SQLite (BEFORE UPDATE / BEFORE DELETE RAISE(ABORT)) and PostgreSQL
(BEFORE UPDATE OR DELETE OR TRUNCATE trigger function raising SQLSTATE exception).
Shared by both Alembic migration 0007 and `create_schema(engine)` so test and
production databases carry identical database-enforced immutability protections.
"""

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine

IMMUTABLE_CALENDAR_TABLES: tuple[str, ...] = (
    "calendar_registry_versions",
    "exchange_session_overrides",
    "exchange_session_windows",
    "calendar_version_overrides",
    "exchange_calendar_coverage",
    "calendar_registry_audit_logs",
)

STATE_TABLE = "calendar_registry_state"
PG_TRIGGER_FN = "fn_reject_calendar_registry_mutation"


def _exec_ddl(bind: Connection | Engine, sql: str) -> None:
    if isinstance(bind, Connection):
        bind.execute(text(sql))
    else:
        with bind.begin() as conn:
            conn.execute(text(sql))


def install_calendar_immutability_triggers(bind: Connection | Engine) -> None:
    """Install database triggers blocking UPDATE/DELETE/TRUNCATE on immutable calendar tables."""
    dialect = bind.dialect.name
    if dialect == "sqlite":
        for table in IMMUTABLE_CALENDAR_TABLES:
            _exec_ddl(
                bind,
                f"CREATE TRIGGER IF NOT EXISTS trg_{table}_no_update "
                f"BEFORE UPDATE ON {table} "
                f"BEGIN SELECT RAISE(ABORT, 'Immutable calendar registry table {table}: UPDATE forbidden'); END",
            )
            _exec_ddl(
                bind,
                f"CREATE TRIGGER IF NOT EXISTS trg_{table}_no_delete "
                f"BEFORE DELETE ON {table} "
                f"BEGIN SELECT RAISE(ABORT, 'Immutable calendar registry table {table}: DELETE forbidden'); END",
            )
        _exec_ddl(
            bind,
            f"CREATE TRIGGER IF NOT EXISTS trg_{STATE_TABLE}_no_delete "
            f"BEFORE DELETE ON {STATE_TABLE} "
            f"BEGIN SELECT RAISE(ABORT, 'Table {STATE_TABLE}: DELETE forbidden'); END",
        )
        return

    if dialect == "postgresql":
        _exec_ddl(
            bind,
            f"""
            CREATE OR REPLACE FUNCTION {PG_TRIGGER_FN}()
            RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'Immutable calendar registry table %: % forbidden', TG_TABLE_NAME, TG_OP
                    USING ERRCODE = '42501';
            END;
            $$ LANGUAGE plpgsql;
            """,
        )
        for table in IMMUTABLE_CALENDAR_TABLES:
            _exec_ddl(
                bind,
                f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}",
            )
            _exec_ddl(
                bind,
                f"CREATE TRIGGER trg_{table}_immutable "
                f"BEFORE UPDATE OR DELETE ON {table} "
                f"FOR EACH ROW EXECUTE FUNCTION {PG_TRIGGER_FN}()",
            )
            _exec_ddl(
                bind,
                f"DROP TRIGGER IF EXISTS trg_{table}_no_truncate ON {table}",
            )
            _exec_ddl(
                bind,
                f"CREATE TRIGGER trg_{table}_no_truncate "
                f"BEFORE TRUNCATE ON {table} "
                f"FOR EACH STATEMENT EXECUTE FUNCTION {PG_TRIGGER_FN}()",
            )
        _exec_ddl(
            bind,
            f"DROP TRIGGER IF EXISTS trg_{STATE_TABLE}_no_delete ON {STATE_TABLE}",
        )
        _exec_ddl(
            bind,
            f"CREATE TRIGGER trg_{STATE_TABLE}_no_delete "
            f"BEFORE DELETE ON {STATE_TABLE} "
            f"FOR EACH ROW EXECUTE FUNCTION {PG_TRIGGER_FN}()",
        )
        _exec_ddl(
            bind,
            f"DROP TRIGGER IF EXISTS trg_{STATE_TABLE}_no_truncate ON {STATE_TABLE}",
        )
        _exec_ddl(
            bind,
            f"CREATE TRIGGER trg_{STATE_TABLE}_no_truncate "
            f"BEFORE TRUNCATE ON {STATE_TABLE} "
            f"FOR EACH STATEMENT EXECUTE FUNCTION {PG_TRIGGER_FN}()",
        )
        return

    raise RuntimeError(
        f"Unsupported database dialect for calendar immutability triggers: {dialect!r}"
    )


def drop_calendar_immutability_triggers(bind: Connection | Engine) -> None:
    """Drop calendar immutability triggers cleanly (used prior to table drops in downgrade)."""
    dialect = bind.dialect.name
    if dialect == "sqlite":
        for table in IMMUTABLE_CALENDAR_TABLES:
            _exec_ddl(bind, f"DROP TRIGGER IF EXISTS trg_{table}_no_update")
            _exec_ddl(bind, f"DROP TRIGGER IF EXISTS trg_{table}_no_delete")
        _exec_ddl(bind, f"DROP TRIGGER IF EXISTS trg_{STATE_TABLE}_no_delete")
        return

    if dialect == "postgresql":
        for table in IMMUTABLE_CALENDAR_TABLES:
            _exec_ddl(bind, f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
            _exec_ddl(bind, f"DROP TRIGGER IF EXISTS trg_{table}_no_truncate ON {table}")
        _exec_ddl(bind, f"DROP TRIGGER IF EXISTS trg_{STATE_TABLE}_no_delete ON {STATE_TABLE}")
        _exec_ddl(bind, f"DROP TRIGGER IF EXISTS trg_{STATE_TABLE}_no_truncate ON {STATE_TABLE}")
        _exec_ddl(bind, f"DROP FUNCTION IF EXISTS {PG_TRIGGER_FN}()")
        return

    raise RuntimeError(
        f"Unsupported database dialect for dropping calendar immutability triggers: {dialect!r}"
    )
