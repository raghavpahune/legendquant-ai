# Database Schema (`backend/app/models/tables.py`)

This document describes the active 19-table Phase 4G-1B schema supporting paper-trading persistence, NSE/BSE market-data provider metadata, corporate-action position continuity, persistent Asia/Kolkata daily risk baselines, and quantitative research history in SQLite (default) and PostgreSQL 16 (migration head: `0006_phase4g1b_daily_risk_sessions`).

## Financial & Timestamp Type Conventions

- **Prices (`Numeric(18, 4)`):** Stored as exact fixed-point decimals (`open`, `high`, `low`, `close`, `limit_price`, `stop_price`, `price`, `average_price`, `target_price`, `original_average_price`, `original_stop_price`, `original_target_price`, `entry_price`, `exit_price`).
- **Share Entitlement Factors & Fractional Carry (`Numeric(18, 6)`):** `fractional_entitlement`, `share_factor`, `fractional_delta`, `before_fractional_entitlement`, `after_fractional_entitlement`.
- **Cash, Fees, Slippage, P&L (`Numeric(18, 2)`):** Stored as exact 2-decimal currency values (`initial_cash`, `cash`, `peak_equity`, `potential_loss`, `fees`, `slippage`, `realized_pnl`, `gross_pnl`, `net_pnl`).
- **Fractions & Probabilities (`Numeric(10, 6)`):** `risk_fraction`, `stop_fraction`, `max_daily_loss_fraction`, `max_drawdown_fraction`, `probability`.
- **Timestamps (`UTCDateTime`):** Custom SQLAlchemy `TypeDecorator` over `DateTime(timezone=True)` that converts timezone-aware inputs to UTC before persistence and guarantees timezone-aware UTC `datetime` values on read in both SQLite and PostgreSQL.

---

## Tables & Key Constraints

1. **`instruments`**
   - Unique: `(symbol, exchange)`
   - Metadata columns: `sector`, `isin`, `lot_size` (`>= 1` constraint, added in `0003`), and nullable `market_cap` (`Numeric(20, 2)`, `ck_instruments_market_cap_nonneg >= 0` constraint, added in `0004`; never fabricated when unknown).
   - Provenance check: `provenance IN ('synthetic_sample', 'historical_import', 'broker_feed')` and `is_sample IN (0, 1)`. Synthetic demo instruments must never share rows with real/broker feeds.
2. **`instrument_symbol_mappings`** *(Phase 4D)*
   - FK: `instrument_id -> instruments.id`
   - Unique: `(instrument_id, provider)` (`uq_mapping_inst_provider`) and `(provider, exchange, provider_symbol)` (`uq_mapping_provider_symbol`).
   - Maps normalized LegendQuant instruments to broker-specific symbols and numeric tokens (`provider_token`, e.g., Zerodha `instrument_token`, Angel One `symboltoken`, Upstox `instrument_key`).
3. **`corporate_actions`** *(Phase 4D)*
   - FK: `instrument_id -> instruments.id`
   - Unique: `(instrument_id, action_type, ex_date, source)` (`uq_corporate_action_identity`).
   - Checks: `action_type IN ('dividend', 'split', 'bonus', 'rights', 'merger', 'other')`. Stores Decimal `ratio_numerator`, `ratio_denominator`, and `cash_amount`.
4. **`market_data_ingestion_logs`** *(Phase 4D)*
   - Optional FK: `instrument_id -> instruments.id`
   - Persistent audit trail of every historical ingestion attempt (`status IN ('success', 'partial', 'rejected', 'failed')`, `provenance`, bar counts, `missing_sessions_count`, `invalid_bars_count`, sanitized `error_message`).
5. **`candles`**
   - FK: `instrument_id -> instruments.id`
   - Unique: `(instrument_id, timeframe, bar_time, source)` (`uq_candle_identity`)
   - Index: `ix_candles_lookup (instrument_id, timeframe, bar_time)`
   - Checks: positive prices, `high >= low`, `volume >= 0` (`BigInteger`).
6. **`strategy_definitions`**
   - Unique: `code` (`sample_sma_volume`, `minervini`, `oneil`, `weinstein`).
7. **`accounts`**
   - Unique: `name`
   - Checks: `is_paper = 1` (`ck_accounts_paper_only` enforces paper-only at DB level), `account_type IN ('synthetic_demo', 'user_paper')`, `initial_cash > 0`, `cash >= 0`, `peak_equity >= initial_cash`.
8. **`risk_limits`**
   - Unique FK: `account_id -> accounts.id`
   - `updated_at` automatically refreshes via `onupdate` and service updates.
   - Checks: valid fraction ranges, `max_open_positions >= 1`, `max_orders_per_run >= 1`, `kill_switch IN (0, 1)`.
9. **`signals`**
   - FKs: `strategy_id -> strategy_definitions.id`, `instrument_id -> instruments.id`
   - Unique: `(strategy_id, instrument_id, timeframe, bar_time)` (`uq_signal_identity`)
   - Checks: `direction IN ('buy', 'sell')`.
10. **`risk_decisions`**
   - FKs: `account_id -> accounts.id`, `signal_id -> signals.id`
   - Checks: `verdict IN ('approved', 'rejected')`, `quantity >= 0`, `potential_loss >= 0`.
