# PHASE 4G-2 — `AUD-MAJ-01` ROUND 2 INDEPENDENT RE-AUDIT REPORT

**Mode:** Strictly READ-ONLY Independent Re-Audit (No Code/Test/DB/Git Modifications)  
**Workspace:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`  
**Active Calendar Version:** `v1` (`cal-v1-initial-unverified-seed`)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  
**Audit Date:** `2026-12-21`

---

## 1. Executive Verdict: **`CONDITIONAL PASS`**

All five empty-input fail-open and synthetic-isolation defects identified in [PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md) are **verified fixed** in [backend/app/market_data/calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py), all `VersionedExchangeCalendar`, `SyntheticSampleCalendarAdapter`, `calendar=None`, and caller paths behave consistently and fail closed, and all `46` focused + `214` full backend tests pass without modification.

**Why `CONDITIONAL PASS` (and not unconditional `PASS`):**
1. **Custom/Malformed `ExchangeCalendarPort` Defensive Gaps (§3 Cases #8 & #15):** Against `VersionedExchangeCalendar` and `SyntheticSampleCalendarAdapter` (every repository adapter), zero bypasses remain. However, against a *buggy or malformed custom `ExchangeCalendarPort`* implementation, `_validate_missing_sessions_calendar()` relies on the port respecting `exchange` and `version_seq` and returning a genuine `ExchangeCoverageSummary` — failing to reject mismatched `summary.exchange != exch` (`C15a`), ignored `version_seq` (`C8b`), `None` summary (`C15b` raw `AttributeError`), or duck-typed fake summary objects (`C15c`).
2. **Pre-Existing Dirty-Tree Git Attribution Limitation (§1 / §7):** Because pre-Round-2 work remained uncommitted (`30` modified files on top of `1be69cb`), `git diff HEAD` merges Phase 4G-2 Steps 1A–4K-A, Round 1, and Round 2; Round 2 code diff boundaries cannot be isolated purely from Git history.

---

## 2. Original Five Findings & Independent Reproduction Results

Every scenario from [PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md) was independently constructed and executed against a fresh disposable SQLite database upgraded via Alembic to `0007_phase4g2_calendar_registry` (`v1` active) and custom stubs (`data/legendquant.db` untouched):

| Original Audit Failure | Adapter / Coverage / Timeframe | Independent Actual Call | Observed Output | Expected Output | Verdict |
|---|---|---|---|---|---|
| 1. Empty `NSE`, `1d`, `v1` | `VersionedExchangeCalendar` (`v1`, `NSE=unverified`), `"1d"` | `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=cal1)` | `EXC CalendarCoverageError(code='calendar_coverage_incomplete', cov='unverified', exch='NSE')` | Fail closed (`CalendarCoverageError`) | **PASS (FIXED)** |
| 2. Empty `NSE`, `5m`, `v1` | `VersionedExchangeCalendar` (`v1`, `NSE=unverified`), `"5m"` | `missing_exchange_sessions([], exchange="NSE", timeframe="5m", calendar=cal1)` | `EXC CalendarCoverageError(code='calendar_coverage_incomplete', cov='unverified', exch='NSE')` | Fail closed (`CalendarCoverageError`) | **PASS (FIXED)** |
| 3. Empty `NSE`, unverified custom port | `_CustomPort(mode=VERIFIED_REGISTRY, status=UNVERIFIED)`, `"1d"` | `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=custom_unver)` | `EXC CalendarCoverageError(code='calendar_coverage_incomplete', cov='unverified', exch='NSE')` | Fail closed (`CalendarCoverageError`) | **PASS (FIXED)** |
| 4. Empty `NSE`, `SyntheticSampleCalendarAdapter` | `SyntheticSampleCalendarAdapter()` (`synthetic-sample-v1`), `"1d"` | `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=sample)` | `EXC SyntheticCalendarIsolationError(code='synthetic_calendar_isolation_violation', exch='NSE')` | Raise `SyntheticCalendarIsolationError` | **PASS (FIXED)** |
| 5a. Empty `SAMPLE`, unseeded real calendar | `create_fail_closed_unverified_calendar()`, `"1d"` | `missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d", calendar=unseeded)` | `EXC SyntheticCalendarIsolationError(code='synthetic_calendar_isolation_violation', exch='SAMPLE')` | Raise `SyntheticCalendarIsolationError` | **PASS (FIXED)** |
| 5b/c. Empty `SAMPLE`, `v1` real calendar (`1d`/`5m`) | `VersionedExchangeCalendar` (`v1`), `"1d"` & `"5m"` | `missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d"\|"5m", calendar=cal1)` | `EXC SyntheticCalendarIsolationError(code='synthetic_calendar_isolation_violation', exch='SAMPLE')` | Raise `SyntheticCalendarIsolationError` | **PASS (FIXED)** |

