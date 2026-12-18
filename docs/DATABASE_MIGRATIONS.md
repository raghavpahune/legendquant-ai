# Database Migrations (`alembic`)

Schema migrations are managed with Alembic (`alembic.ini`, `backend/alembic/`).

## Migration Revisions

1. **`0001_initial_schema`** — Initial 12-table baseline schema (legacy string prices and timestamps).
2. **`0002_phase2_financial_types_and_constraints`** — Non-destructive upgrade to `Numeric(18, 4)` / `Numeric(18, 2)` / `Numeric(10, 6)`, `UTCDateTime`, paper-only account check constraints, `peak_equity`, `orders.stop_price` + idempotency key, `positions` order links + partial open-position unique index, `signals` identity constraint, and `account_id`-scoped journal uniqueness. Preserves existing records in SQLite (converting ISO-8601 strings to UTC without SQLite `CAST(... AS DATETIME)` truncation) and PostgreSQL.

## Backup Before Migrating

Always back up an existing SQLite database file before running migrations:

```powershell
Copy-Item data\legendquant.db "data\legendquant.db.bak-$(Get-Date -Format yyyyMMdd-HHmmss)"
```

For PostgreSQL, take a logical dump with `pg_dump` prior to upgrading.

## Running Migrations (Windows PowerShell)

By default, `backend/alembic/env.py` resolves `DATABASE_URL` via `Settings.resolved_database_url()` (defaulting to `sqlite:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db`), or accepts `-x db_url=...`.

```powershell
# Check current revision
.\.venv\Scripts\alembic.exe current

# Upgrade to latest schema
.\.venv\Scripts\alembic.exe upgrade head

# Downgrade one revision
.\.venv\Scripts\alembic.exe downgrade -1

# Upgrade a specific SQLite or PostgreSQL target
.\.venv\Scripts\alembic.exe -x db_url=sqlite:///C:/Users/Lenovo/legendquant-ai/data/legendquant.db upgrade head
```

## Validation Rules

- SQLite uses `render_as_batch=True` with `PRAGMA foreign_keys=OFF` solely around batch DDL and `PRAGMA foreign_keys=ON` restored immediately afterwards.
- Never delete existing rows to force a migration to pass; supply defaults or SQL backfills (`UPDATE`) for newly added non-null columns.
