# PHASE 4G-2 — INDEPENDENT `AUD-MAJ-01` REMEDIATION RE-AUDIT REPORT

**Mode:** Strictly READ-ONLY Independent Audit (No Fixes Applied)  
**Workspace:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`  
**Active Calendar Version:** `v1` (`cal-v1-initial-unverified-seed`)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  
**Audit Date:** `2026-12-21`

---

## Overall Verdict: **`FAIL`** *(Scoped Empty-Input Fail-Open Bypass Found Under §4D)*

All core **`AUD-MAJ-01`** vectors identified in [PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md) — `is_timestamp_in_session` (`1d`/`1w`), `is_indian_session_time`, `resolve_session_range`, `_build_session_range_resolution`, `missing_trading_sessions`, `validate_series_calendar`, and `missing_exchange_sessions` for non-empty `1d` and non-`1d` timestamps — are **verified fixed** and `213/213` backend tests pass.

However, independent adversarial probing against Section 4D (*"No empty input or early return bypasses required validation"* and *"Synthetic behavior remains intentionally isolated"*) and Section 5 (*"Empty timestamp input"*) identified a **reproducible fail-open / isolation-bypass defect in `missing_exchange_sessions` when `bar_times=[]` and `calendar` is supplied**:

- `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=cal1)` returns `[]` (`NSE` unverified under `v1`).
- `missing_exchange_sessions([], exchange="NSE", timeframe="5m", calendar=cal1)` returns `[]`.
- `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=create_fail_closed_unverified_calendar())` returns `[]` (no active calendar version).
- `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=SyntheticSampleCalendarAdapter())` returns `[]` instead of `SyntheticCalendarIsolationError`.
- `missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d", calendar=create_fail_closed_unverified_calendar())` returns `[]` instead of `SyntheticCalendarIsolationError`.

By Section 9 (*"FAIL: A fail-open path, regression, safety violation, or material implementation defect is found"*), this residual early-return bypass requires a **`FAIL`** verdict despite strong remediation on all primary `BSE 2024-11-01` / `2026-11-08` paths.

---

## 1. Workspace & Git Identity (Independently Verified)

- **Repository Path:** `C:\Users\Lenovo\legendquant-ai` (Antigravity workspace only; GLM workspace untouched).
- **Branch / HEAD:** `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92`.
- **Remote & Tags:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`; `9` Git tags present.
- **Git Working Tree Counts (Observed Directly):**
  - `git status --short`: `30` modified (` M`) files and `37` untracked (`??`) entries prior to creating this report (one untracked entry is the directory `backend/app/market_data/calendars/`).
  - `git status -uall --short` / `git ls-files --others --exclude-standard`: `30` modified files and `43` untracked files prior to creating this report (`44` including this report).
  - Staged diff (`git diff --cached --name-only`): **empty** (no commit or push was made).
- **Runtime Database & Frozen Dataset Integrity:**
  - `data/legendquant.db`: `1,388,544` bytes; SHA-256 `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432` (identical before and after all audit runs).
  - SQLite `PRAGMA integrity_check`: `[('ok',)]`; `PRAGMA foreign_key_check`: `[]`.
  - `alembic_version`: `[('0007_phase4g2_calendar_registry',)]`.
  - `calendar_registry_state`: `[(1, 'alembic_0007_seed', '2026-12-20 07:30:00.000000', 'Initial migration 0007 seed (NSE unverified, BSE partial)')]`.
  - `calendar_registry_versions` (`v1–v10`): All 10 version rows intact with exact manifest hashes; `v1` active, `v2–v10` inactive.
  - `data/sample/lqdemo_daily.csv`: `2,227` bytes; SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09`.
  - `live_order_routing_enabled()`: `False`.

**Comparison Against Remediation Report:** Matches cleanly. The Remediation Report reported `30` modified and `36` untracked pre-remediation entries, which increased by `1` untracked report file (`PHASE_4G2_AUD_MAJ_01_REMEDIATION_REPORT.md`) under `git status --short` (`37` `??` entries; `43` files when expanding `backend/app/market_data/calendars/`).

---

## 2. Pre-Existing Dirty-Tree Limitation

