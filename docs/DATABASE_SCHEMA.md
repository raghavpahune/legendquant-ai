# Database Schema (`backend/app/models/tables.py`)

This document describes the active 12-table Phase 2 schema supporting paper-trading persistence in SQLite (default) and PostgreSQL 16.

## Financial & Timestamp Type Conventions

- **Prices (`Numeric(18, 4)`):** Stored as exact fixed-point decimals (`open`, `high`, `low`, `close`, `limit_price`, `stop_price`, `price`, `average_price`, `target_price`, `entry_price`, `exit_price`).
- **Cash, Fees, Slippage, P&L (`Numeric(18, 2)`):** Stored as exact 2-decimal currency values (`initial_cash`, `cash`, `peak_equity`, `potential_loss`, `fees`, `slippage`, `realized_pnl`, `gross_pnl`, `net_pnl`).
- **Fractions & Probabilities (`Numeric(10, 6)`):** `risk_fraction`, `stop_fraction`, `max_daily_loss_fraction`, `max_drawdown_fraction`, `probability`.
- **Timestamps (`UTCDateTime`):** Custom SQLAlchemy `TypeDecorator` over `DateTime(timezone=True)` that converts timezone-aware inputs to UTC before persistence and guarantees timezone-aware UTC `datetime` values on read in both SQLite and PostgreSQL.

---

## Tables & Key Constraints

1. **`instruments`**
   - Unique: `(symbol, exchange)`
   - Provenance check: `provenance IN ('synthetic_sample', 'historical_import', 'broker_feed')` and `is_sample IN (0, 1)`. Synthetic demo instruments must never share rows with real/broker feeds.
2. **`candles`**
   - FK: `instrument_id -> instruments.id`
   - Unique: `(instrument_id, timeframe, bar_time, source)` (`uq_candle_identity`)
   - Index: `ix_candles_lookup (instrument_id, timeframe, bar_time)`
   - Checks: positive prices, `high >= low`, `volume >= 0` (`BigInteger`).
3. **`strategy_definitions`**
   - Unique: `code` (`sample_sma_volume` seeded idempotently).
4. **`accounts`**
   - Unique: `name`
   - Checks: `is_paper = 1` (`ck_accounts_paper_only` enforces paper-only at DB level), `account_type IN ('synthetic_demo', 'user_paper')`, `initial_cash > 0`, `cash >= 0`, `peak_equity >= initial_cash`.
5. **`risk_limits`**
   - Unique FK: `account_id -> accounts.id`
   - `updated_at` automatically refreshes via `onupdate` and service updates.
   - Checks: valid fraction ranges, `max_open_positions >= 1`, `max_orders_per_run >= 1`, `kill_switch IN (0, 1)`.
6. **`signals`**
   - FKs: `strategy_id -> strategy_definitions.id`, `instrument_id -> instruments.id`
   - Unique: `(strategy_id, instrument_id, timeframe, bar_time)` (`uq_signal_identity`)
   - Checks: `direction IN ('buy', 'sell')`.
7. **`risk_decisions`**
   - FKs: `account_id -> accounts.id`, `signal_id -> signals.id`
   - Checks: `verdict IN ('approved', 'rejected')`, `quantity >= 0`, `potential_loss >= 0`.
8. **`orders`**
   - FKs: `account_id`, `instrument_id`, `signal_id`, `risk_decision_id` (nullable for sell exits; enforced non-null for buys via `ck_orders_buy_requires_risk_decision`).
   - Includes `strategy_code`, `timeframe`, `signal_time`, `limit_price`, `stop_price`, `idempotency_key`.
   - Unique: `(account_id, idempotency_key)` (`uq_order_account_idempotency`).
   - Checks: valid `side`, `order_type`, `status`, `requested_quantity > 0`, `0 <= filled_quantity <= requested_quantity`.
9. **`executions`**
   - FK: `order_id -> orders.id`
   - Checks: `quantity > 0`, `price > 0`, `fees >= 0`, `slippage >= 0`.
10. **`positions`**
    - FKs: `account_id`, `instrument_id`, `entry_order_id -> orders.id`, `exit_order_id -> orders.id`.
    - Indexes: `ix_positions_account_status`, partial unique index `uq_positions_open_account_instrument_strategy` (`WHERE status = 'open'`).
    - Checks: valid `side` & `status`, state consistency (`open` requires `quantity > 0 AND closed_at IS NULL`; `closed` requires `quantity = 0 AND closed_at IS NOT NULL`).
11. **`journal_entries`**
    - FKs: `account_id`, `position_id`, `entry_order_id`, `exit_order_id`.
    - Unique: `(account_id, strategy_code, symbol, signal_time, exit_time)` (`uq_journal_signal`) — isolates accounts and preserves partial-exit tranches.
    - Checks: `quantity > 0`, `fees >= 0`, `slippage >= 0`.
12. **`audit_logs`**
    - Optional FK: `account_id -> accounts.id`. Preserved even on synthetic demo account resets.

---

## Planned Future Entities (Not Created Yet)

Users/auth tables, broker token vaults, live feeds, historical backtest batches, ML experiment tracking (`mlruns`), and news sentiment tables remain deferred until their respective implementation phases.