11. **`orders`**
   - FKs: `account_id`, `instrument_id`, `signal_id`, `risk_decision_id` (nullable for sell exits; enforced non-null for buys via `ck_orders_buy_requires_risk_decision`).
   - Includes `strategy_code`, `timeframe`, `signal_time`, `limit_price`, `stop_price`, `idempotency_key`.
   - Unique: `(account_id, idempotency_key)` (`uq_order_account_idempotency`).
   - Checks: valid `side`, `order_type`, `status`, `requested_quantity > 0`, `0 <= filled_quantity <= requested_quantity`.
12. **`executions`**
   - FK: `order_id -> orders.id`
   - Checks: `quantity > 0`, `price > 0`, `fees >= 0`, `slippage >= 0`.
13. **`positions`**
    - FKs: `account_id`, `instrument_id`, `entry_order_id -> orders.id`, `exit_order_id -> orders.id`.
    - Indexes: `ix_positions_account_status`, partial unique index `uq_positions_open_account_instrument_strategy` (`WHERE status = 'open'`).
    - Corporate-action continuity columns *(Phase 4G-1A)*: nullable `original_quantity`, `original_average_price`, `original_stop_price`, `original_target_price`, plus non-negative `fractional_entitlement` (`Numeric(18, 6)`, default `0.000000`) so split/bonus adjustments preserve original order entry scale and explicit fractional remainder without fabricating cash-in-lieu.
    - Checks: valid `side` & `status`, `fractional_entitlement >= 0`, state consistency (`open` requires `quantity > 0 AND closed_at IS NULL`; `closed` requires `quantity = 0 AND closed_at IS NOT NULL`).
14. **`position_corporate_actions`** *(Phase 4G-1A)*
    - FKs: `account_id -> accounts.id`, `position_id -> positions.id`, `corporate_action_id -> corporate_actions.id`.
    - Unique: `(position_id, corporate_action_id)` (`uq_pos_corp_action_once`) — guarantees idempotent continuity reconciliation across ex-dates and app restarts.
    - Snapshots `before_*` and `after_*` values for `quantity`, `average_price`, `stop_price`, `target_price`, `fractional_entitlement`, `share_factor`, and `fractional_delta`.
15. **`journal_entries`**
    - FKs: `account_id`, `position_id`, `entry_order_id`, `exit_order_id`.
    - Unique: `(account_id, strategy_code, symbol, signal_time, exit_time)` (`uq_journal_signal`) — isolates accounts and preserves partial-exit tranches.
    - Checks: `quantity > 0`, `fees >= 0`, `slippage >= 0`.
16. **`audit_logs`**
    - Optional FK: `account_id -> accounts.id`. Preserved even on synthetic demo account resets and updated with `position_corporate_action` continuity events.
17. **`research_runs`** *(Phase 4F)*
    - Persisted quantitative research outputs across `run_type IN ('scanner', 'backtest', 'walk_forward', 'comparison')`.
    - Tracks `strategy_code`, `strategy_category`, `universe_mode`, `symbols_json`, `benchmark_symbol`, `timeframe`, `[start_date, end_date]`, `initial_cash` (`Numeric(18, 2)`), `fee_bps` & `slippage_bps` (`Numeric(10, 4)`), `parameters_json`, `sample_sufficiency`, headline performance columns (`total_return_pct`, `cagr_pct`, `max_drawdown_pct`, `sharpe_ratio`, `sortino_ratio`, `win_rate_pct`, `profit_factor`, `trade_count`), and `summary_json` payload.
18. **`daily_risk_sessions`** *(Phase 4G-1B)*
    - FK: `account_id -> accounts.id`
    - Unique: `(account_id, session_date)` (`uq_drs_account_session_date`), Index: `ix_drs_account_date`.
    - Tracks `session_date` (`Date`), `session_timezone` (`Asia/Kolkata`), `is_trading_day` (`0|1`), `session_start_equity`, `session_start_cash`, `current_equity`, `peak_equity_snapshot`, `realized_pnl`, `unrealized_pnl`, `trading_costs`, `daily_net_pnl`, `daily_loss`, `daily_loss_limit`, `daily_drawdown_pct`, `cumulative_drawdown_pct`, `risk_status` (`within_limits`, `daily_loss_breached`, `max_drawdown_breached`, `kill_switch_engaged`), `orders_count`, `initialized_at`, and `last_calculated_at`.
    - Constraints enforce positive `session_start_equity` / `peak_equity_snapshot` / `daily_loss_limit` and non-negative cash/costs/loss/drawdown/orders.
19. **`daily_risk_position_baselines`** *(Phase 4G-1B)*
    - FKs: `session_id -> daily_risk_sessions.id`, `position_id -> positions.id`, `instrument_id -> instruments.id`.
    - Unique: `(session_id, position_id)` (`uq_drpb_session_position`).
    - Snapshots each carried-forward open position's opening session quantity (`start_quantity`), pre-session reference price (`start_mark_price`), and opening market value (`start_market_value`) so subsequent intraday partial/full sells and mark-to-market valuations compute exact daily P&L without double-counting prior-session profit or corporate-action split adjustments.

---

## Planned Future Entities (Not Created Yet)

Users/auth tables, dedicated saved watchlist tables, automated daily portfolio experiment runners (`₹10L` Phase 4G+), ML experiment tracking (`mlruns`), and news sentiment tables remain deferred until their respective implementation phases.