Because Phases 4G-2 Steps 1A through 4K-A were intentionally left uncommitted on top of `1be69cb2cfe2f27311a18389514757b1bb90aa92`:

- **`git diff` covers the entire accumulated Phase 4G-2 diff**, not `AUD-MAJ-01` alone (`30` modified files overall; `calendar.py` `+1,487/-89` and `services/market_data.py` `+221` lines vs `1be69cb`).
- **Independently verified attribution evidence on disk:**
  - Filesystem `LastWriteTime` across all `30` modified and `43` untracked files shows **only 4 code/test files** and **2 `AUD-MAJ-01` reports** modified during/after `AUD-MAJ-01`:
    - `PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md` (`39,672` B, `21-12-2026 13:34:16`)
    - `backend/app/market_data/calendar.py` (`60,607` B, `21-12-2026 16:05:36`)
    - `backend/app/services/market_data.py` (`42,976` B, `21-12-2026 16:05:37`)
    - `backend/tests/test_calendar_registry.py` (`32,494` B, `21-12-2026 16:06:14`)
    - `backend/tests/test_calendar_domain.py` (`40,491` B, `21-12-2026 16:08:19`)
    - `PHASE_4G2_AUD_MAJ_01_REMEDIATION_REPORT.md` (`13,484` B, `21-12-2026 16:34:34`)
  - All other modified/untracked files carry earlier timestamps (`20-12-2026` through `21-12-2026 15:51:53`).
  - Line-count deltas match the changes documented against pre-remediation snapshots quoted in `PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md`: `calendar.py` (`1,503 -> 1,556`, `+53` lines) and `services/market_data.py` (`1,189 -> 1,191`, `+2` lines).
- **Explicit Limitation:** Because no separate Git commit or stash captured the exact full-file bytes immediately prior to remediation, `git diff HEAD` cannot mathematically guarantee that no other line in `calendar.py`, `market_data.py`, `test_calendar_domain.py`, or `test_calendar_registry.py` changed outside the quoted functions; attribution relies on timestamps, delta sizes, and `PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md`.

---

## 3. Remediation-Related File Analysis (Independently Verified)

1. `backend/app/market_data/calendar.py` (`L546`, `L673–751`, `L994–1097`, `L1278–1294`, `L1499–1551`) — core domain contract, range derivation, missing-session helpers.
2. `backend/app/services/market_data.py` (`L190–191`) — added `resolved_sess.assert_windows_verified()` and `resolved_sess.assert_complete_coverage()` in `validate_series_calendar`.
3. `backend/tests/test_calendar_domain.py` (`L644–923`) — added `test_aud_maj_01_unverified_window_and_partial_coverage_fail_closed_uniformly` and `test_aud_maj_01_custom_port_incomplete_coverage_rejected_before_is_open`.
4. `backend/tests/test_calendar_registry.py` (`L658–724`) — added `test_v1_seeded_unverified_window_fail_closed_across_all_entry_points`.

---

## 4. Domain Contract Findings (§4A–§4E)

### 4A. `ResolvedExchangeSession.assert_complete_coverage` (`calendar.py:L546-557`) — **PASS**
- Independently verified:
  - `CoverageStatus.COMPLETE` -> returns `None`.
  - `CoverageStatus.PARTIAL` -> raises `CalendarCoverageError(error_code='calendar_coverage_incomplete', coverage_status='partial')`.
  - `CoverageStatus.UNVERIFIED` -> raises `CalendarCoverageError(error_code='calendar_coverage_incomplete', coverage_status='unverified')`.
- Bypass check: Operational callers (`is_trading_day`, `is_timestamp_in_session`, `_build_session_range_resolution` default `True`, `missing_trading_sessions`, `missing_exchange_sessions`, `validate_series_calendar`) invoke `assert_complete_coverage()` consistently.
- Inspection compatibility: `resolve_session(..., require_verified_windows=False)` and explicit `resolve_session_range(..., require_verified_windows=False)` do **not** call `assert_complete_coverage()`, preserving inspection workflows on `UNVERIFIED_WINDOW` overrides (`BSE 2024-11-01`, `2026-11-08`).

