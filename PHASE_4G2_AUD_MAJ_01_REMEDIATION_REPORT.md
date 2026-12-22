# PHASE 4G-2 — `AUD-MAJ-01` CONTROLLED REMEDIATION REPORT

**Project:** LegendQuant AI (Antigravity Repository Only)  
**Workspace:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Remote:** `origin` -> `https://github.com/raghavpahune/legendquant-ai.git` (not pushed)  
**Active Calendar Version:** `v1` (`cal-v1-initial-unverified-seed`)  
**Candidate Versions (`v6–v10`):** Inactive (unchanged)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  
**Date:** `2026-12-21`

---

## 1. Executive Summary & Root Cause

Implemented the controlled remediation for **`AUD-MAJ-01`** as specified in [PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_INVESTIGATION.md), eliminating all calendar coverage fail-open paths on unverified/partial exchange sessions while preserving read-only inspection via `resolve_session(..., require_verified_windows=False)` and explicit `resolve_session_range(..., require_verified_windows=False)`.

### Root Cause
In `backend/app/market_data/calendar.py`, `VersionedExchangeCalendar.resolve_session_with_metadata` intentionally returns an `UNVERIFIED_WINDOW` override early when `require_verified_windows=False` (used by inspection callers to view unverified Muhurat entries like `BSE 2024-11-01` and `BSE 2026-11-08` inside `PARTIAL` years). Four operational paths failed to enforce verified windows and `CoverageStatus.COMPLETE`:

1. `ExchangeCalendarPort.is_timestamp_in_session` passed `require_verified_windows=False` for `"1d"` and `"1w"` queries (`require_windows = tf not in {"1d", "1w"}`) and returned `True` without checking `assert_windows_verified()` or `CoverageStatus.COMPLETE`. `is_indian_session_time` propagated this bypass directly.
2. `VersionedExchangeCalendar.resolve_session_range` (and `ExchangeCalendarPort` / `SyntheticSampleCalendarAdapter`) defaulted to `require_verified_windows=False` and passed a hardcoded `coverage_status=CoverageStatus.COMPLETE` into `_build_session_range_resolution`, causing ranges made of `UNVERIFIED_WINDOW` dates to claim `COMPLETE` with zero warnings.
3. `ExchangeCalendarPort.missing_trading_sessions` called `resolve_session_range` without `require_verified_windows=True` and returned unverified trading dates instead of failing closed.
4. `missing_exchange_sessions` rejected 1 timestamp via `resolve_session(..., require_verified_windows=True)` yet delegated `2+` timestamps (including `2+` timestamps falling on the same `UNVERIFIED_WINDOW` date) to `missing_trading_sessions`, silently returning `[]`; non-`1d` calls also bypassed calendar verification when `bar_times` belonged to an unverified date.
5. `validate_series_calendar` relied on `resolve_session(..., require_verified_windows=True)` without an explicit `assert_complete_coverage()` check at the validator boundary.

---

## 2. Files Changed

| File | Scope of Change |
|---|---|
| `backend/app/market_data/calendar.py` | Added `ResolvedExchangeSession.assert_complete_coverage()` (`L546`); fixed `ExchangeCalendarPort.is_timestamp_in_session` (`L727`) and `missing_trading_sessions` (`L694`); defaulted `resolve_session_range(..., require_verified_windows=True)` (`L673`, `L994`, `L1278`); added `_derive_range_coverage()` (`L1035`) and removed hardcoded `COMPLETE` in `_build_session_range_resolution` (`L1062`); unified `missing_exchange_sessions` (`L1499`); refactored `VersionedExchangeCalendar.is_trading_day` to reuse `assert_windows_verified()` + `assert_complete_coverage()` |
| `backend/app/services/market_data.py` | Added explicit `resolved_sess.assert_windows_verified()` and `resolved_sess.assert_complete_coverage()` (`L190-191`) in `validate_series_calendar` |
| `backend/tests/test_calendar_domain.py` | Added `test_aud_maj_01_unverified_window_and_partial_coverage_fail_closed_uniformly` and `test_aud_maj_01_custom_port_incomplete_coverage_rejected_before_is_open` |
| `backend/tests/test_calendar_registry.py` | Added `test_v1_seeded_unverified_window_fail_closed_across_all_entry_points` testing disposable Alembic `0007`-upgraded `v1` database |
| `PHASE_4G2_AUD_MAJ_01_REMEDIATION_REPORT.md` | Created this remediation and verification report |

Zero schema migrations, manifest edits, DB mutations, frontend changes, or unrelated module edits were made.

---

## 3. Exact Behavior Before vs. After

