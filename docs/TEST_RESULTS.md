# Automated Testing & Performance Benchmark Results (`Phase 4G-1B`)

> Executed cleanly on Windows 11 (`Python 3.13.17`, `SQLAlchemy`, `Alembic`, `pytest 9.2.0`, `Node v26.15.1`, `Vite 6.4.6`, `Vitest 5.1.2`, Chrome/Playwright E2E) after all Phase 4G-1B changes. Live trading remains disabled (`live_order_routing_enabled() == False`).

---

## 1. Automated Verification Summary

| Suite / Check | Exact Command | Verified Result | Notes |
| :--- | :--- | :--- | :--- |
| Full Backend Regression | `.\.venv\Scripts\pytest.exe -v` | **149 passed, 0 failed, 0 skipped** (`34.61s`) | Covers all 22 backend test files including `test_daily_risk_persistence.py` (7) & `test_research_optimization.py` (6) |
| TypeScript Check | `cd frontend ; npx.cmd tsc --noEmit` | **Exit 0** (`0` type errors) | Strict TypeScript check |
| Frontend Unit & UI Tests | `cd frontend ; npm.cmd test -- --run` | **15 passed, 0 failed** (`6.44s`) | `client.test.ts` (`7`), `App.test.tsx` (`8`) incl. IST daily risk baseline, utilization & dark/light theme |
| Frontend Production Build | `cd frontend ; npm.cmd run build` | **Exit 0** (`1.74s`, `47 modules`) | Emits `dist/assets/index-Bbhi-ju5.js` |
| TSX Theme Hex Audit | `Select-String -Path frontend\src\*.tsx,... -Pattern '#[0-9a-fA-F]{3,8}'` | **0 matches** | All UI components strictly use CSS theme tokens |
| Real Chrome Browser E2E | `python frontend/e2e/test_browser_workflow.py` | **PASSED** (`22s`) | Auth gate, Dark/Light persistence, Daily Risk Baseline/History, Data Manager, Scanner, Research Engine & paper lifecycle |
| Alembic Migration & SQLite Integrity | `alembic current`, `PRAGMA integrity_check` | **`0006_phase4g1b_daily_risk_sessions (head)`, `integrity: ok`** | Preserved all pre-existing `data/legendquant.db` rows across 20 tables (`19` domain + `alembic_version`) |

---

## 2. Phase 4G-1B Test Coverage Breakdown

### Daily Risk Persistence (`backend/tests/test_daily_risk_persistence.py`, 7 tests)
- `test_first_session_initialization_idempotency_and_duplicate_prevention` — Verifies IST initialization, idempotent re-calls preserve `session_start_equity` / `initialized_at`, and DB unique constraint `uq_drs_account_session_date` rejects duplicate inserts.
- `test_kolkata_boundaries_midnight_transition_and_non_trading_days` — Verifies `18:29:59 UTC` (`23:59:59 IST`) vs `18:30:00 UTC` (`00:00:00 IST`), naive timestamp fail-closed rejection, Saturday/weekend (`2026-12-19`) and NSE holiday (`2026-01-26` Republic Day) `is_trading_day=0` tracking.
- `test_realized_loss_costs_midnight_reset_and_backend_restart_persistence` — Exercises realized loss + transaction fees breaching `daily_loss_limit` on Day 1, rejection of new entries across DB engine restart, midnight baseline reset to ending equity on Day 2 IST, and re-approval while preserving Day 1 history.
- `test_carried_forward_positions_unrealized_pnl_and_split_continuity` — Verifies opening `DailyRiskPositionBaseline` from prior-session EOD candle close, intraday unrealized P&L, partial exit daily P&L vs daily baseline, and Day 3 `2:1` split continuity without phantom split loss.
- `test_hwm_drawdown_persists_across_midnight_and_multi_account_isolation` — Verifies `12.50%` HWM drawdown (`₹12L -> ₹10.5L`) remains enforced (`max_drawdown_breached`) across midnight even after daily loss resets, while isolated Account B and demo resets remain unaffected and `AuditLog` stays intact.
- `test_missing_or_corrupted_baseline_fails_safely_and_transaction_rolls_back` — Verifies `initialize_if_missing=False` raises `LookupError`, `strict_baseline=True` records rejected `RiskDecision` without inventing defaults, and execution error triggers clean rollback leaving `DailyRiskSession` unmutated.
- `test_daily_risk_api_endpoints_auth_session_and_history` — Exercises fail-closed 401 auth and authenticated `GET /api/v1/risk/session/{account_id}` and `/sessions/{account_id}`.