### 4B. `ExchangeCalendarPort.is_timestamp_in_session` (`calendar.py:L727-751`) — **PASS**
- **Signature & `require_verified_windows` check:** `is_timestamp_in_session` does **not** accept a public `require_verified_windows` parameter; its signature is `(self, exchange: str, raw_ts: str | datetime, *, timeframe: str = "1d", version_seq: int | None = None) -> bool`. Passing `require_verified_windows` raises `TypeError`.
- Internally, `require_windows = tf not in {"1d", "1w"}` controls ONLY whether intraday `normal_windows` containment is checked at the end. Regardless of `require_windows`, lines `738–745` unconditionally execute `self.resolve_session(..., require_verified_windows=True)`, `session.assert_windows_verified()`, and `session.assert_complete_coverage()` **before** `if not session.is_open` (`L746`) and `if not require_windows` (`L748`). Neither `VersionedExchangeCalendar` nor `SyntheticSampleCalendarAdapter` overrides `is_timestamp_in_session`.
- Verified empirically across `"1d"`, `" 1D "`, `"1w"`, `"1W"`, `"5m"`, `"15m"`, `"1h"`, and `""`:
  - `UNVERIFIED_WINDOW` (`BSE 2024-11-01`, `2026-11-08` under `v1`) -> raises `SessionWindowUnverifiedError` across all timeframes.
  - `PARTIAL` non-override dates and `UNVERIFIED` years (`NSE 2024-11-01`) -> raises `CalendarCoverageError`.
  - Custom `ExchangeCalendarPort` returning closed (`is_open=False`) + `PARTIAL` -> raises `CalendarCoverageError` before `if not session.is_open`.
  - `COMPLETE` open sessions (`1d`/`1w` -> `True`; intraday in window -> `True`, outside window -> `False`), `COMPLETE` holidays & weekends -> `False`.
  - Note: Intentionally overrides any former `require_windows=False` relaxation for session-level verification, consistent with the fail-closed contract.

### 4C. `resolve_session_range` & `_build_session_range_resolution` (`L673`, `L994`, `L1035–1097`, `L1278`) — **PASS (With Design Caveats)**
- All three implementations (`ExchangeCalendarPort`, `VersionedExchangeCalendar`, `SyntheticSampleCalendarAdapter`) and `_build_session_range_resolution` now default `require_verified_windows: bool = True`.
- Hardcoded `CoverageStatus.COMPLETE` was removed; `_derive_range_coverage(session_tuple)` derives `COMPLETE` (only if `sessions` is non-empty and every session has `COMPLETE` and `not s.is_unverified_window`), `UNVERIFIED` (if all `UNVERIFIED`), or `PARTIAL` (mixed/partial), emitting deterministic warnings `("unverified_session_windows_in_range",)` and/or `("incomplete_calendar_coverage:<status>",)`.
- Verified empirically:
  - Default calls on `BSE 2024-11-01`, `BSE 2026-11-08`, and mixed `2024-12-31..2025-01-01` raise `SessionWindowUnverifiedError`.
  - Explicit `require_verified_windows=False` returns honest `PARTIAL` / `UNVERIFIED` (never `COMPLETE`) with exact expected warnings.
  - `SyntheticSampleCalendarAdapter.resolve_session_range("SAMPLE", ...)` returns `COMPLETE`, `warnings=()`.
  - `start_date > end_date` raises `ValueError` before range construction, preventing empty `sessions` via public calls.
- **Two Caveats Observed (Non-Blocking for Default Usage, Documented):**
  1. Direct call to private `_derive_range_coverage(())` returns `(CoverageStatus.PARTIAL, ('incomplete_calendar_coverage:partial',))` instead of `UNVERIFIED`/error (unreachable through `resolve_session_range`).
  2. When `require_verified_windows=False` is explicitly passed for inspection, `_build_session_range_resolution` still populates `trading_dates` via `if resolved.is_open`, so `insp.trading_dates` contains `date(2026, 11, 8)` and `insp.missing_trading_dates([])` returns `[date(2026, 11, 8)]`. Public `missing_trading_sessions` prevents operational leakage by forcing `require_verified_windows=True` and asserting `COMPLETE`, and Remediation Report §7.3 explicitly disclosed this behavior.

