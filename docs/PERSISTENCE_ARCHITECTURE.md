# Persistence Architecture (`backend/app/services/`)

## Layering & Transaction Boundary

The Phase 2 persistence layer wraps SQLAlchemy 2.0 sessions in an explicit atomic transaction boundary (`database/session.py:session_scope`), ensuring:
- **SQLite Atomicity:** `dbapi_connection.isolation_level = None` paired with explicit `BEGIN` on SQLAlchemy transaction start ensures `SAVEPOINT` (`begin_nested()`) and `ROLLBACK` behave atomically without `pysqlite` autocommit leaks, while `PRAGMA foreign_keys=ON` enforces referential integrity on every connection.
- **All-or-Nothing Workflow Execution:** `run_paper_trading_workflow()` persists validated candles, strategy definitions, signals, risk decisions, paper orders, executions, position updates, account cash/peak equity updates, journal entries, and audit logs within a single database transaction. Any mid-operation failure rolls back all changes cleanly.

## Service Modules

| Module | Responsibility |
|---|---|
| [`exceptions.py`](../backend/app/services/exceptions.py) | Typed domain errors (`LiveAccountForbiddenError`, `DuplicateSignalError`, `DuplicateOrderError`, `DemoAccountProtectionError`, `ProvenanceMismatchError`, `InsufficientCashError`) |
| [`accounts.py`](../backend/app/services/accounts.py) | Paper-only account creation, idempotent `demo_synthetic` seeding, confirmed demo-only resets |
| [`instruments.py`](../backend/app/services/instruments.py) | Instrument registry enforcing provenance separation (`synthetic_sample` vs real/historical) |
| [`market_data.py`](../backend/app/services/market_data.py) | Bar validation (`series_issues`), idempotent UTC `Candle` ingestion, chronological loading |
| [`strategies.py`](../backend/app/services/strategies.py) | `StrategyDefinition` seeding (`sample_sma_volume`) |
| [`signals.py`](../backend/app/services/signals.py) | UTC-normalized signal persistence with `(strategy, instrument, timeframe, bar_time)` dedup |
| [`risk_decisions.py`](../backend/app/services/risk_decisions.py) | `RiskLimit` updates (`updated_at` refresh + audit) and `RiskDecision` persistence |
| [`orders.py`](../backend/app/services/orders.py) | Paper-only order checks, buy-side approved risk-decision requirement, per-account `idempotency_key` enforcement |
| [`executions.py`](../backend/app/services/executions.py) | Atomic `Execution` creation and `Order` fill status transitions |
| [`positions.py`](../backend/app/services/positions.py) | Single-open-position enforcement and partial/full closure accounting |
| [`portfolio.py`](../backend/app/services/portfolio.py) | Cash debit/credit, `peak_equity` high-water-mark persistence, MTM portfolio summary |
| [`journal.py`](../backend/app/services/journal.py) | Append-only per-account `JournalEntry` persistence and chronological queries |
| [`audit.py`](../backend/app/services/audit.py) | Immutable `AuditLog` append and inspection |
| [`paper_workflow.py`](../backend/app/services/paper_workflow.py) | End-to-end atomic orchestration from sample/market bars to database records |

## Demo Account & Provenance Safety

- **Synthetic Demo Account (`demo_synthetic`):** Automatically seeded idempotently when `account_name=None`. Routine simulation runs skip already-processed signals and never erase historical journal entries.
- **Explicit Reset Guardrails:** `reset_demo_account(..., confirm_reset=True)` refuses unconfirmed calls, refuses any `account_type != 'synthetic_demo'`, and preserves all `AuditLog` entries.
- **Account Isolation:** Multiple user paper accounts share read-only `Instrument`, `Candle`, `StrategyDefinition`, and `Signal` records while isolating `RiskLimit`, `RiskDecision`, `Order`, `Execution`, `Position`, `Account.cash`, and `JournalEntry` rows strictly per `account_id`.
- **Live Trading Disabled:** Both `live_order_routing_enabled()` (`False`) and `ck_accounts_paper_only` (`is_paper = 1`) block live accounts and live broker routing.
