# Persistent Daily Risk Engine Architecture (`Phase 4G-1B`)

This document describes the persistent `Asia/Kolkata` daily risk-session engine introduced in **Phase 4G-1B** (`backend/app/services/daily_risk.py`, `backend/app/models/tables.py`, `backend/alembic/versions/0006_phase4g1b_daily_risk_sessions.py`, and `backend/app/services/paper_execution.py`).

---

## 1. Problem Resolved

Prior to Phase 4G-1B, `evaluate_entry_risk_for_account` evaluated DB paper risk using `daily_start_equity=portfolio.initial_cash`, cumulative lifetime `realized_pnl` / `unrealized_pnl`, `trading_costs=Decimal("0.00")`, and lifetime `orders_sent`. That caused prior-day profits or losses to distort today's daily loss limit, omitted execution fees, and left daily baselines unpersisted across server restarts or `Asia/Kolkata` midnight resets.

---

## 2. Database Model (`daily_risk_sessions` & `daily_risk_position_baselines`)

- **`DailyRiskSession` (`daily_risk_sessions`):**
  - Enforces uniqueness per `(account_id, session_date)` (`uq_drs_account_session_date`), storing `session_timezone='Asia/Kolkata'`, `is_trading_day` (`1` on Mon–Fri outside `KNOWN_NSE_BSE_HOLIDAYS`, else `0`), `session_start_equity`, `session_start_cash`, `current_equity`, `peak_equity_snapshot`, daily `realized_pnl`, daily `unrealized_pnl`, daily `trading_costs`, `daily_net_pnl`, `daily_loss`, `daily_loss_limit`, `daily_drawdown_pct`, `cumulative_drawdown_pct`, `risk_status`, `orders_count`, `initialized_at`, and `last_calculated_at`.
  - Valid values for `risk_status`: `within_limits`, `daily_loss_breached`, `max_drawdown_breached`, `kill_switch_engaged`.
- **`DailyRiskPositionBaseline` (`daily_risk_position_baselines`):**
  - Enforces uniqueness per `(session_id, position_id)`.
  - Stores opening `start_quantity`, `start_mark_price`, and `start_market_value` for every open position carried into a new `Asia/Kolkata` session.

---

## 3. Session Boundary & Accounting Guarantees

1. **Explicit `Asia/Kolkata` Timezone:** `kolkata_session_date(as_of)` rejects naive datetimes and maps UTC timestamps cleanly across IST midnight (`18:30:00Z` == `00:00:00+05:30` next session date).
2. **Idempotent Initialization & Restart Safety:** Repeated calls to `ensure_daily_risk_session` within the same `session_date` never modify `session_start_equity`, `session_start_cash`, or `initialized_at`. Baselines survive backend restarts intact.
3. **Carried-Forward Open Positions & Corporate Actions:**
   - Pre-session opening marks resolve from the latest canonical candle strictly before `session_date` (`bar_day < session_date`), falling back cleanly to persisted `pos.average_price` if no earlier candle exists.
   - If a split/bonus (`PositionCorporateAction`) occurs on `ex_date == session_date`, `eff_start_mark = start_market_value / (start_quantity * today_share_factor)` keeps daily P&L continuous across ex-dates with zero phantom split losses.
4. **Zero Double-Counting Daily P&L & Costs Identity:**
   - `daily_realized`: gross execution price P&L on sells during `[start_utc, end_utc)` relative to carried opening mark (or intraday `pos.average_price` for same-day buys).
   - `daily_unrealized`: open mark-to-market delta relative to carried opening mark (or intraday entry price).
   - `trading_costs`: sum of `Execution.fees` within `[start_utc, end_utc)`.
   - `daily_net_pnl = realized_pnl + unrealized_pnl - trading_costs`.
   - `daily_loss = max(0, -daily_net_pnl)`.
   - `daily_loss_limit = max(0.01, session_start_equity * max_daily_loss_fraction)`.
5. **High-Water-Mark Drawdown Preservation:** `Account.peak_equity` never decreases or resets at `Asia/Kolkata` midnight. When `cumulative_drawdown_pct >= max_drawdown_fraction * 100`, entries stay blocked even after `daily_loss` resets on the new day.
6. **Fail-Closed Missing/Corrupted Baseline Handling:** `get_current_daily_risk_session(..., initialize_if_missing=False)` raises `LookupError` when missing and `ValueError` on corrupted non-positive baselines; `evaluate_entry_risk_for_account(..., strict_baseline=True)` records an audited `rejected` `RiskDecision` without inventing default financial values.

---

## 4. Authenticated API Endpoints & UI

- `GET /api/v1/risk/session/{account_id}` (`?initialize_if_missing=true|false`) -> returns recalculated current IST `DailyRiskSessionResponse`.
- `GET /api/v1/risk/sessions/{account_id}` (`?limit=30`) -> returns newest-first `list[DailyRiskSessionResponse]`.
- Frontend `RiskManagementPage` renders the active IST baseline KPI cards, utilization progress bar, status & trading-day badges, and historical session table across both Light and Dark themes using CSS custom properties.