### 4D. `missing_trading_sessions` & `missing_exchange_sessions` (`calendar.py:L694–725`, `L1499–1551`) — **`FAIL`**
- **`missing_trading_sessions` (`PASS`):** Forces `require_verified_windows=True`, asserts `assert_windows_verified()` and `assert_complete_coverage()` on every resolved session, verifies `resolved_range.coverage_status == CoverageStatus.COMPLETE`, and returns missing dates safely.
- **`missing_exchange_sessions` non-empty & `calendar=None` paths (`PASS`):**
  - 1-timestamp and `2+` same-day timestamp `"1d"` paths both delegate via `missing_trading_sessions` and uniformly raise `SessionWindowUnverifiedError` on `BSE 2024-11-01` and `2026-11-08`.
  - Non-`"1d"` calls (`"5m"`, etc.) with a supplied `calendar` now loop over `sorted(set(observed_dates))` calling `resolve_session(..., require_verified_windows=True)`, `assert_windows_verified()`, and `assert_complete_coverage()`.
  - `calendar=None` on real exchanges (`NSE`/`BSE`) fails closed with `CalendarCoverageError` across all timeframes (`"1d"`, `"5m"`, `[]`). `SAMPLE` remains isolated cleanly for non-empty inputs.
- **`missing_exchange_sessions` Empty-Input `bar_times=[]` Bypass (`FAIL`):**
  When `bar_times == []` and `calendar is not None`, `if tf != "1d":` runs `for dt in sorted(set(observed_dates)):` zero times and returns `[]`, and `if tf == "1d":` hits `if not observed_dates: return []` before invoking any method on `calendar`. Empirical failures observed:
  - `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=cal1)` -> `OK: []` (`NSE` unverified under `v1`).
  - `missing_exchange_sessions([], exchange="NSE", timeframe="5m", calendar=cal1)` -> `OK: []`.
  - `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=create_fail_closed_unverified_calendar())` -> `OK: []` (zero active version).
  - `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=SyntheticSampleCalendarAdapter())` -> `OK: []` (bypasses `SyntheticCalendarIsolationError`).
  - `missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d"|"5m", calendar=create_fail_closed_unverified_calendar())` -> `OK: []` (bypasses `SyntheticCalendarIsolationError`).
  While current callers (`services/market_data.py:L745,758,1027`) guard against passing empty lists, this public exported helper directly violates Audit Criteria §4D (*"No empty input or early return bypasses required validation"*; *"Synthetic behavior remains intentionally isolated"*).

### 4E. `validate_series_calendar` (`services/market_data.py:L132–230`) — **PASS**
- Verified every unique date passes `resolve_session(..., require_verified_windows=True)`, `assert_windows_verified()`, and `assert_complete_coverage()` before adding issues or accepting timestamps.
- Empty series returns `(None, ['empty bar series'], [])` (explicit rejection in `ingest_bars` and `ingest_from_provider`).
- Invalid/inconsistent exchange returns `(None, issues, [])`.
- Invalid timestamps (`has_bad_ts`) resolve and verify `calendar_binding` first (raising `RegistryNoActiveVersionError` if unseeded) before returning `(binding, issues, [])` with non-empty error issues.

---

## 5. Consumer Call-Graph Findings (Independently Verified)

Searched every occurrence of calendar entry points across `backend/app/`:
- `services/market_data.py`:
  - `ingest_bars` / `ingest_from_provider`: guarded by `validate_series_calendar` prior to `missing_exchange_sessions` (`L1027`); neither passes `[]`.
  - `get_data_coverage`: only calls `missing_exchange_sessions` inside `if tf == "1d" and resolved_times_ist:` (never passes `[]`); isolated DB probe with 2 same-day `BSE 2026-11-08` `1d` candles failed closed with `SessionWindowUnverifiedError`. Non-`1d` persisted rows set `missing = []`.
