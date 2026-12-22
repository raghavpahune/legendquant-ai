# PHASE 4G-2 — `AUD-MAJ-02` REMEDIATION REPORT

**Status:** `READY FOR INDEPENDENT RE-AUDIT`  
**Workspace:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline / Current HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Authorizing Scope Review:** [`PHASE_4G2_AUD_MAJ_02_SCOPE_REVIEW.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_SCOPE_REVIEW.md)  
**Original Finding Source:** [`PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md) (`AUD-MAJ-02`)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  

---

## 1. Exact Root Cause

1. `POST /api/v1/backtests/run` ([`backend/app/api/routers/backtests.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py)) loaded persisted `Candle` rows via `resolve_candles_as_bars(...)` and ran `adjust_bars_for_corporate_actions(...)`, then invoked [`simulate(...)`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py) **without validating instrument `is_sample`/exchange consistency or calling `validate_series_calendar(...)` (`ExchangeCalendarPort`)**. As a result, real unverified `NSE`/`BSE` daily and intraday bars (including weekend/after-hours `5m` bars and closed holidays) executed with `HTTP 200 OK` under active Registry `v1`.
2. Inside [`simulate(...)`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py), `series_issues(bars, holidays=holidays)` unconditionally invoked `missing_weekdays(times, holidays=holidays)`. Without holiday-list wiring, any verified exchange holiday (such as `2024-01-26` Republic Day) was falsely flagged as `"missing trading sessions: 2024-01-26"` even when a verified `ExchangeCalendarPort` approved the series.

---

## 2. Files Changed & Attribution

Only the four authorized backend code and test files plus this report were touched (`schemas.py`, `frontend/`, `calendar.py`, `services/`, `data/legendquant.db`, and `data/sample/lqdemo_daily.csv` remain completely unmodified):

| File | Pre-Edit Size / Lines / SHA-256 | Post-Edit Size / Lines / SHA-256 | Diff Summary |
| :--- | :--- | :--- | :--- |
| [`backend/app/api/routers/backtests.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py) | `4,953` B / `133` lines<br>`19859a5e5b071ec103b3a10fc813d4582fb4f78165b350b6a54f9fa5eca74a6a` | `9,626` B / `252` lines<br>`9f49751ce060c9a1f6ae2a423838e8ada4b5de0650b2bd6f063572fca7d5e774` | `+126 / -7` |
| [`backend/app/execution/paper/simulator.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py) | `24,525` B / `576` lines<br>`d0156fa8302a60cb469baa723285c9b978d0905d7ec6b87fbebcb937eb638b8d` | `24,915` B / `587` lines<br>`1f25a41629451ff3ab29ab80063295cb42edcf55ef8eddb987f82d8b7df067d8` | `+12 / -1` |
| [`backend/tests/test_calendar_api.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_api.py) | `26,692` B / `644` lines<br>`306cfb5497345e0e7fc2af5ebcda7c19f991e4c49c959475815705ab6e3ce16b` | `43,005` B / `958` lines<br>`c85799e684ed0c417206a763d641995267e4f843a8350ae2c39203434bb3b2ab` | `+314 / -0` |
| [`backend/tests/test_paper_simulator.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_paper_simulator.py) | `15,177` B / `329` lines<br>`08dd6794a98fbaafe2ebfec4985619e424183f0fa2a05fea17327a76bc0f0907` | `18,429` B / `394` lines<br>`f969da31213d6dadf4db9ab37db61c981bbe11ed52148e337e75b122f7ef61db` | `+65 / -0` |
| [`PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_02_REMEDIATION_REPORT.md) | — | Created | Scope deliverable report |

---

## 3. Before / After Endpoint Behavior (`POST /api/v1/backtests/run`)

| Scenario | Before Remediation | After Remediation |
| :--- | :--- | :--- |
| Real `NSE` `1d` / `5m` under active `v1` (`unverified`) | Returned `HTTP 200 OK`, `data_issues=[]` | Fails closed before `simulate()` -> `HTTP 422` (`calendar_coverage_incomplete`, `exchange='NSE'`, `coverage_status='unverified'`) |
| Real `BSE` `1d` under active `v1` (`partial` / `2024-11-01`) | Returned `HTTP 200 OK` | Fails closed -> `HTTP 422` (`calendar_coverage_incomplete` / `session_window_unverified`) |
| `SAMPLE` / real classification mismatch (`is_sample=1` on `NSE`, `is_sample=0` on `SAMPLE`, or provenance conflict) | Ran simulation without isolation check | Rejected before simulation -> `HTTP 400` (`synthetic_calendar_isolation_violation`) |
| Empty calendar registry (no active version) on real `NSE` | Returned `HTTP 200 OK` | Fails closed -> `HTTP 503` (`calendar_no_active_version`) |
| Unavailable calendar registry DB table | Returned `HTTP 200 OK` | Fails closed -> `HTTP 503` (`calendar_registry_unavailable`, redacted) |
| Unsupported exchange (e.g., `NASDAQ`) or non-`1d` request on `LQDEMO@SAMPLE` | Unchecked / simulated `1d` bars under `5m` | Rejected -> `HTTP 400` (`ValueError`) |
| Real `NSE` bars under verified complete `2024` calendar skipping `2024-01-26` holiday | False `missing trading sessions: 2024-01-26` in `simulate()` | Validates cleanly against `ExchangeCalendarPort` -> `HTTP 200 OK`, `data_issues=[]`, trades execute deterministically |
| Verified `2024` `NSE` with `CLOSED_HOLIDAY` (`1d`) or `16:00 IST` (`5m`) bar | Executed silently with `HTTP 200 OK` | Rejected before simulation -> `HTTP 400` (`non_trading_session:` / `out_of_session_intraday:`) |
| Verified `2024` `NSE` missing trading day (`2024-01-25`) | Used static weekday fallback | Preserved via `extra_data_issues=['missing trading sessions: 2024-01-25']`, sets `data_ok=False` |
| `LQDEMO@SAMPLE` default (`{}`) and by `instrument_id` under `v1` | `HTTP 200 OK`, `26` bars, `1` trade | Validated via `SyntheticSampleCalendarAdapter` -> `HTTP 200 OK`, `26` bars, `1` trade (`BacktestRunResponse` keys unchanged) |

---

## 4. Calendar-Validation Integration, Simulator Compatibility & Error Mapping

1. **Authoritative Calendar Integration ([`backtests.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py)):**
   - Added `_validate_instrument_classification`, `_validate_bar_exchange_identity`, and `execute_validated_backtest(...)` called by `POST /api/v1/backtests/run`.
   - Reuses [`validate_series_calendar`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py#L135-L225) (`resolve_exchange_calendar`, strict `resolve_session(..., require_verified_windows=True)`, `assert_windows_verified()`, `assert_complete_coverage()`, `is_timestamp_in_session()`, and `missing_trading_sessions()` for `timeframe == "1d"`).
   - `BacktestRunResponse` remains completely unchanged per authorization decision #1 (`AUD-MAJ-03` deferred).
2. **Simulator Compatibility ([`simulator.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py)):**
   - Added optional keyword-only parameters `check_missing_sessions: bool = True` and `extra_data_issues: Iterable[str] | None = None` to `simulate(...)` without mutable defaults or changes to financial calculations, sizing, fees, slippage, or order logic.
   - Standalone callers omitting the new parameters preserve identical default `series_issues(bars, holidays=holidays, check_missing_sessions=True)` behavior.
   - Calendar-validated API calls pass `check_missing_sessions=False, extra_data_issues=cal_issues`, preventing naive `missing_weekdays` false positives while retaining all OHLCV/timestamp/duplicate/ordering checks and propagating verified missing-session gaps cleanly.
3. **API Error Mapping ([`main.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/main.py#L140-L200)):**
   - `CalendarDomainError` subclasses propagate uncaught to FastAPI's centralized exception handlers: `422` (`calendar_coverage_incomplete`, `unverified_calendar_horizon`, `session_window_unverified`), `400` (`synthetic_calendar_isolation_violation`, `ValueError` for bad exchanges/`non_trading_session:`/`out_of_session_intraday:`), `404` (`calendar_version_not_found`, missing `Instrument`), `409` (`calendar_concurrency_conflict`), and `503` (`calendar_no_active_version`, redacted `calendar_registry_unavailable`).

---

## 5. Regression Test Coverage & Execution Results

Added comprehensive automated test coverage across all Section 5 A–F requirements:
- [`test_paper_simulator.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_paper_simulator.py): `test_aud_maj_02_simulator_check_missing_sessions_and_extra_issues` (`+65` lines).
- [`test_calendar_api.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_api.py): `test_aud_maj_02_backtests_run_enforces_calendar_validation_and_sample_isolation` (`+314` lines).

### Executed Pytest Verification (Post-Final-Edit)
1. **Focused Simulator, Calendar API, Consumer Integration, Workflow & Security Suites (8 modules):**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests\test_paper_simulator.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_api.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_consumer_integration.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_api_workflow.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_api_security.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_domain.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_registry.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_market_data_providers.py -v`
   - Exit Code: `0`
   - Result: **`68 passed, 1 warning in 40.60s`** (`0` failed, `0` skipped).
2. **Full Backend Suite (All 33 test modules):**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests -ra`
   - Exit Code: `0`
   - Result: **`217 passed, 1 warning in 131.91s (0:02:11)`** (`0` failed, `0` skipped; single warning is upstream `StarletteDeprecationWarning` in `.venv\Lib\site-packages\fastapi\testclient.py:1`).

---

## 6. Safety, Data Integrity & Git State Verification

- **`live_order_routing_enabled()`:** Confirmed `False`; no broker execution or order routing code introduced.
- **Secret / Order-Routing Scan Over `AUD-MAJ-02` Diff Additions:** `[]` in `backtests.py`, `simulator.py`, and `test_paper_simulator.py`; only pre-existing dummy test Bearer string `"step3b-secret-token"` matched `SECRET` in `test_calendar_api.py`.
- **Database Integrity:** `data/legendquant.db` (`1,388,544` B) — SHA-256 `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432` (unchanged); `PRAGMA integrity_check` = `[('ok',)]`; `PRAGMA foreign_key_check` = `[]`; Alembic head = `0007_phase4g2_calendar_registry`; Registry state = `(1, 1, 'alembic_0007_seed')` (`v1` active, `v2–v10` inactive).
- **Frozen CSV Integrity:** `data/sample/lqdemo_daily.csv` (`2,227` B) — SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (unchanged).
- **Git State & Attribution:**
  - Branch `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92`; zero commits, tags, pushes, stashes, resets, or cleanups performed.
  - All `30` pre-existing dirty modified tracked files preserved; newly modified tracked files attributable to `AUD-MAJ-02` are `backend/app/api/routers/backtests.py`, `backend/app/execution/paper/simulator.py`, and `backend/tests/test_paper_simulator.py` (`mod: 30 -> 33`).
  - Pre-existing `49` untracked files preserved (with `backend/tests/test_calendar_api.py` updated for `AUD-MAJ-02` tests), plus this report added (`unt: 49 -> 50`); `27` ignored top-level entries preserved; temporary snapshot `%TEMP%\lq_maj02_pre` cleaned up (`TEMP_CLEANUP_EXISTS=False`).

---

## 7. Remaining Limitations

- `BacktestRunResponse` intentionally does not yet return calendar provenance fields (`calendar_version_seq`, `calendar_version_tag`, `calendar_mode`), and `BacktestRunRequest` does not expose `calendar_version_seq` over HTTP (`AUD-MAJ-03` scope, deferred per authorization decision #1).
- `run_paper_trading_workflow` (`services/paper_workflow.py`) and `paper_execution._validate_trading_session_for_order_or_fill` were outside `AUD-MAJ-02` scope and left unchanged.
- Open remaining Phase 4G-2 backlog items (`AUD-MAJ-03`, `MOD-4KA-01..04`) remain untouched for subsequent authorized steps.

**READY FOR INDEPENDENT RE-AUDIT**