Both fail-closed empty-timestamp coverage checks and empty-timestamp synthetic/real isolation checks passed across every case.

---

## 3. New Validation-Order Analysis (`calendar.py:L1499–1630`)

Inspected `_validate_missing_sessions_calendar` (`L1499–1550`) and `missing_exchange_sessions` (`L1553–1630`) line by line:

1. `exch = normalize_exchange_code(exchange)` canonicalizes valid exchanges or raises `ValueError` immediately.
2. `tf = timeframe.strip().lower()` and `observed_dates = [normalize_market_datetime(ts).date() for ts in bar_times]` reject invalid/naive timestamps cleanly via `ValueError`.
3. **When `calendar is not None`:**
   - `_validate_missing_sessions_calendar()` runs **before** any `if not observed_dates` or `if tf != "1d"` branch:
     - Checks `isinstance(calendar, SyntheticSampleCalendarAdapter)` vs `exch == "SAMPLE"` first (so unseeded `VersionedExchangeCalendar` passed for `SAMPLE` still raises `SyntheticCalendarIsolationError` before `_select_snapshot()`!).
     - Calls `summary = calendar.get_coverage_summary(exch, version_seq=version_seq)` (enforcing active version / `version_seq` matching on repository adapters and propagating any port exception).
     - Verifies `summary.version.calendar_mode` matches `exch` (`SYNTHETIC_SAMPLE` strictly for `SAMPLE`; `VERIFIED_REGISTRY` required for real exchanges; rejects `LEGACY_PRE_0007` and cross-mode leaks).
   - If `not observed_dates` (unified across `"1d"` and non-`"1d"`):
     - If `summary.max_verified_year is None` (zero `COMPLETE` years), raises `CalendarCoverageError` with honest derived `coverage_status` (`unverified` if empty or all `unverified`, else `partial`).
     - Otherwise (compatible verified coverage exists) returns `[]` without fabricating dates/sessions.
   - If `observed_dates` is non-empty: `"1d"` delegates to `calendar.missing_trading_sessions(...)`; non-`"1d"` verifies every `sorted(set(observed_dates))` with `resolve_session(..., require_verified_windows=True)` + `assert_windows_verified()` + `assert_complete_coverage()`.
4. **When `calendar is None`:**
   - If `exch == "SAMPLE"`, instantiates `SyntheticSampleCalendarAdapter`, runs `sample_cal.get_coverage_summary("SAMPLE", version_seq=version_seq)` (failing `version_seq != None` with `SyntheticCalendarIsolationError`), returns `[]` on `tf != "1d" or not observed_dates`, or delegates to `missing_trading_sessions`.
   - If `exch != "SAMPLE"`, fails closed with `CalendarCoverageError` for all timeframes and empty/non-empty inputs.

---

## 4. Challenge Probes: 15 Section-3 Scenarios & Custom-Port Edge Cases

All 15 Section-3 categories were probed independently in read-only execution:

| Scenario | Observed Result | Assessment |
|---|---|---|
| 1. `calendar=None`, `"SAMPLE"`, `[]` (`1d`, `5m`, `version_seq=1`) | `"1d"` / `"5m"` -> `[]`; `version_seq=1` -> `SyntheticCalendarIsolationError` | **PASS** |
| 2. `calendar=None`, `"NSE"`/`"BSE"`, `[]` (`1d` / `5m`) | `CalendarCoverageError` (`calendar_coverage_incomplete`) | **PASS** |
| 3. `SyntheticSampleCalendarAdapter` for `"BSE"`/`"NSE"` (`[]` & non-empty) | `SyntheticCalendarIsolationError` consistently on empty and non-empty | **PASS** |
| 4. Real calendar (`cal_v2` verified) for `"SAMPLE"` (non-empty & `[]`) | `SyntheticCalendarIsolationError` consistently | **PASS** |
| 5. Unseeded `VersionedExchangeCalendar` for `"NSE"`/`"BSE"` `[]` | `RegistryNoActiveVersionError` (`calendar_no_active_version`) | **PASS** |
| 6. Conformant custom port (`COMPLETE` NSE `[]`) | Returns `[]` cleanly | **PASS** |
| 7. Missing active version / empty snapshot (`coverage_by_exchange={}`) | `RegistryNoActiveVersionError` / `CalendarCoverageError(coverage_status='unverified')` | **PASS** |
| 8. Wrong `version_seq=999` (real `ver_nse_cal` vs custom ignoring `version_seq`) | `ver_nse_cal` -> `RegistryNoActiveVersionError(calendar_version_not_found)`; **custom port ignoring `version_seq=999` -> `OK: []`** | **CONDITIONAL PASS** (Custom port ignoring `version_seq` not rejected in wrapper) |
| 9. Incompatible `calendar_mode` (`SYNTHETIC_SAMPLE` mode class or `LEGACY_PRE_0007`) | Raises `SyntheticCalendarIsolationError` / `CalendarCoverageError` | **PASS** |
| 10. Verified `COMPLETE` `NSE` (`[]`, `"1d"` and `"5m"`) | Returns `[]` cleanly without fabricating sessions | **PASS** |
| 11. `PARTIAL` (`BSE v1`) and `UNVERIFIED` (`NSE v1`) empty timestamps | `CalendarCoverageError` (`partial` / `unverified` respectively) | **PASS** |
| 12. Non-empty verified `NSE 1d` vs unverified `BSE 2026-11-08 1d` | Verified missing detected (`['2024-01-23']`); `2026-11-08` -> `SessionWindowUnverifiedError` | **PASS** |
| 13. Invalid exchange (`"INVALID"`), unknown timeframe (`"weird"`), bad timestamp (`"bad-ts"`) | `"INVALID"` -> `ValueError`; `"weird"` + unverified `cal1` -> `CalendarCoverageError`; `"bad-ts"` -> `ValueError` | **PASS** |
| 14. Exception raised inside `get_coverage_summary` | Propagates cleanly without swallowing | **PASS** |
| 15. Malformed/inconsistent custom summaries (`return_exch="BSE"` for `"NSE"`, `None`, duck-typed `SimpleNamespace`) | **`return_exch="BSE"` -> `OK: []`**; `None` -> raw `AttributeError`; **duck-typed `SimpleNamespace` -> `OK: []`** | **CONDITIONAL PASS** (Missing `isinstance(..., ExchangeCoverageSummary)` & `summary.exchange == exch` guards for buggy custom ports) |

*(Caller Compatibility Check: Inspected all callers in `backend/app/` — only `services/market_data.py:L745,758,1027` (`get_data_coverage` and `ingest_from_provider`) call `missing_exchange_sessions`, both guarding non-empty series cleanly; neither depends on the former empty-input bypass.)*

---

## 5. Regression Test & Full Suite Results (Independently Executed)

- **Focused Suites (5 files):**
  - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_domain.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_registry.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_consumer_integration.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_api.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_market_data_providers.py -v`
  - Exit Code: `0`
  - Result: **`46 passed, 1 warning in 27.98s`** (`0` failed, `0` skipped; `test_calendar_domain.py` = 13, `test_calendar_registry.py` = 8, `test_calendar_consumer_integration.py` = 7, `test_calendar_api.py` = 6, `test_market_data_providers.py` = 12).
- **Full Backend Suite (All Modules):**
  - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests -v`
  - Exit Code: `0`
  - Result: **`214 passed, 1 warning in 107.23s`** (`214` collected, `0` failed, `0` skipped).
- **Warning:** Pre-existing `StarletteDeprecationWarning` from `fastapi/testclient.py` (`httpx2`). No source or test files were modified during this audit.

---

## 6. Safety & Data-Integrity Verification

| Check | Independently Verified Result | Status |
|---|---|---|
| `live_order_routing_enabled()` | `False` | **PASS** |
| Broker/order-routing scan (`calendar.py`, tests) | Zero order-routing implementations or broker execution calls added | **PASS** |
| Secret scan (`calendar.py`, tests) | Zero hardcoded secrets/keys/tokens found | **PASS** |
| Runtime DB hash (`data/legendquant.db`) | `1,388,544` B; SHA-256 `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432` (exact match) | **PASS** |
| Frozen CSV hash (`data/sample/lqdemo_daily.csv`) | `2,227` B; SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (exact match) | **PASS** |
| SQLite integrity & FK check | `PRAGMA integrity_check` -> `[('ok',)]`; `PRAGMA foreign_key_check` -> `[]` | **PASS** |
| Alembic head & calendar registry state | `0007_phase4g2_calendar_registry`; active = `(1, 'alembic_0007_seed')`; `10` versions (`v1–v10`) | **PASS** |
| Runtime instruments & candles | Only `('SAMPLE', 'synthetic_sample', 1, 1)` and `26` `SAMPLE` candles persisted; zero `NSE`/`BSE` instruments or candles | **PASS** |