- `strategies/indicators.py`: `filter_bars_by_session_calendar` (`1d`/`1w` -> `is_trading_day`; intraday -> `is_timestamp_in_session`) and `align_benchmark_date_indices` (`is_trading_day`) — fail closed cleanly.
- `services/research.py` (`L147,183`), `research/scanner.py` (`L145`), `services/daily_risk.py` (`is_trading_day`): all guarded cleanly via `validate_series_calendar` / `is_trading_day`.
- `services/paper_execution.py`: `_validate_trading_session_for_order_or_fill` (`L486-505`) calls `resolve_session(..., require_verified_windows=True)` without explicit `assert_complete_coverage()` / `assert_windows_verified()`. **Under `VersionedExchangeCalendar`, fail-closed behavior holds** (`resolve_session_with_metadata` rejects `PARTIAL`/`UNVERIFIED` years and `require_verified_windows=True` rejects `UNVERIFIED_WINDOW`), **but** unlike `validate_series_calendar`, an injected custom `ExchangeCalendarPort` returning `is_open=True, coverage_status=PARTIAL, verification_status=VERIFIED` on `"1d"` would be accepted, and `is_open=False, coverage_status=PARTIAL` raises `ValueError` rather than `CalendarCoverageError`. (Classified as minor caller hardening gap; `paper_execution.py` was not in the §1 remediation target list.)
- `api/routers/calendar.py`: read-only endpoints use `load_calendar_snapshot`, `get_coverage_summary`, and `UNVERIFIED_WINDOW` serialization safely.
- `api/routers/backtests.py` (`AUD-MAJ-02`) and `api/schemas.py` (`AUD-MAJ-03`): independently confirmed untouched (`backtests.py` `LastWriteTime` `19-12-2026`; `schemas.py` `LastWriteTime` `20-12-2026`), still open as required.

---

## 6. Adversarial Test Analysis

### Evaluation of the Three Reported Regression Tests

Grounded against the verbatim pre-remediation code documented in `PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md` (`21-12-2026 13:34:16`) and `PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md` (with the explicit limitation that pre-remediation whole files were not separately committed in Git):

1. **`test_aud_maj_01_unverified_window_and_partial_coverage_fail_closed_uniformly`** (`test_calendar_domain.py`):
   - **Credible & Would FAIL Pre-Remediation:** Pre-remediation `is_timestamp_in_session(..., "1d"|" 1D "|"1w")` and `is_indian_session_time(..., "1d"|"1w")` returned `True` on `BSE 2024-11-01` & `2026-11-08`; `resolve_session_range("BSE", day_obj, day_obj)` returned `COMPLETE`; `missing_trading_sessions` returned `[day_obj]`; multi-ts `missing_exchange_sessions` returned `[]`; `"5m"` `missing_exchange_sessions` returned `[]` early; explicit inspection `resolve_session_range(..., False)` returned `COMPLETE` with empty warnings. (Only line 762 `missing_exchange_sessions([], "NSE", "1d")` already passed pre-remediation.)
2. **`test_aud_maj_01_custom_port_incomplete_coverage_rejected_before_is_open`** (`test_calendar_domain.py`):
   - **Credible & Would FAIL Pre-Remediation:** Pre-remediation `stub.is_timestamp_in_session(..., "1d")` returned `False` early at `if not session.is_open`; `stub.resolve_session_range` and `missing_trading_sessions` returned `COMPLETE`/`[]`; `validate_series_calendar` only checked `not resolved_sess.is_open` and returned `issues=['non_trading_session:2024-05-20']` without raising `CalendarCoverageError`.
3. **`test_v1_seeded_unverified_window_fail_closed_across_all_entry_points`** (`test_calendar_registry.py`):
   - **Credible & Would FAIL Pre-Remediation:** Directly reproduced in `PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md` §4.2 on Alembic `0007` seeded `v1` (`cal1.is_timestamp_in_session("BSE", ...)` `"1d"`/`"1w"` returned `True`, `cal1.resolve_session_range` returned `COMPLETE`, `cal1.missing_trading_sessions` returned `[dt]`, `missing_exchange_sessions` 2-ts returned `[]`).