### Research Optimization & Equivalence (`backend/tests/test_research_optimization.py`, 6 tests)
- `test_standalone_research_package_import_has_no_circular_dependency` — Verifies fresh subprocess `import app.research` without prior `app.services` import succeeds cleanly (`7` categories).
- `test_incremental_series_indicators_match_scalar_prefix_bar_for_bar` — Compares O(N) `*_series` outputs against prefix-sliced scalar functions for every `t in range(320)` across SMA(20), Rolling High/Low(25), Highest/Lowest Prior(15), RSI Wilder(14), ATR(14), Bollinger Z-score(20) incl. prime-period constant zero-variance check, Relative Volume(20), Weighted RS(252), APR(10) (`<= 1E-24` ULP tolerance on unquantized 28-digit division), and Mansfield RS(60).
- `test_mansfield_rs_series_day_fallback_with_mixed_hhmm_offsets` — Verifies exact parity on day-fallback timestamp alignment (`09:15 IST` asset vs `15:30 IST` benchmark).
- `test_backtest_optimized_precompute_matches_scalar_fallback_across_all_strategies` — Verifies exact trade, cash, metric, and equity-curve identity across all 7 strategies (`minervini`, `weinstein`, `oneil` with PIT fundamentals, `quant_momentum`, `quant_mean_reversion`, `quant_multifactor`, `sample_sma_volume`) with `precompute_series` enabled vs forced disabled (`[]`).
- `test_causal_prefix_view_corporate_actions_walkforward_and_no_lookahead` — Tests `_CausalBarPrefixView` bounds, future-bar mutation invariance, `2:1` split adjustment determinism, walk-forward embargo, and multi-strategy comparison.
- `test_multi_symbol_scaling_executes_within_linear_budget` — Confirms 6 symbols x 450 bars backtest finishes well inside linear budget.

---

## 3. Reproducible Benchmark Results (`scripts/benchmark_research.py`)

**Environment:** Python `3.13.17`, Windows 11 (`Intel64 Family 6 Model 183 Stepping 1`), deterministic synthetic OHLCV (`10` symbols x `750` daily bars = `7,500` symbol-bars + aligned `NIFTY50` benchmark, unskewed wall-clock timing without active `tracemalloc` overhead during latency measurement).

| Workload | Baseline (`49cbd31`) | Optimized (`Phase 4G-1B`) | Speedup / Change | Equivalence Check |
| :--- | ---: | ---: | ---: | :--- |
| Prefix indicator loop (`750` bars) | `3,363.64 ms` | `1,123.31 ms` | **-66.6%** (`3.0x` faster) | Exact final checksum match |
| Backtest `1 symbol x 750 bars` (`quant_multifactor`) | `1,034.01 ms` | `154.87 ms` | **-85.0%** (`6.7x` faster) | Equity `1027034.59`, `7` trades |
| Backtest `5 symbols x 750 bars` (`quant_multifactor`) | `5,160.59 ms` | `525.74 ms` | **-89.8%** (`9.8x` faster) | Equity `1185785.50`, `28` trades |
| Backtest `10 symbols x 750 bars` (`quant_multifactor`) | `10,147.65 ms` | `1,035.48 ms` | **-89.8%** (`9.8x` faster) | Equity `1214651.80`, `30` trades |
| `minervini` (`5 x 750`) | `2,875.88 ms` | `649.18 ms` | **-77.4%** (`4.4x` faster) | Equity `1235869.50`, `30` trades |
| `weinstein` (`5 x 750`) | `13,881.52 ms` | `776.41 ms` | **-94.4%** (`17.9x` faster) | Equity `1000000.00`, `0` trades |
| `quant_momentum` (`5 x 750`) | `5,186.30 ms` | `789.51 ms` | **-84.8%** (`6.6x` faster) | Equity `1469479.07`, `44` trades |
| `quant_mean_reversion` (`5 x 750`) | `5,303.47 ms` | `827.73 ms` | **-84.4%** (`6.4x` faster) | Equity `1456782.89`, `320` trades |
| Walk-forward (`3 x 500`, 3 splits, `embargo=1`) | `3,145.77 ms` | `858.75 ms` | **-72.7%** (`3.7x` faster) | Combined OOS `-1.08%` |
| Strategy comparison (`3 strats x 4 x 600`) | `7,004.21 ms` | `1,138.27 ms` | **-83.7%** (`6.2x` faster) | `28.08 / 25.01 / 14.76` |
| Peak traced memory (`5 x 750` separate pass) | `1.958 MB` | `5.089 MB` | **+3.131 MB** trade-off | Bounded per-run series dicts, released on return |
