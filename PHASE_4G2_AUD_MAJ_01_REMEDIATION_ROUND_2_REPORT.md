# PHASE 4G-2 — `AUD-MAJ-01` REMEDIATION ROUND 2 REPORT
## Fix Empty-Input Fail-Open Bypass in `missing_exchange_sessions()`

**Workspace:** `C:\Users\Lenovo\legendquant-ai` (Antigravity Repository Only)  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`  
**Active Calendar Version:** `v1` (`cal-v1-initial-unverified-seed`)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  
**Date:** `2026-12-21`

---

## Explicit Verdict: **`READY FOR INDEPENDENT RE-AUDIT`**

All five reproduced empty-input fail-open / synthetic-isolation failures from [PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_INDEPENDENT_REAUDIT.md) are resolved in `backend/app/market_data/calendar.py`, all focused and full backend suites pass (`46 passed` / `214 passed`), and all prior dirty-tree work, runtime database records, hashes, and kill-switches remain intact.

---

## 1. Root Cause

In [backend/app/market_data/calendar.py](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py), `missing_exchange_sessions()` returned early on empty `bar_times` whenever a `calendar` object was supplied (`calendar is not None`) without inspecting the adapter's identity, exchange compatibility, active registry state, or verified exchange coverage:

1. For `tf != "1d"`, `for dt in sorted(set(observed_dates)):` ran zero iterations on `observed_dates == []` and immediately returned `[]`.
2. For `tf == "1d"`, `if not observed_dates: return []` immediately returned `[]` before making any call on `calendar`.
3. Consequently, supplying an unverified `v1` calendar (`NSE`/`BSE`), an unseeded `create_fail_closed_unverified_calendar()`, an unverified custom `ExchangeCalendarPort`, `SyntheticSampleCalendarAdapter()` for `"NSE"`, or a real/unverified calendar for `"SAMPLE"` silently returned `[]` instead of failing closed or raising `SyntheticCalendarIsolationError` — contradicting the `calendar=None` path, which failed closed on empty input.
4. Additionally, `if exch == "SAMPLE":` with `calendar is None` returned `[]` before instantiating `SyntheticSampleCalendarAdapter` or checking `version_seq` isolation.

---

## 2. Corrected Validation Order

`missing_exchange_sessions()` now enforces strict identity/isolation first and verified-coverage validation second, without fabricating any date, session, or empty-range coverage:

1. **Normalize & parse inputs:** canonicalize `exch = normalize_exchange_code(exchange)`, `tf = timeframe.strip().lower()`, and `observed_dates = [normalize_market_datetime(ts).date() for ts in bar_times]`.
2. **When `calendar is not None` — validate identity & isolation first (`_validate_missing_sessions_calendar`):**
   - Reject `exch == "SAMPLE"` with any non-`SyntheticSampleCalendarAdapter` instance -> raises `SyntheticCalendarIsolationError` (runs **before** `_select_snapshot()`, preserving isolation parity even if the real calendar is unseeded).
   - Reject `exch != "SAMPLE"` with `SyntheticSampleCalendarAdapter` -> raises `SyntheticCalendarIsolationError`.
   - Call `summary = calendar.get_coverage_summary(exch, version_seq=version_seq)`: propagates `RegistryNoActiveVersionError` when unseeded/unknown `version_seq` and any port-level failure.
   - Re-verify `summary.version.calendar_mode` isolation (`SYNTHETIC_SAMPLE` strictly for `"SAMPLE"`, `VERIFIED_REGISTRY` required for `"NSE"`/`"BSE"`, rejecting `LEGACY_PRE_0007` or mismatched modes).
3. **When `calendar is not None` and `not observed_dates` (`1d` and non-`1d` alike):**
   - If `summary.max_verified_year is None` (zero `COMPLETE` verified years — e.g. `v1` NSE `unverified`, `v1` BSE `partial`, or unverified/empty custom ports), raise `CalendarCoverageError` with honest derived `coverage_status` (`unverified` vs `partial`), `version_seq`, `version_tag`, and `calendar_mode`.
   - Otherwise (exchange has compatible, verified `COMPLETE` coverage, or valid `"SAMPLE"`), return `[]` without inventing a synthetic session date.
4. **When `calendar is not None` and `observed_dates` is non-empty:** preserve the full Round 1 date-level fail-closed path (`resolve_session(..., require_verified_windows=True)` + `assert_windows_verified()` + `assert_complete_coverage()` for `tf != "1d"`, and `calendar.missing_trading_sessions(...)` for `tf == "1d"`).
5. **When `calendar is None`:**
   - `exch == "SAMPLE"`: instantiate `SyntheticSampleCalendarAdapter`, validate `sample_cal.get_coverage_summary("SAMPLE", version_seq=version_seq)` (rejects non-`None` `version_seq`), return `[]` on `tf != "1d" or not observed_dates`, or delegate to `missing_trading_sessions`.
   - `exch != "SAMPLE"`: fail closed with `CalendarCoverageError`.

---

## 3. Exact Implementation Changes

Files intentionally modified in Round 2 (strictly limited to `calendar.py` + calendar test files):

| File | Pre-Round-2 SHA-256 (Bytes) | Post-Round-2 SHA-256 (Bytes) | Round 2 Change Summary |
|---|---|---|---|
| `backend/app/market_data/calendar.py` | `78cad34e1a610b90cac9f6f806e917b472e5c0014c4819e103872015bec93d46` (`60,607` B) | `5dc6b97dcfeb4c9a0d0260b541b38305f263ec8350f6d2f9dfe1cf6c365fd180` (`64,251` B) | Added `_validate_missing_sessions_calendar()` (`L1499`) and updated `missing_exchange_sessions()` (`L1553`) (`+81/-4` lines) |
| `backend/tests/test_calendar_domain.py` | `5d3da459f0730763c72cd497d85b91b856a07f25f2e1384a4e19b236fa8e5473` (`40,491` B) | `5b69747d36905f34d89f5141de13fab759cd58d6bf53559a5669be0047ef4124` (`51,534` B) | Appended `test_aud_maj_01_round2_missing_exchange_sessions_empty_input_and_isolation` (`+229/-0` lines) |
| `backend/tests/test_calendar_registry.py` | `fd2404ccb40f25a0a7968683769156896a6891a75a90b1811efd114f8c728af8` (`32,494` B) | `c4c4e354a29bb14570e3d70094258b439b9fd16230764aa7d369ee091fb0e8d8` (`34,118` B) | Imported `SyntheticCalendarIsolationError`, `create_fail_closed_unverified_calendar`; extended `test_v1_seeded_unverified_window_fail_closed_across_all_entry_points` (`+22/-0` lines) |

*(Exact Round 2 `calendar.py` diff hunk: `L1499–L1620`, `115` unified-diff lines adding `_validate_missing_sessions_calendar` and updating `missing_exchange_sessions`; zero changes to any other function or file.)*

---

## 4. Regression Tests & Verification Suites

### New / Extended Regression Tests Added
1. `backend/tests/test_calendar_domain.py::test_aud_maj_01_round2_missing_exchange_sessions_empty_input_and_isolation` — tests empty inputs (`1d` & `5m`) on unverified NSE, partial BSE, unseeded real calendar, unverified/partial/empty/`LEGACY_PRE_0007` custom ports, `SyntheticSampleCalendarAdapter` on real NSE/BSE, real/unverified/custom ports on `SAMPLE`, unknown `version_seq`, `SAMPLE` + invalid `version_seq`, compatible verified calendars (`mixed_cal`, `sample_adapter`, `SAMPLE` with `calendar=None`), plus full non-empty parity & isolation assertions.
2. `backend/tests/test_calendar_registry.py::test_v1_seeded_unverified_window_fail_closed_across_all_entry_points` — verified against a fresh Alembic `0007`-migrated SQLite DB (`v1` active) for `NSE`/`BSE`/`SAMPLE` empty `bar_times` on both `"1d"` and `"5m"`.

### Actual Test Commands & Results (Post-Final-Edit)

| Command | Scope | Exit Code | Result |
|---|---|---|---|
| `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_domain.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_registry.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_consumer_integration.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_api.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_market_data_providers.py -v` | Focused calendar + provider suites (5 modules) | `0` | **`46 passed, 1 warning in 29.38s`** (`0 failed`, `0 skipped`) |
| `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests -q` | Full backend suite (all test modules) | `0` | **`214 passed, 1 warning in 127.80s`** (`0 failed`, `0 skipped`) |

*(Warning is the pre-existing `StarletteDeprecationWarning` emitted by `fastapi/testclient.py`.)*

---

## 5. Before / After Reproduction of All 5 Independent Audit Failures

All cases executed against an isolated Alembic `0007`-upgraded SQLite DB (`v1` active) and in-memory domain adapters without touching `data/legendquant.db`:

| Audit Case | Behavior Before Round 2 | Behavior After Round 2 |
|---|---|---|
| 1. `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=cal1)` | `OK: []` | **`EXC CalendarCoverageError`** (`error_code='calendar_coverage_incomplete'`, `coverage_status='unverified'`) |
| 2. `missing_exchange_sessions([], exchange="NSE", timeframe="5m", calendar=cal1)` | `OK: []` | **`EXC CalendarCoverageError`** (`error_code='calendar_coverage_incomplete'`, `coverage_status='unverified'`) |
| 3. `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=custom_unver)` | `OK: []` | **`EXC CalendarCoverageError`** (`error_code='calendar_coverage_incomplete'`, `coverage_status='unverified'`) |
| 4. `missing_exchange_sessions([], exchange="NSE", timeframe="1d", calendar=SyntheticSampleCalendarAdapter())` | `OK: []` | **`EXC SyntheticCalendarIsolationError`** (`error_code='synthetic_calendar_isolation_violation'`) |
| 5a. `missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d", calendar=unseeded)` | `OK: []` | **`EXC SyntheticCalendarIsolationError`** (`error_code='synthetic_calendar_isolation_violation'`) |
| 5b. `missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d", calendar=cal1)` | `OK: []` | **`EXC SyntheticCalendarIsolationError`** (`error_code='synthetic_calendar_isolation_violation'`) |
| 5c. `missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d", calendar=custom_unver)` | `OK: []` | **`EXC SyntheticCalendarIsolationError`** (`error_code='synthetic_calendar_isolation_violation'`) |
| Verified baseline: `missing_exchange_sessions([], exchange="SAMPLE", timeframe="1d", calendar=SyntheticSampleCalendarAdapter())` | `OK: []` | **`OK: []`** (preserved) |