### Missing Regression Test Coverage Found
- No pytest covers `missing_exchange_sessions([], exchange="NSE"|"BSE"|"SAMPLE", ..., calendar=<port>)` (the exact failing case above).
- No pytest explicitly asserts mixed-year `resolve_session_range` transitions (`COMPLETE` + `UNVERIFIED_WINDOW`, verified via standalone probe in this audit).
- No HTTP endpoint test (`test_calendar_api.py` / `test_research_engine.py`) specifically sends `BSE 2026-11-08` `1d` bars through HTTP routes (only `2024-11-01` `5m` and `2024-01-23` `1d` are in `test_calendar_api.py`).

---

## 7. Compatibility & Safety Verification (Independently Verified)

| Requirement | Verification Evidence | Result |
|---|---|---|
| No schema migration added | `backend/alembic/versions/` unchanged (`0007` last modified `20-12-2026`); `alembic_version == '0007_phase4g2_calendar_registry'` | **PASS** |
| Runtime DB & frozen CSV hashes unchanged | `data/legendquant.db` (`1,388,544` B, `84f4c1db...5e432`), `lqdemo_daily.csv` (`2,227` B, `f99f2cc0...3f09`) identical before/after | **PASS** |
| Calendar versions `v1–v10` & activation | `v1` active (`alembic_0007_seed`); `v2–v10` inactive with identical `manifest_sha256` hashes | **PASS** |
| Live order routing & broker execution | `live_order_routing_enabled() == False`; no order routing code added | **PASS** |
| Credentials / secret scan | `Select-String` scan on the 4 edited code/test files found 0 secrets (`provider_token` parameter passing in `market_data.py` only) | **PASS** |
| Inspection-mode backward compatibility | `resolve_session(..., require_verified_windows=False)` preserved (`test_calendar_domain.py`, `test_calendar_registry.py` pass) | **PASS** |
| `AUD-MAJ-02` & `AUD-MAJ-03` untouched | `backtests.py` (`19-12-2026`) and `schemas.py` (`20-12-2026`) unmodified since remediation started | **PASS** |

---

## 8. Actual Test & Probe Commands Executed During Audit

*(Note: Frontend, TypeScript, lint, and production-build suites were NOT executed and are NOT claimed.)*

1. **Focused Calendar + Provider Suites (5 files):**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_domain.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_registry.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_consumer_integration.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_api.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_market_data_providers.py -v`
   - Exit code: `0`
   - Output summary: **`45 passed, 1 warning in 19.10s`** (`0 failed`, `0 skipped`; 1 pre-existing `StarletteDeprecationWarning` for `httpx2`).
2. **Full Backend Suite (All Test Files):**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests -v`
   - Exit code: `0`
   - Output summary: **`213 passed, 1 warning in 67.26s`** (`213 collected`, `0 failed`, `0 skipped`).
3. **Standalone Read-Only / Isolated Temp-DB Adversarial Probes (`python -`):**
   - Verified signatures, `assert_complete_coverage`, mixed-year ranges, custom stubs, `SAMPLE` bounds, `validate_series_calendar`, `get_data_coverage` (`2` same-day `2026-11-08` `Candle`s in isolated temp DB), `paper_execution`, and `missing_exchange_sessions([], ...)` fail-open / isolation bypasses (`exit 0`).

---

## 9. Epistemic Distinction: Verified vs. Claimed vs. Unverified

- **Independently Verified Facts:** Exact Git state, counts, file mtimes, DB/CSV hashes & integrity checks, source implementation of all Domain & Consumer paths, 45 focused + 213 full backend test results, reproducible `missing_exchange_sessions([], ...)` bypass when `calendar` is supplied, untouched `AUD-MAJ-02`/`03` files.
- **Claims Corroborated via Prior Artifact (Not Full Git History):** Pre-remediation buggy implementations of the 5 fixed methods match verbatim quotes in `PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md` (`21-12-2026 13:34:16`).
- **Could Not Be Independently Verified From Git Alone:** Exact byte-for-byte diff attributable solely to `AUD-MAJ-01` vs Steps 1A–4K-A inside the 4 modified files (due to pre-existing uncommitted dirty working tree). Remediation Report's claim that *"Both paths uniformly raise `SessionWindowUnverifiedError`"* / non-`1d` fail-closed parity holds for non-empty bar inputs but **fails** when `bar_times=[]` and `calendar` is supplied.

