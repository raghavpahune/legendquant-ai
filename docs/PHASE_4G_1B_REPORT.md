# Phase 4G-1B Implementation Report — Persistent Daily Risk Engine & Research Optimization

**Milestone:** `Phase 4G-1B`
**Branch:** `master`
**Live Trading Status:** Strictly disabled (`live_order_routing_enabled() == False`, `is_paper = 1`)

---

## 1. Deliverables Summary

1. **Database Models & Reversible Alembic Migration (`0006`):**
   - Added `DailyRiskSession` (`daily_risk_sessions`, unique `(account_id, session_date)`) and `DailyRiskPositionBaseline` (`daily_risk_position_baselines`, unique `(session_id, position_id)`) to `backend/app/models/tables.py` using `Numeric` (`MONEY_NUMERIC`, `PRICE_NUMERIC`) and `UTCDateTime`.
   - Added additive, reversible migration `backend/alembic/versions/0006_phase4g1b_daily_risk_sessions.py` and verified full upgrade/downgrade paths (`test_alembic_migrations.py`) as well as non-destructive migration of local `data/legendquant.db` (backed up pre-migration to `.run/backups/phase4g1b_pre_0006.db`).
2. **Persisted Asia/Kolkata Daily Risk Engine (`backend/app/services/daily_risk.py` & `paper_execution.py`):**
   - Implemented explicit `Asia/Kolkata` calendar date resolution (`kolkata_session_date`), holiday/weekend tracking (`is_kolkata_trading_day`), carried-position pre-session opening mark snapshots (`DailyRiskPositionBaseline`) with same-day split/bonus continuity awareness, zero-double-counting daily P&L & fee accounting (`daily_net_pnl = realized_pnl + unrealized_pnl - trading_costs`), persistent cumulative HWM drawdown across midnights, and fail-closed handling when strict baselines are missing or corrupted.
   - Replaced the legacy Phase 3 `evaluate_entry_risk_for_account` shortcut (`daily_start_equity=portfolio.initial_cash`, `trading_costs=Decimal("0.00")`) with live persisted `DailyRiskSession` evaluation, gated `submit_paper_order` against `risk_status != 'within_limits'`, and integrated `ensure_daily_risk_session` / `recalculate_daily_risk_session` across account creation, demo reset, risk limit updates, and order execution.
3. **O(N) Causal Indicator Series & Research Engine Optimization:**
   - Resolved top-level circular import in `backend/app/research/scanner.py` so `import app.research` succeeds standalone.
   - Added O(N) causal Decimal series helpers (`rolling_high_series`, `rolling_low_series`, `highest_high_prior_series`, `lowest_low_prior_series`, `average_percentage_range_series`, `weighted_relative_strength_return_series`, `mansfield_relative_strength_series`, `rsi_wilder_series`, `atr_decimal_series`, `bollinger_zscore_series`, `relative_volume_series`), O(1) `weighted_relative_strength_return`, bounded `@lru_cache(maxsize=16384)` ISO timestamp parsing, `_CausalBarPrefixView`, and `precompute_series()` across all 7 strategy classes.
   - Updated `run_research_backtest()` to share precomputed causal benchmark/regime/peer-RS/indicator series across universe symbols without O(N^2) list slicing or future look-ahead.
   - Recorded `66.6%` to `94.4%` latency reductions across all benchmarks with exact financial parity (bounded `5.089 MB` vs `1.958 MB` peak memory trade-off per 5x750 run).
4. **API, Frontend & Documentation:**
   - Exposed `GET /api/v1/risk/session/{account_id}` and `GET /api/v1/risk/sessions/{account_id}` behind Bearer auth.
   - Enhanced `RiskManagementPage.tsx` using existing Light/Dark theme CSS variables (zero hardcoded hex colors) to show IST baseline KPI cards, daily-loss utilization meter, status/trading-day badges, and session history.
   - Authored/updated `docs/RISK_MANAGEMENT.md`, `docs/TEST_RESULTS.md`, `docs/DATABASE_SCHEMA.md`, `docs/RESEARCH_ENGINE.md`, `PROJECT_HANDOFF.md`, `README.md`, and `scripts/benchmark_research.py`.

---

## 2. Files Created & Modified

### Created
- `backend/alembic/versions/0006_phase4g1b_daily_risk_sessions.py`
- `backend/app/services/daily_risk.py`
- `backend/tests/test_daily_risk_persistence.py`
- `backend/tests/test_research_optimization.py`
- `scripts/benchmark_research.py`
- `docs/RISK_MANAGEMENT.md`
- `docs/TEST_RESULTS.md`
- `docs/PHASE_4G_1B_REPORT.md`

### Modified
- `backend/app/models/tables.py`
- `backend/app/services/accounts.py`
- `backend/app/services/orders.py`
- `backend/app/services/risk_decisions.py`
- `backend/app/services/paper_execution.py`
- `backend/app/services/__init__.py`
- `backend/app/api/schemas.py`
- `backend/app/api/routers/risk.py`
- `backend/app/strategies/indicators.py`
- `backend/app/strategies/framework.py`
- `backend/app/strategies/sample_sma.py`
- `backend/app/strategies/legends/minervini.py`
- `backend/app/strategies/legends/oneil.py`
- `backend/app/strategies/legends/weinstein.py`
- `backend/app/research/strategies.py`
- `backend/app/research/scanner.py`
- `backend/app/research/engine.py`
- `backend/tests/test_alembic_migrations.py`
- `frontend/src/types.ts`
- `frontend/src/api/client.ts`
- `frontend/src/App.tsx`
- `frontend/src/styles.css`
- `frontend/src/pages/RiskManagementPage.tsx`
- `frontend/src/test/client.test.ts`
- `frontend/src/test/App.test.tsx`
- `frontend/e2e/test_browser_workflow.py`
- `docs/DATABASE_SCHEMA.md`, `docs/RESEARCH_ENGINE.md`, `PROJECT_HANDOFF.md`, `README.md`

---

## 3. Known Limitations & Remaining Backlog (Deferred to Phase 4G-2+)

- **Holiday Calendar (`backend/app/market_data/calendar.py`):** Still relies on a static sample holiday list (`2024–2026`); dynamic / full historical NSE & BSE holiday coverage and Muhurat sessions belong to Phase 4G-2.
- **Unquantized Decimal Division ULP (`average_percentage_range_series`):** Running prefix subtraction vs trailing-window fresh summation can differ by `<= 1E-24` (`1` ULP at the 28th Decimal digit) before downstream quantization; all quantized outputs match bit-for-bit.
- **Memory Trade-off:** Per-run precomputed `precompute_series()` indicator dictionaries add ~`3.1 MB` temporary heap peak on `5 x 750` bars during active backtest execution (released on return).
- **Deferred Scope Respected:** No historical universe delisting/survivorship modeling (4G-3), no automated point-in-time fundamentals DB pipeline (4G-4), no consolidated dual strategy registry refactor (4G-3), no new legend strategies, and live broker order routing remains permanently disabled.