---

## 6. Non-Empty Compatibility Results

Verified via `test_aud_maj_01_round2_missing_exchange_sessions_empty_input_and_isolation` and existing calendar/consumer/provider suites (`46/46` passed):
- Verified `COMPLETE` `NSE 1d` (`2024` holiday exclusion `2024-01-26` and missing weekday detection `2024-01-25`) -> intact.
- Incomplete `NSE 1d` (`CalendarCoverageError`) and unverified intraday window `NSE 5m` (`SessionWindowUnverifiedError`) -> intact.
- Valid `SAMPLE` series (`SyntheticSampleCalendarAdapter` and `calendar=None` + `holidays`) -> returns `[]`.
- Real exchange with `calendar=None` (`1d` / `5m` / `[]`) -> raises `CalendarCoverageError`.
- Empty vs non-empty cross-exchange isolation (`SAMPLE` vs real) -> raises `SyntheticCalendarIsolationError` identically on both.

---

## 7. Database, Frozen-Data, Calendar Activation & Trading-Safety Verification

| Check | Observed Evidence | Status |
|---|---|---|
| Runtime DB (`data/legendquant.db`) | `1,388,544` bytes; SHA-256 `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432` (unchanged); `PRAGMA integrity_check` = `ok`; `PRAGMA foreign_key_check` = `[]` | PASS |
| Alembic Revision | `0007_phase4g2_calendar_registry` | PASS |
| Calendar Versions & Activation | `v1` active (`alembic_0007_seed`); `v2–v10` inactive with identical `manifest_sha256` hashes | PASS |
| Frozen Sample CSV (`data/sample/lqdemo_daily.csv`) | `2,227` bytes; SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (unchanged) | PASS |
| Live Trading Kill-Switch | `live_order_routing_enabled()` -> `False` | PASS |
| Secret & Order-Routing Scan | `Select-String` across all 3 Round-2 edited files found zero secrets or broker/order-routing symbols | PASS |