---

## 7. Dirty-Tree Preservation, Report Claims & Attribution Limitations

- **Git State Before & After Audit:** `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92`, zero stashes, `origin -> https://github.com/raghavpahune/legendquant-ai.git`, `Modified: 30` (exact same 30 modified files), `Untracked (ls-files): 45` before creating this report (`46` including this report), ignored entries intact (`.env`, `.venv/`, `.pytest_cache/`, `.run/`, `data/legendquant.db`, `frontend/dist/`, `frontend/node_modules/`, `frontend/tsconfig.tsbuildinfo`, `__pycache__/`).
- **File Hashes Preserved Identically Before & After Verification Runs:**
  - `backend/app/market_data/calendar.py`: `64,251` B (`5dc6b97dcfeb4c9a0d0260b541b38305f263ec8350f6d2f9dfe1cf6c365fd180`)
  - `backend/app/services/market_data.py`: `42,976` B (`7d6e51a19c636b1bb963d31f2aa6ea5d40e2c4ba3f250587b8f7af5e1c3f352e`)
  - `backend/tests/test_calendar_domain.py`: `51,534` B (`5b69747d36905f34d89f5141de13fab759cd58d6bf53559a5669be0047ef4124`)
  - `backend/tests/test_calendar_registry.py`: `34,118` B (`c4c4e354a29bb14570e3d70094258b439b9fd16230764aa7d369ee091fb0e8d8`)
  - `PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_2_REPORT.md`: `14,282` B (`1fb16899a2d001721af6e1226ff4452133f99f9fbdd25594174683554df0f5ac`)
- **Verification of Round 2 Report Line-Addition Claims:**
  - `test_calendar_domain.py`: Round 1 ended at `L923`; EOF is now `L1152` -> exact addition = **`+229` lines** (confirms claimed `+229`).
  - `test_calendar_registry.py`: Round 1 ended at `L724`; EOF is now `L746`, with `+2` import lines added at `L34–35` (`SyntheticCalendarIsolationError`, `create_fail_closed_unverified_calendar`) and `+20` test assertion lines appended at `L727–746` -> exact total = **`+22` lines** (confirms claimed `+22`).
  - `calendar.py`: Compared against `HEAD 1be69cb`, `git diff --stat` reports `1506 insertions(+), 52 deletions(-)`, spanning Steps 1A–4K-A, Round 1, and Round 2 combined. Exact Round-2-only isolation of `calendar.py` cannot be verified from Git alone because no pre-Round-2 commit exists; only the Round 2 report's `+81/-4` line claim (`L1499–1620`, `134` current lines in `_validate_missing_sessions_calendar` + `missing_exchange_sessions`) aligns cleanly with file mtime `18:57:35` and `L1499–1626`.

---

## 8. Remaining Risks & Exact Recommended Next Action

1. **Custom-Port Guarding (Non-Blocking for Production Repository Code, Recommended Quick Hardening):** If arbitrary third-party/test `ExchangeCalendarPort` subclasses may be passed into `missing_exchange_sessions`, optionally add 3 short assertions in `_validate_missing_sessions_calendar`:
   - `if not isinstance(summary, ExchangeCoverageSummary): raise CalendarCoverageError(...)`
   - `if normalize_exchange_code(summary.exchange) != exch: raise CalendarCoverageError(...)`
   - `if version_seq is not None and summary.version.version_seq != version_seq: raise RegistryNoActiveVersionError(...)`
2. **Untouched Out-of-Scope Items:** `AUD-MAJ-02` (`backtests.py`), `AUD-MAJ-03` (`schemas.py` / router provenance), `MOD-4KA-01..04`, and optional custom-port hardening in `paper_execution._validate_trading_session_for_order_or_fill` remain open as expected.
3. **Recommended Next Action:** Review whether to accept the 3 custom-port caveats under `CONDITIONAL PASS` (since `VersionedExchangeCalendar` and `SyntheticSampleCalendarAdapter` already enforce all three invariants internally and `214/214` tests pass), optionally apply the tiny custom-port assertion hardening above, and then authorize explicit Git checkpointing for Phase 4G-2 Steps 1A–4K-A + `AUD-MAJ-01` before proceeding to `AUD-MAJ-02` and `AUD-MAJ-03`.