| Query / Operation | Behavior Before (`v1` / Partial Fixture) | Behavior After Remediation |
|---|---|---|
| `resolve_session("BSE", 2024-11-01 / 2026-11-08, require_verified_windows=False)` | Returns `UNVERIFIED_WINDOW`, `PARTIAL`, `is_unverified_window=True` | **Preserved** (`UNVERIFIED_WINDOW`, `PARTIAL`, `is_unverified_window=True`) |
| `resolve_session("BSE", 2024-11-01 / 2026-11-08, require_verified_windows=True)` | Raises `SessionWindowUnverifiedError` | **Preserved** (`SessionWindowUnverifiedError`) |
| `is_timestamp_in_session("BSE", ts, timeframe="1d" \| " 1D ")` on `2024-11-01` or `2026-11-08` | **Returned `True` (fail-open)** | **Raises `SessionWindowUnverifiedError`** |
| `is_timestamp_in_session("BSE", ts, timeframe="1w")` on `2024-11-01` or `2026-11-08` | **Returned `True` (fail-open)** | **Raises `SessionWindowUnverifiedError`** |
| `is_indian_session_time(ts, exchange="BSE", timeframe="1d" \| "1w", calendar=cal1)` | **Returned `True` (fail-open)** | **Raises `SessionWindowUnverifiedError`** |
| Custom `ExchangeCalendarPort` returning `is_open=False` with `coverage_status=PARTIAL` on `is_timestamp_in_session(..., "1d")` | **Returned `False` without checking coverage** | **Raises `CalendarCoverageError`** before inspecting `is_open` |
| `resolve_session_range("BSE", d, d)` (default) on `2024-11-01` or `2026-11-08` | **Defaulted `req=False`; returned `coverage_status=COMPLETE` and `warnings=()`** | **Defaults `require_verified_windows=True`; raises `SessionWindowUnverifiedError`** |
| `resolve_session_range("BSE", d, d, require_verified_windows=False)` on `2026-11-08` (`PARTIAL`) or `2025-10-21` (`UNVERIFIED`) | **Returned `coverage_status=COMPLETE`, `warnings=()`** | **Returns `coverage_status=PARTIAL` or `UNVERIFIED` with explicit warnings** (`"unverified_session_windows_in_range"`, `"incomplete_calendar_coverage:..."`) |
| `missing_trading_sessions("BSE", [], start_date=d, end_date=d)` on `2024-11-01` or `2026-11-08` | **Returned `[date(2024, 11, 1)]` / `[date(2026, 11, 8)]`** | **Raises `SessionWindowUnverifiedError`** |
| `missing_exchange_sessions([ts1], ...)` vs `missing_exchange_sessions([ts1, ts2], ...)` on same `UNVERIFIED_WINDOW` date (`1d`) | **1 ts raised; 2+ same-day ts returned `[]`** | **Both paths uniformly raise `SessionWindowUnverifiedError`** |
| `missing_exchange_sessions([ts], exchange="BSE", timeframe="5m", calendar=cal1)` | **Returned `[]` early without calendar verification** | **Raises `SessionWindowUnverifiedError`** (verified `COMPLETE` `"5m"` still returns `[]`) |
| `missing_exchange_sessions([ts], exchange="BSE", timeframe="5m")` (no calendar port) | **Returned `[]` early** | **Raises `CalendarCoverageError`** |
| Verified `COMPLETE` NSE/BSE historical days, closed holidays (`2026-01-15`), Muhurat (`2023-11-12`), & `SAMPLE` | Passed | **Preserved** (`COMPLETE`, empty `warnings`, expected `True`/`False`/`[]`) |

---

## 4. Regression Tests Added & Execution Results

All new regression tests use purely in-memory fixtures or disposable `tmp_path` SQLite databases upgraded via Alembic to `0007_phase4g2_calendar_registry`:

1. **`backend/tests/test_calendar_domain.py::test_aud_maj_01_unverified_window_and_partial_coverage_fail_closed_uniformly`** — verifies BSE `2024-11-01` and `2026-11-08` across `"1d"`, `" 1D "`, `"03:45:00Z"`, `"1w"`, `"5m"`, `is_indian_session_time`, `resolve_session_range`, `missing_trading_sessions`, `missing_exchange_sessions` (1 ts, 2 same-day ts, `"5m"`, and missing calendar), explicit inspection mode for `PARTIAL` and `UNVERIFIED` years, and `COMPLETE` Muhurat/holiday/normal regressions.
2. **`backend/tests/test_calendar_domain.py::test_aud_maj_01_custom_port_incomplete_coverage_rejected_before_is_open`** — verifies custom `ExchangeCalendarPort` returning `is_open=False` in `PARTIAL` year fails closed (`CalendarCoverageError`) across `is_timestamp_in_session`, `resolve_session_range`, `missing_trading_sessions`, `missing_exchange_sessions`, `validate_series_calendar`, and inspection mode.
3. **`backend/tests/test_calendar_registry.py::test_v1_seeded_unverified_window_fail_closed_across_all_entry_points`** — migrates a fresh disposable DB via Alembic (`0001`..`0007`), confirms `v1` active, preserves inspection mode, and verifies fail-closed enforcement across all entry points on actual seeded `v1` `BSE 2024-11-01` and `2026-11-08`.