---

## 8. Git State & Dirty-Tree Preservation Evidence

- **Branch / HEAD:** `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92` (zero commits, pushes, tags, resets, stashes, or history rewrites performed).
- **Working Tree Preservation:** All `30` modified files and `44` untracked files prior to this report (`45` including this report) from Phase 4G-2 Steps 1A–4K-A and `AUD-MAJ-01` Investigation / Round 1 / Re-Audit were preserved cleanly; only `calendar.py`, `test_calendar_domain.py`, and `test_calendar_registry.py` received scoped Round 2 edits, while unrelated dirty-tree files (including `services/market_data.py`, `paper_execution.py`, `backtests.py`, `schemas.py`, `0007_phase4g2_calendar_registry.py`, and all candidate manifests/reports) remained untouched. The tree remains intentionally uncommitted pending milestone checkpoint governance.

---

## 9. Remaining Limitations

1. **Out-of-Scope Open Items:** `AUD-MAJ-02` (`backtests.py`), `AUD-MAJ-03` (`schemas.py` / router provenance), `MOD-4KA-01..04`, and optional custom-port hardening in `paper_execution._validate_trading_session_for_order_or_fill` remain untouched as required.
2. **Mixed Verified/Unverified Real Calendars on Empty Input:** When `bar_times == []` and a real exchange calendar contains at least one `COMPLETE` year alongside a future `UNVERIFIED` year (such as `v6` NSE `2023–2025 complete` + `2026 unverified`), `missing_exchange_sessions([], ...)` treats the exchange as having verified coverage (`max_verified_year is not None`) and returns `[]`, while rejecting any unverified date once timestamps are supplied.
3. **Inspection-mode `SessionRangeResolution.trading_dates`:** Unchanged from Round 1 (`resolve_session_range(..., require_verified_windows=False)` preserves `is_open` inspection semantics paired with honest `PARTIAL`/`UNVERIFIED` coverage and warnings).
4. **Calendar Activation & Live Trading:** Seed `v1` remains active (`NSE`/`BSE` operational paths continue failing closed) and live order routing remains permanently `False`.

---

## 10. Next Step

Ready for independent re-audit of **AUD-MAJ-01 Remediation Round 2**. Stopping cleanly without committing, pushing, or starting `AUD-MAJ-02`/`AUD-MAJ-03`.
