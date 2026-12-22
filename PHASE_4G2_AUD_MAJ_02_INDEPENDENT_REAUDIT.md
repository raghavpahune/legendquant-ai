# PHASE 4G-2 — `AUD-MAJ-02` INDEPENDENT RE-AUDIT REPORT

**Mode:** Strictly READ-ONLY Independent Re-Audit (No Application Code, Test, Report, DB, or Git Modifications)  
**Workspace:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`  
**Implementation Report Audited:** [`PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md)  
**Original Finding Source:** [`PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md) (`AUD-MAJ-02`)  
**Active Calendar Version:** `v1` (`cal-v1-initial-unverified-seed`)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  
**Audit Date:** `2026-12-21`  

---

## 1. Executive Verdict: **`PASS`**

`AUD-MAJ-02` is **completely resolved**. `POST /api/v1/backtests/run` ([`backend/app/api/routers/backtests.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py)) can no longer simulate real `NSE`/`BSE` bars without authoritative `ExchangeCalendarPort` validation through [`validate_series_calendar`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py#L135-L225).

All fail-closed checks (`v1` unverified/partial, `UNVERIFIED_WINDOW`, unverified horizons, missing calendar, wrong `version_seq`, invalid/conflicting exchanges, non-trading holidays/weekends, out-of-session intraday timestamps) reject cleanly with `simulate()` invoked **`0` times**; valid real-exchange series crossing verified holidays (`2024-01-26`) and `LQDEMO@SAMPLE` baseline fixtures pass deterministically (`data_issues == []`); `BacktestRunResponse` is byte-for-byte compatible; standalone `simulate()` callers remain unchanged; and all **`68` focused** + **`217` full backend tests** pass independently with `0` skips and `0` failures.

---

## 2. Independent Verification of Original Bypass (`§2`)

Fresh HTTP and helper probes run on disposable Alembic-upgraded SQLite DBs (`0007_phase4g2_calendar_registry`, runtime `data/legendquant.db` untouched) with `unittest.mock.patch(..., wraps=simulate)` proving `simulate()` call count:

| Original Bypass / Failure Mode | Independently Observed Result | `simulate()` Calls | Status |
| :--- | :--- | :--- | :--- |
| NSE `1d` bars under active `v1` (`unverified`) | `HTTP 422`, `error_code='calendar_coverage_incomplete'`, `"Exchange NSE coverage for 2024 is 'unverified', not 'complete'..."` | `0` | **PASS (FIXED)** |
| NSE `5m` bars under active `v1` (`unverified`) | `HTTP 422`, `error_code='calendar_coverage_incomplete'` | `0` | **PASS (FIXED)** |
| BSE `1d` bars under active `v1` (`partial` + `BOM` alias) | `HTTP 422`, `error_code='calendar_coverage_incomplete'` (`BSE partial`) | `0` | **PASS (FIXED)** |
| Missing active calendar (unseeded registry DB) | `HTTP 503`, `error_code='calendar_no_active_version'` | `0` | **PASS (FIXED)** |
| Incompatible exchange (`SAMPLE`/real conflict & unsupported `NASDAQ`) | `HTTP 400` (`synthetic_calendar_isolation_violation` / `ValueError`) | `0` | **PASS (FIXED)** |
| Wrong calendar `version_seq=999` (`execute_validated_backtest`) | Raises `RegistryNoActiveVersionError` (`error_code='calendar_version_not_found'`; HTTP `404` mapping verified) | `0` | **PASS (FIXED)** |
| Non-trading-session bars (`2024-01-26` holiday, `2024-01-27` Saturday under verified `2024` calendar) | `HTTP 400`, `"Series failed exchange session validation (NSE, 1d): non_trading_session:..."` | `0` | **PASS (FIXED)** |
| Out-of-session intraday `5m` bars (`09:02 IST` pre-open, `15:31 IST` post-close, `16:00 IST` after-hours under verified `2024` calendar) | `HTTP 400`, `"Series failed exchange session validation (NSE, 5m): out_of_session_intraday:..."` | `0` | **PASS (FIXED)** |

---

## 3. Endpoint Flow Inspection & Adversarial Probe Results (`§3` & `§4`)

Inspected `execute_validated_backtest`, `_validate_instrument_classification`, `_validate_bar_exchange_identity`, `run_backtest` ([`backtests.py:L48-L252`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py#L48-L252)), [`validate_series_calendar`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py#L135-L225), and [`app/main.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/main.py#L140-L285). Executed fresh adversarial probes across Groups A–D:

### Group A — Instrument Classification
- **`SAMPLE` on `NSE` (`is_sample=1, exchange='NSE'`) / Real on `SAMPLE` (`is_sample=0, exchange='SAMPLE'`):** `HTTP 400`, `error_code='synthetic_calendar_isolation_violation'`.
- **Conflicting `provenance='synthetic_sample'` on `NSE` (`is_sample=0`):** `HTTP 400`, `error_code='synthetic_calendar_isolation_violation'`.
- **Unsupported exchange (`NASDAQ`) / Missing unknown instrument:** `HTTP 400` (`ValueError`) / `HTTP 404` (`LookupError`).
- **Exchange alias (`exchange='BOM'`):** Normalizes to `BSE`; fails closed under `v1` (`422`), succeeds under verified `2024` `BSE` calendar (`HTTP 200`).

### Group B — Bar Identity, Structure & Content
- **Empty DB candles / empty `[]` injected series / empty `SAMPLE`:** Raises `ValueError` (`HTTP 400`, `"No candles stored..."`).
- **Mixed exchanges (`NSE+BSE` or `NSE+SAMPLE`) or wrong bar exchange (`BSE` bar on `NSE` inst):** Caught by `_validate_bar_exchange_identity` before `validate_series_calendar` -> `ValueError` (`HTTP 400`) or `SyntheticCalendarIsolationError` (`HTTP 400`, `synthetic_calendar_isolation_violation`).
- **Mixed symbols (`['REL', 'TCS']`), duplicate timestamps, unsorted bars, `high < low` (`Bar` injected), `quality_status='corrupt'` (DB `Candle`):** All preserved via `cal_issues` into `simulate(..., extra_data_issues=cal_issues)` -> `data_issues` non-empty, `entry_order_count == 0`, zero trades executed. (Note: DB `CHECK` constraint `ck_candles_high_ge_low` already blocks invalid OHLC insertion into `candles`.)
- **Naive timestamp (`"2024-01-24 09:15:00"` injected):** Rejected cleanly with `ValueError("timestamp must include timezone offset: '2024-01-24 09:15:00'")` (`HTTP 400`) during timestamp parsing before calendar/simulation execution.
- **Boundary Note (Low / Non-Blocking):** `_validate_bar_exchange_identity` validates `bar.exchange == expected_exchange`; in production `resolve_candles_as_bars` queries `WHERE Candle.instrument_id == inst.id` and populates `symbol=instrument.symbol`, so bar symbol identity holds by construction unless `resolve_candles_as_bars` itself is mocked with a mismatched uniform single symbol. Also `BacktestRunRequest` exposes no `start_date`/`end_date` range filter (runs over full persisted timeframe history per existing API design).

### Group C & D — Calendar Semantics & Simulation-Boundary Proofs
- **`spy_sim.call_count == 0`** verified across all `7` pre-simulation rejections (`v1` NSE `1d`/`5m`, `v1` BSE/BOM partial, provenance conflict, empty series, unknown instrument) AND all `4` verified-calendar session rejections (`09:02 IST` pre-open, `15:31 IST` post-close, `2024-01-26` holiday, `2024-01-27` Saturday).
- **`spy_sim.call_count == 4`** verified across `4` valid runs (`NSE 1d` skipping `2024-01-26` holiday -> `HTTP 200`, `bars=12`, `data_issues=[]`, `entry_order_count=1`; `NSE 5m` at exact `09:15` & `15:30 IST` boundaries -> `HTTP 200`, `data_issues=[]`; `BOM` BSE `1d` -> `HTTP 200`; `LQDEMO@SAMPLE` -> `HTTP 200`, `bars=26`, `trades=1`).
- **`extra_data_issues` preservation:** Verified missing trading session `2024-01-25` under verified `2024` calendar is preserved in `data_issues` and halts entries.
- **No swallowed bugs:** `patch("app.api.routers.backtests.validate_series_calendar", side_effect=RuntimeError("unexpected internal bug"))` with `raise_server_exceptions=False` returned **`HTTP 500`** (`{'detail': 'Internal server error.'}`), NOT `400`.

---

## 4. Simulator Compatibility & Caller Verification (`§5`)

Inspected the complete diff of [`backend/app/execution/paper/simulator.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py) (`+12 / -1` lines):
- `inspect.signature(simulate)` verified: `check_missing_sessions=True`, `extra_data_issues=None`, `holidays=None` — **zero mutable default arguments**.
- **Diff against `HEAD` verified:** Touches **only** `simulate()` parameters (`+2`) and `issues = series_issues(..., check_missing_sessions=check_missing_sessions)` + deduplicated `extra_data_issues` merge (`+10/-1`). Zero changes to financial arithmetic, `DEMO_V1` fees/slippage, risk limits, position sizing, `_attempt_close`, or accounting.
- **Production callers checked (`3` call sites in repo):**
  1. `backtests.py:L166` (passes `check_missing_sessions=False, extra_data_issues=cal_issues`).
  2. `services/paper_workflow.py:L185` (uses existing defaults `check_missing_sessions=True`, `holidays=holidays`; unaffected, verified via `test_api_workflow.py` & `test_calendar_consumer_integration.py`).
  3. Direct unit tests in `test_paper_simulator.py` (`18` calls; existing tests retain exact defaults and determinism — `LQDEMO@SAMPLE` produces `ending_cash=Decimal("989260.67")`, `len(trades)==1`).

---

## 5. API Compatibility & Security (`§6`)

- **Pydantic Request/Response Contracts Unchanged:**
  - `BacktestRunRequest` fields (`10`): `['instrument_id', 'timeframe', 'initial_cash', 'risk_fraction', 'stop_fraction', 'max_daily_loss_fraction', 'max_drawdown_fraction', 'volume_participation', 'target_fraction', 'adjustment_mode']`.
  - `BacktestRunResponse` fields (`24`): `['strategy_code', 'source_label', 'bars_evaluated', 'ending_cash', 'available_cash', 'total_equity', 'peak_equity', 'realized_pnl', 'unrealized_pnl', 'open_quantity', 'open_position_count', 'entry_order_count', 'exit_order_count', 'rejected_order_count', 'expired_order_count', 'partial_order_count', 'total_fees', 'total_slippage', 'data_issues', 'adjustment_mode', 'warnings', 'trades', 'orders', 'risk_events']`.
  - `git diff HEAD -- backend/app/api/schemas.py` confirmed zero diff lines containing `BacktestRun` (`SCHEMAS_DIFF_TOUCHES_BACKTEST=[]`). Frontend contract (`frontend/src/api/client.ts`, `frontend/src/types.ts`, `frontend/src/pages/BacktestingPage.tsx`) unaffected.
- **Security Controls Verified Live:**
  - Unauthenticated `POST /api/v1/backtests/run` -> `HTTP 401`; wrong Bearer token -> `HTTP 401`.
  - `SecurityAndRateLimitMiddleware` rate limiting verified on `POST /api/v1/backtests/run` (`rate_limit_per_minute=2`: `r1=200`, `r2=200`, `r3=429`).
  - Redacted DB error handling verified (`"sqlite"` absent from `503 calendar_registry_unavailable` body).

---

## 6. Independent Test Execution & Initial Log Investigation (`§7`)

### Independent Post-Implementation Test Runs
1. **Eight Focused Modules** (`test_paper_simulator.py`, `test_calendar_api.py`, `test_calendar_consumer_integration.py`, `test_api_workflow.py`, `test_api_security.py`, `test_calendar_domain.py`, `test_calendar_registry.py`, `test_market_data_providers.py`):
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests\test_paper_simulator.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_api.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_consumer_integration.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_api_workflow.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_api_security.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_domain.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_registry.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_market_data_providers.py -v`
   - Exit Code: `0` | Result: **`68 passed, 1 warning in 19.23s`** (`0` failed, `0` skipped).
2. **Full Backend Regression Suite (33 modules):**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests -ra`
   - Exit Code: `0` | Result: **`217 passed, 1 warning in 62.52s (0:01:02)`** (`0` failed, `0` skipped).
- **Warning:** Pre-existing upstream `StarletteDeprecationWarning` (`fastapi/testclient.py:1`).

### Investigation of Initial Focused-Suite Exit-Code-1 Runs (Implementation Logs `6963`, `6969`, `6975`)
Inspected step output files (`steps/6963/output.txt`, `steps/6969/output.txt`, `steps/6975/output.txt`). All `3` failures occurred **solely inside the newly authored test `test_aud_maj_02_backtests_run_enforces_calendar_validation_and_sample_isolation` (`test_calendar_api.py`)**, while `33/34` existing/other tests passed every time:
1. **`task-6963` (`33 passed, 1 failed`, `23.91s`):** `sqlalchemy.exc.IntegrityError: (sqlite3.IntegrityError) NOT NULL constraint failed: instruments.name` — test constructed `Instrument(...)` directly without non-null `name`. Resolved by supplying `name="Fake Sample"`, `name="Fake Real"`, `name="Apple Inc"`.
2. **`task-6969` (`33 passed, 1 failed`, `23.02s`):** `AssertionError: assert 0 == 1` on `r_valid_1d.json()["entry_order_count"]` at `L841` — test helper `_seed_candles` inserted flat `volume=50_000` (so `bullish_cross(window)` volume breakout never fired) and next-bar `open=110.50 > 110.00`. Resolved by seeding `10_000` warmup / `100_000` signal volume and `109.50` next open.
3. **`task-6975` (`33 passed, 1 failed`, `21.52s`):** `sqlalchemy.exc.IntegrityError: Table calendar_registry_state: DELETE forbidden` at `L910` — test attempted raw SQL `DELETE FROM calendar_registry_state` on an Alembic-upgraded DB protected by immutability triggers. Resolved by creating an isolated unseeded DB via `_client_for_url(..., auto_create_schema=True)` matching existing `test_empty_registry_and_unavailable_db_and_redaction_safety`, preserving full missing-active-version (`503`) and unavailable-registry (`503`) assertions.

**Confirmed:** Zero existing or new tests were skipped, deleted, or weakened to obtain the green `68/68` and `217/217` runs (`task-6984` & `task-7026`).

---

## 7. Data & Trading Safety Verification (`§8`)

- **`live_order_routing_enabled()`:** `False`; zero broker execution/routing code or credentials added.
- **Runtime DB SHA-256 (`data/legendquant.db`):** `1,388,544` B — `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432` (exact match).
- **SQLite Checks:** `PRAGMA integrity_check=[('ok',)]`, `PRAGMA foreign_key_check=[]`, `alembic_version=[('0007_phase4g2_calendar_registry',)]`, `calendar_registry_state=[(1, 1, 'alembic_0007_seed')]`, `v1–v10` intact.
- **Runtime Market Data Isolation:** Only `(id='428f7c91-686c-4f09-9e60-a255e57d8e4f', symbol='LQDEMO', exchange='SAMPLE', is_sample=1, provenance='synthetic_sample')` and `26` `SAMPLE` candles persisted; zero `NSE`/`BSE` runtime records.
- **Frozen CSV SHA-256 (`data/sample/lqdemo_daily.csv`):** `2,227` B — `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (exact match).

---

## 8. Git & Workspace Preservation Reconciliation (`§9`)

- **Branch & HEAD:** `master @ 1be69cb2cfe2f27311a18389514757b1bb90aa92`, `origin -> https://github.com/raghavpahune/legendquant-ai.git`, `STASHES=''` (unchanged).
- **Modified Tracked Files (`33` before == `33` after; `MOD_MISMATCHES=[]`):**
  - Pre-existing `30` modified files preserved byte-for-byte throughout audit.
  - Strictly `AUD-MAJ-02` modified tracked files verified unchanged throughout audit:
    - `backend/app/api/routers/backtests.py`: `9,626` B (`9f49751ce060c9a1f6ae2a423838e8ada4b5de0650b2bd6f063572fca7d5e774`)
    - `backend/app/execution/paper/simulator.py`: `24,915` B (`1f25a41629451ff3ab29ab80063295cb42edcf55ef8eddb987f82d8b7df067d8`)
    - `backend/tests/test_paper_simulator.py`: `18,429` B (`f969da31213d6dadf4db9ab37db61c981bbe11ed52148e337e75b122f7ef61db`)
- **Untracked & Ignored Files (`PREEXISTING_UNT_MISMATCHES=[]`):**
  - All `50` pre-audit untracked files (including `backend/tests/test_calendar_api.py` at `43,005` B / SHA-256 `c85799e684ed0c417206a763d641995267e4f843a8350ae2c39203434bb3b2ab`, and [`PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md) at `12,385` B / SHA-256 `e1fdcaa208e9f62ed0840e7c2c1a2a0491eceaab6f105ee2d76e9bcd19f16493`) preserved identically.
  - Post-audit adds **only** this report (`50 -> 51` untracked); `27` top-level ignored entries intact.

---

## 9. Maintainability Review (`§10`)

- **Helper Separation & Coupling:** `execute_validated_backtest` cleanly delegates authoritative calendar/session checks to [`validate_series_calendar`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py#L135-L225) rather than reimplementing calendar rules inside the HTTP router. Helper decomposition (`_validate_instrument_classification`, `_validate_bar_exchange_identity`, `execute_validated_backtest`) is focused, concise (`+126/-7`), and introduces no hidden global coupling.
- **No Unnecessary Duplication:** Does not duplicate `resolve_exchange_calendar` / `validate_series_calendar`; `_validate_bar_exchange_identity` cleanly enforces uniform bar-to-instrument exchange parity (while [`_resolve_universe_bars`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/research.py#L140-L160) already sets the repo precedent for `non_trading_session:`/`out_of_session_intraday:` `ValueError` rejection).
- **Simulator Parameters & Exception Hygiene:** `check_missing_sessions=True` and `extra_data_issues=None` are the minimal safe interface. Only narrow `ValueError` wrappers exist around `normalize_exchange_code`; no broad `except Exception` catches exist.
- **Advisory Minor Cleanups (Non-Blocking):** Moving `execute_validated_backtest` / `_validate_instrument_classification` to `services/` if reused by another HTTP router, and optionally asserting `bar.symbol == inst.symbol` on resolved bar series in `_validate_bar_exchange_identity`, would eliminate even mock-injected symbol mismatch risk.

---

## 10. Remaining Risks & Recommended Next Action

- **Remaining Open Items (Expected / Out of `AUD-MAJ-02` Scope):** `AUD-MAJ-03` (`schemas.py` / research `POST` calendar provenance & candidate version pinning), `MOD-4KA-01..04`, and optional minor caller hardening in `paper_execution._validate_trading_session_for_order_or_fill`.
- **Recommended Next Action:** Mark **`AUD-MAJ-02` CLOSED (`PASS`)** and proceed to **`AUD-MAJ-03`** scope/implementation (or optionally create an intermediate local Git commit checkpoint for `AUD-MAJ-01` + `AUD-MAJ-02` before modifying `schemas.py` and `research.py` for `AUD-MAJ-03`).