---

## 10. Findings Summary Table

| ID / Area | Classification | Evidence Summary |
|---|---|---|
| Domain: `ResolvedExchangeSession.assert_complete_coverage` (§4A) | **PASS** | Rejects `PARTIAL`/`UNVERIFIED`, accepts `COMPLETE`, bypassed only in explicit inspection paths |
| Domain: `is_timestamp_in_session` & `is_indian_session_time` (§4B) | **PASS** | Unconditionally verifies windows & `COMPLETE` coverage before `is_open` / `require_windows` short-circuit |
| Domain: `resolve_session_range` & `_build_session_range_resolution` (§4C) | **CONDITIONAL PASS** | Default `True`, removes hardcoded `COMPLETE`, accurate derived status & warnings; caveat: explicit `False` retains `is_open` dates in `trading_dates` & empty `_derive_range_coverage(())` returns `PARTIAL` |
| Domain: `missing_trading_sessions` (§4D part 1) | **PASS** | Enforces `require_verified_windows=True`, `assert_windows_verified()`, `assert_complete_coverage()`, and range `COMPLETE` |
| Domain: `missing_exchange_sessions` (§4D part 2) | **FAIL** | Non-empty `1d`/non-`1d` fixed cleanly; **fails open on `bar_times=[]` when `calendar` is supplied** (returns `[]` on unverified `cal1`, unseeded `create_fail_closed_unverified_calendar()`, and `SyntheticSampleCalendarAdapter()` for `"NSE"`) |
| Validator & Callers (§4E / §5) | **CONDITIONAL PASS** | `validate_series_calendar`, `ingest_*`, `get_data_coverage`, `research`, `scanner`, `indicators`, `daily_risk` pass; `paper_execution._validate_trading_session_for_order_or_fill` lacks `assert_complete_coverage()` hardening against custom `ExchangeCalendarPort` stubs |
| Regression Test Suite & Coverage (§5 / §6) | **CONDITIONAL PASS** | 3 new tests are credible and all `213` backend tests pass; missing test coverage for `missing_exchange_sessions([], ..., calendar=...)` and mixed-year range pytest |
| Dirty-Tree Baseline Evidence (§3) | **CONDITIONAL PASS** | Supported by file timestamps and `PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md`, not an isolated Git commit diff |
| Compatibility, DB, Hashes, Security, Kill-Switch (§6 / §7) | **PASS** | `data/legendquant.db`, `v1–v10`, `v1` active state, CSV SHA-256, `live_order_routing_enabled() == False`, and `AUD-MAJ-02`/`03` preservation all intact |

---

## 11. Explicit Overall Verdict & Closure Requirements

**Overall Verdict: `FAIL`**

Because `missing_exchange_sessions` is an exported scope target (§1 item 5 / §4D) and exhibits a reproducible empty-input / early-return fail-open and synthetic-isolation bypass when `bar_times=[]` with `calendar is not None`, this re-audit cannot grant `PASS` or `CONDITIONAL PASS`.

**Required Narrow Fix Before Re-Audit Pass:**
1. In `missing_exchange_sessions` (`calendar.py`), when `calendar is not None` and `not observed_dates` (for both `tf == "1d"` and `tf != "1d"`), enforce exchange/calendar validation instead of returning `[]` unvalidated (e.g., reject empty `bar_times` unless `calendar` proves valid non-synthetic/matching coverage via `get_coverage_summary(exch, version_seq=version_seq)` with verified complete coverage or matching isolation rules, matching `calendar=None` behavior cleanly).
2. Add focused regression tests covering `missing_exchange_sessions([], exchange="NSE"|"BSE"|"SAMPLE", timeframe="1d"|"5m", calendar=cal1/unseeded/sample)` and mixed-year range validation.
3. Optionally harden `_validate_trading_session_for_order_or_fill` (`paper_execution.py:L492`) with `resolved_sess.assert_windows_verified()` and `resolved_sess.assert_complete_coverage()` for custom-port parity with `validate_series_calendar`.

Stop gate respected: no source, test, database, migration, or Git state was modified. Awaiting review and explicit authorization.