### Recorded Test Commands & Outputs (Executed Post-Final-Edit)

| Suite | Exact Command | Result | Exit Code |
|---|---|---|---|
| Focused Calendar Suites (`domain`, `registry`, `consumer_integration`, `api`) | `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_domain.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_registry.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_consumer_integration.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_api.py -v` | **`33 passed, 1 warning`** (`test_calendar_domain.py`: 12, `test_calendar_registry.py`: 8, `test_calendar_consumer_integration.py`: 7, `test_calendar_api.py`: 6) | `0` |
| Full Backend Suite (All Test Modules) | `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests -q` | **`213 passed, 1 warning in 100.44s`** (zero failures, zero skips) | `0` |

*(Single warning is the pre-existing `StarletteDeprecationWarning` from `fastapi/testclient.py` regarding `httpx2`.)*

---

## 5. Full Verification & Integrity Matrix

| Check | Verified Evidence | Result |
|---|---|---|
| Runtime DB Hash & Size (`data/legendquant.db`) | `1,388,544` bytes; SHA-256 `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432` (identical before and after read-only inspection) | PASS (Untouched) |
| SQLite Integrity & FK Check | `PRAGMA integrity_check` -> `[('ok',)]`; `PRAGMA foreign_key_check` -> `[]` | PASS |
| Alembic & Active Registry State | `alembic_version`: `0007_phase4g2_calendar_registry`; active: `(1, 'alembic_0007_seed')` | PASS |
| Versions `v1–v10` Preservation | All 10 versions intact with exact original `manifest_sha256` hashes (`v1` active, `v2–v10` inactive) | PASS |
| Frozen Sample CSV (`data/sample/lqdemo_daily.csv`) | `2,227` bytes; SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` | PASS (Untouched) |
| Live Trading Kill-Switch | `live_order_routing_enabled()` -> `False` | PASS |
| Secret Scan on Edited Files | Scanned `calendar.py`, `market_data.py`, `test_calendar_domain.py`, `test_calendar_registry.py`; zero hardcoded secrets found | PASS |

---

## 6. Git Commit & Repository State

- **Current Branch / HEAD:** `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`).
- **Configured Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`.
- **Commit / Push Decision:** Before modifying code, preflight inspection established that Phases 4G-2 Steps 1A through 4K-A (`30` modified files including `backend/app/market_data/calendar.py` and `backend/app/services/market_data.py`, plus `36` untracked files/directories including calendar tests, migration `0007`, manifests, and reports) remained intentionally uncommitted on top of `1be69cb2cfe2f27311a18389514757b1bb90aa92`. After reporting this state via `ask_question`, the user explicitly directed: **implement and verify `AUD-MAJ-01` now without creating a Git commit yet while Steps 1A–4K-A remain uncommitted**.
- Consequently, **no Git commit was created and nothing was pushed to `origin`**. All `AUD-MAJ-01` edits sit cleanly in the working tree alongside the prior Phase 4G-2 changes for unified checkpointing after remaining audit items are closed.

---

## 7. Remaining Risks & Open Audit Items

1. **`AUD-MAJ-02` and `AUD-MAJ-03` remain OPEN:** Consistent with strict scope rules, neither `AUD-MAJ-02` nor `AUD-MAJ-03` was implemented or modified in this milestone.
2. **`MOD-4KA-01` through `MOD-4KA-04` remain untouched:** Minor/moderate Step 4K-A findings remain open until separately authorized.
3. **Inspection-mode `SessionRangeResolution.trading_dates`:** Explicit `resolve_session_range(..., require_verified_windows=False)` continues reflecting `resolved.is_open` inside `trading_dates` (necessary for non-destructive UI/audit inspection of `UNVERIFIED_WINDOW` overrides), now paired with honest `CoverageStatus.PARTIAL` / `CoverageStatus.UNVERIFIED` and explicit warnings (`"unverified_session_windows_in_range"`, `"incomplete_calendar_coverage:..."`). Operational callers (`missing_trading_sessions`, `missing_exchange_sessions`, `validate_series_calendar`, `is_timestamp_in_session`) fail closed regardless.
4. **Calendar Activation & Live Trading:** Seed `v1` remains active (real NSE/BSE daily/intraday operations continue failing closed across non-complete years) and `live_order_routing_enabled()` remains permanently `False`.
