# PHASE 4G-2 — `AUD-MAJ-02` SCOPE REVIEW & REMEDIATION PLAN

**Mode:** Strictly READ-ONLY Scope Review & Remediation Planning (No Code/Test/DB/Git Modifications)  
**Workspace:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Prerequisite (`AUD-MAJ-01`):** Closed — Independent Round 3 Re-Audit [`PASS`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_ROUND_3_INDEPENDENT_REAUDIT.md)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  
**Date:** `2026-12-21`

---

## 1. Original Finding & Authoritative Source Reference

- **Finding Identifier:** `AUD-MAJ-02` (`MAJOR`)
- **Primary Definition Source:** [`PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md) (`§2` row 5 `L26`, `§6` `L115–116`, `§7` `L132–142`)
- **Tracking Continuity:** Preserved open in [`PHASE_4G2_STEP_4K_A_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_REPORT.md) (`L222`), [`PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md) (`L32, L202, L225`), [`PHASE_4G2_STEP_4K_A_RESTORATION_REAUDIT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_STEP_4K_A_RESTORATION_REAUDIT.md) (`L13, L138, L149, L161`), and `AUD-MAJ-01` audit reports.
- **Original Evidence Summary:**
  `POST /api/v1/backtests/run` (`run_backtest` in [`backend/app/api/routers/backtests.py:L38-L109`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py#L38-L109)) accepts `instrument_id` for persisted real `NSE`/`BSE` instruments, loads bars via `resolve_candles_as_bars(...)` and `adjust_bars_for_corporate_actions(...)`, and immediately executes [`simulate(bars, ...)`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py#L160-L191) **without calling `resolve_exchange_calendar` or `validate_series_calendar`**. `simulate()` validates timestamps solely with `series_issues(bars, holidays=holidays)` -> `missing_weekdays(times, holidays=None)` ([`quality.py:L114-L128, L167-L170`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/quality.py#L114-L128)).

---

## 2. Current Reproducibility Verification (Read-Only Probe Results)

Independently reproduced on a disposable SQLite database upgraded via Alembic to `0007_phase4g2_calendar_registry` (`v1` active: `NSE unverified`, `BSE partial`; production `data/legendquant.db` untouched):

| Probe | Action / Input | Observed Output | Interpretation |
| :--- | :--- | :--- | :--- |
| **`PROBE_A`** | `validate_series_calendar(s, nse_2026_bars, exchange="NSE", timeframe="1d")` | **`CalendarCoverageError(code='calendar_coverage_incomplete')`** (`Exchange NSE coverage for 2026 is 'unverified', not 'complete'`) | Expected fail-closed behavior |
| **`PROBE_B`** | `POST /api/v1/backtests/run` with `{"instrument_id": nse_inst_id, "timeframe": "1d"}` (4 real NSE June 2026 candles) | **`HTTP 200 OK`**, `source='RELIANCE@NSE (historical_csv, split_bonus)'`, `bars=4`, `data_issues=[]` | **`AUD-MAJ-02` REPRODUCED** (completely bypasses `ExchangeCalendarPort`) |
| **`PROBE_C`** | `POST /api/v1/backtests/run` with `{"instrument_id": nse_5m_id, "timeframe": "5m"}` (Saturday `2026-06-06 23:00 IST` off-hours NSE bar) | **`HTTP 200 OK`**, `source='TCS@NSE (broker_kite, split_bonus)'`, `bars=1`, `data_issues=[]` | **`AUD-MAJ-02` REPRODUCED** (accepts weekend/after-hours `5m` bars silently) |
| **`PROBE_D`** | `validate_series_calendar(s, load_sample_bars(...), exchange="SAMPLE", timeframe="1d")` | `binding=('synthetic-sample-v1', 'synthetic_sample')`, `issues=[]`, `missing=[]` | `LQDEMO@SAMPLE` passes strict calendar validation cleanly |
| **`PROBE_E`** | `simulate(holiday_bars)` vs `simulate(holiday_bars, holidays={date(2024, 1, 26)})` on valid `2024-01-15..2024-02-02` NSE bars skipping Republic Day `2024-01-26` | No `holidays` arg -> `data_issues=['missing trading sessions: 2024-01-26']`; with `{2024-01-26}` -> `data_issues=[]` | **Sibling defect in `simulate()`:** naive `missing_weekdays(..., holidays=None)` falsely flags verified exchange holidays as missing sessions (`data_ok=False`) |
| **`PROBE_F`** | `POST /api/v1/backtests/run` with `{}` (`LQDEMO@SAMPLE`) under `v1` | `HTTP 200 OK`, `bars=26`, `trades=1` | Existing baseline sample test expectation verified |

---

## 3. Exact Affected Components & Callers

### Directly Affected Implementation Files
1. [`backend/app/api/routers/backtests.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/routers/backtests.py) (`4,953` B, `133` lines, SHA-256 `19859a5e5b071ec103b3a10fc813d4582fb4f78165b350b6a54f9fa5eca74a6a`):
   - `run_backtest` (`L38–109`): bypasses `resolve_exchange_calendar` / `validate_series_calendar`, lacks `inst.is_sample` vs `inst.exchange` isolation check, and calls `simulate(bars, ...)` without passing calendar validation context.
   - Note: `run_sample_paper_workflow` (`POST /api/v1/paper-trading/run-sample`, `L112–133`) delegates to `run_paper_trading_workflow` ([`paper_workflow.py:L110–195`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/paper_workflow.py#L110-L195)), which already invokes `ingest_bars` (`validate_series_calendar`) and `resolve_exchange_calendar`.
2. [`backend/app/execution/paper/simulator.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/execution/paper/simulator.py) (`24,525` B, `576` lines, SHA-256 `d0156fa8302a60cb469baa723285c9b978d0905d7ec6b87fbebcb937eb638b8d`):
   - `simulate` (`L160–191`): calls `series_issues(bars, holidays=holidays)` unconditionally with `check_missing_sessions=True` (`L186`). Even if `run_backtest` runs `validate_series_calendar` beforehand, a subsequent `simulate(bars)` call with `holidays=None` would fall back to `missing_weekdays` and falsely reject verified exchange holidays (`PROBE_E`), even though [`series_issues`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/quality.py#L135-L181) already accepts `check_missing_sessions: bool = True`.

### Existing Dependencies & Reused Components (No Changes Required)
- [`backend/app/services/market_data.py:validate_series_calendar`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py#L135-L225): already resolves pinned active `ExchangeCalendarPort` via `resolve_exchange_calendar`, checks `resolve_session(..., require_verified_windows=True)` + `assert_windows_verified()` + `assert_complete_coverage()`, verifies intraday timestamps via `is_timestamp_in_session(...)`, and checks `1d` gaps via `missing_trading_sessions(...)`.
- [`backend/app/main.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/main.py#L140-L200): global FastAPI exception handlers already map `CalendarCoverageError` / `SessionWindowUnverifiedError` / `UnverifiedCalendarHorizonError` -> `422`, `SyntheticCalendarIsolationError` -> `400`, `RegistryNoActiveVersionError` (`calendar_version_not_found`) -> `404` or `503`, `RegistryUnavailableError` -> `503`, and `ValueError` -> `400`.
- **No frontend break required:** [`BacktestingPage.tsx`](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/pages/BacktestingPage.tsx) and [`client.ts:L425-L438`](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/api/client.ts#L425-L438) invoke `/api/v1/backtests/run` for both `LQDEMO@SAMPLE` and listed instruments and render error messages cleanly when FastAPI returns non-200 HTTP errors.

### All Existing Repository Callers Checked
- `simulate(` callers: `backtests.py:L76`, `services/paper_workflow.py:L185`, `tests/test_paper_simulator.py` (18 calls).
- `/api/v1/backtests/run` callers: `frontend/src/api/client.ts:L434`, `tests/test_api_security.py:L51`, `tests/test_api_workflow.py:L168` (`json={}` -> expects `200`, `26` bars, `1` trade), `tests/test_calendar_api.py:L427` (`json={}` under `v1` -> expects `200`, `26` bars).

---

## 4. Severity, Risks & Compatibility Constraints

- **Severity:** `MAJOR` — HTTP `/api/v1/backtests/run` is currently an unguarded hole in Phase 4G-2's exchange-calendar fail-closed boundary, allowing unverified NSE/BSE data, unverified horizons (`2026+`), closed holidays, and off-hours `5m` bars to produce apparently valid backtest outputs with zero calendar errors or warnings.
- **Safety, Data-Integrity & Backward-Compatibility Risks:**
  1. **Sample Baseline Preservation:** `POST /api/v1/backtests/run` with `instrument_id=None` (`{}`) must continue working on unverified active `v1` (`test_api_workflow.py:L168`, `test_calendar_api.py:L427` -> `200 OK`, `bars_evaluated=26`, `len(trades)==1`).
  2. **Simulator Standalone Compatibility:** Unit tests calling `simulate(bars)` directly without a DB session must preserve default `check_missing_sessions=True` behavior.
  3. **Verified Holiday False Failure Hazard:** Calling `simulate(bars)` *after* `validate_series_calendar` without disabling naive `missing_weekdays` (or supplying calendar closed dates) causes legitimate exchange holidays to populate `sim.data_issues` and halt simulated entries (`PROBE_E`).
  4. **Scope Contamination With `AUD-MAJ-03`:** `AUD-MAJ-03` separately covers `calendar_version_seq` request pinning and response provenance across research schemas (`schemas.py` / `research.py` / `market_data.py`). `AUD-MAJ-02` should NOT expand into `AUD-MAJ-03` request-pinning work.
  5. **Sibling Informational Note (Separate Scope):** `paper_workflow.py:L185` (`simulate(..., holidays=holidays)`) and `paper_execution.py:_validate_trading_session_for_order_or_fill` remain untouched in `AUD-MAJ-02` unless explicitly broadened.

---

## 5. Minimal Safe Remediation Proposal

### Recommended Scope (Smallest Complete Fix — 2 Production Files + Optional Defaulted Schema Provenance)

1. **`backend/app/execution/paper/simulator.py` (~6–10 lines):**
   - Add optional keyword-only defaulted parameters to `simulate(...)`:
     - `check_missing_sessions: bool = True`
     - `extra_data_issues: Iterable[str] | None = None`
   - Pass `check_missing_sessions=check_missing_sessions` into `series_issues(bars, holidays=holidays, check_missing_sessions=check_missing_sessions)` and preserve deduplicated `extra_data_issues` at the front/end of `issues` before computing `data_ok = not issues`.
   - Zero impact on any existing caller omitting these arguments.

2. **`backend/app/api/routers/backtests.py` (~20–30 lines):**
   - When `req.instrument_id is not None`:
     - Verify `inst.is_sample` consistency against `normalize_exchange_code(inst.exchange) == "SAMPLE"` (raise `SyntheticCalendarIsolationError` on mismatch).
     - After resolving/adjusting `bars`, run `validate_series_calendar(session, bars, exchange=inst.exchange, timeframe=req.timeframe, check_missing_sessions=(req.timeframe.strip().lower() == "1d"))`.
     - Propagate any `CalendarDomainError` uncaught (`422`/`503`/`404`/`400` via `app.main`).
   - When `req.instrument_id is None` (`LQDEMO@SAMPLE`):
     - Validate `bars` with `validate_series_calendar(session, bars, exchange="SAMPLE", timeframe=bars[0].timeframe, check_missing_sessions=(bars[0].timeframe.strip().lower() == "1d"))`.
   - Shared post-validation handling before `simulate(...)`:
     - Reject any `non_trading_session:` or `out_of_session_intraday:` issue via `ValueError` (`HTTP 400`, matching `backend/app/services/research.py:L156-L159`).
     - Pass `check_missing_sessions=False` and `extra_data_issues=calendar_issues` (any `missing trading sessions:` or structural issues detected by `validate_series_calendar`) into `simulate(...)`.

*(Alternative Option — `SAMPLE`-only restriction: Reject any real `inst.exchange in {"NSE", "BSE"}` on `POST /api/v1/backtests/run` with an error directing callers to `/api/v1/research/backtest`. Not recommended as primary choice because [`BacktestingPage.tsx`](file:///C:/Users/Lenovo/legendquant-ai/frontend/src/pages/BacktestingPage.tsx#L53-L61) exposes the instrument selector expecting simulation once an exchange-year becomes verified in the calendar registry.)*

---

## 6. Dependencies & Unresolved Scope Questions

### Dependency Confirmation on `AUD-MAJ-01`
- **Zero Conflicts:** `AUD-MAJ-01` hardened `is_timestamp_in_session` (`1d`/`1w` + intraday), `resolve_session_range`, `missing_trading_sessions`, and `missing_exchange_sessions`. `validate_series_calendar(...)` relies directly on those exact `ExchangeCalendarPort` methods. Thus closing `AUD-MAJ-01` (`PASS`) directly enables and strengthens `AUD-MAJ-02` with zero interface or behavioral conflicts.

### Two Explicit Design Decisions for Authorization
1. **`BacktestRunResponse` Provenance Fields (`AUD-MAJ-02` vs `AUD-MAJ-03` Boundary):**
   - `PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md:L142` suggested including calendar provenance in `BacktestRunResponse` (`calendar_version_seq`, `calendar_version_tag`, `calendar_mode`), whereas `AUD-MAJ-03` covers HTTP provenance schemas broadly.
   - **Option 1 (Recommended — minimal boundary):** Enforce fail-closed calendar validation in `AUD-MAJ-02` *without* modifying Pydantic schemas (keeping [`schemas.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/api/schemas.py) completely untouched until `AUD-MAJ-03`), OR
   - **Option 2:** Add backward-compatible defaulted fields (`calendar_version_seq: int | None = None`, `calendar_version_tag: str | None = None`, `calendar_mode: str = "legacy_pre_0007"`) to `BacktestRunResponse` right in `AUD-MAJ-02` populated from the resolved `binding`.
2. **Permitting Verified Real Instruments vs `SAMPLE`-Only:**
   - **Option A (Recommended):** Allow real `NSE`/`BSE` instruments on `/api/v1/backtests/run` **only when** `validate_series_calendar` passes against the active verified calendar (fail closed on `v1` now; works once a verified complete calendar is activated).
   - **Option B:** Restrict `/api/v1/backtests/run` strictly to `SAMPLE`.

---

## 7. Test & Acceptance Criteria

For remediation sign-off, the following tests and verification gates must pass without modifying existing runtime data or loosening fail-closed checks:

1. **Unverified `v1` Rejection (HTTP):**
   - `POST /api/v1/backtests/run` with an `NSE` `1d` instrument under active `v1` -> `422`, `error_code == "calendar_coverage_incomplete"`, `exchange == "NSE"`.
   - `POST /api/v1/backtests/run` with a `BSE` (`partial`) `1d` instrument under `v1` -> `422`, `error_code == "calendar_coverage_incomplete"`, `exchange == "BSE"`.
   - `POST /api/v1/backtests/run` with an `NSE` `5m` instrument -> `422` (`calendar_coverage_incomplete`).
   - With `2024` verified NSE active + `2027` bar -> `422` (`unverified_calendar_horizon`); with `UNVERIFIED_WINDOW` override -> `422` (`session_window_unverified`).
2. **`SAMPLE` Isolation & Backward Compatibility:**
   - `POST /api/v1/backtests/run` with `{}` (`LQDEMO@SAMPLE`) under `v1` -> `200 OK`, `bars_evaluated == 26`, `len(trades) == 1`.
   - `POST /api/v1/backtests/run` with `LQDEMO@SAMPLE` selected by `instrument_id` -> `200 OK`.
   - Mismatched `is_sample=True` with `exchange="NSE"` (or `is_sample=False` with `exchange="SAMPLE"`) -> `400` (`synthetic_calendar_isolation_violation`).
3. **Verified Calendar Behavior & Holiday/Session Checks:**
   - With a complete verified `2024` NSE calendar fixture, valid `1d` series skipping `2024-01-26` (Republic Day) completes `200 OK` with `data_issues == []` (no `missing_weekdays` false rejection).
   - Valid `2024` NSE series with a genuine missing trading session (`2024-01-25`) populates `missing trading sessions: 2024-01-25` in `data_issues` cleanly via `ExchangeCalendarPort`.
   - Verified `2024` NSE series containing a `CLOSED_HOLIDAY` bar (`2024-01-26`) or off-hours `5m` bar (`16:00 IST` / Saturday weekend) rejects fail-closed (`400` / session rejection).
   - Direct unit tests `simulate(bars)` in `test_paper_simulator.py` continue passing unchanged.
4. **Full Suites & Workspace/Safety Integrity:**
   - Focused tests (`test_calendar_api.py`, `test_calendar_consumer_integration.py`, `test_api_workflow.py`, `test_api_security.py`, `test_paper_simulator.py`) and complete `backend/tests` (`215+` tests) pass (`0` failures, `0` skips).
   - `live_order_routing_enabled() == False`, `data/legendquant.db` (`84f4c1db...`) and `data/sample/lqdemo_daily.csv` (`f99f2cc0...`) preserved unchanged.

---

**READY FOR REMEDIATION AUTHORIZATION**
