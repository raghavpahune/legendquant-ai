# PHASE 4G-2 — AUD-MAJ-01 REMEDIATION ROUND 3 REPORT

**Status:** `READY FOR INDEPENDENT RE-AUDIT`  
**Repository:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline / Current HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`  
**Scope:** Hardening custom `ExchangeCalendarPort` summary and version identity contract validation in `missing_exchange_sessions()` / `_validate_missing_sessions_calendar()` strictly per `PHASE_4G2_AUD_MAJ_01_ROUND_2_INDEPENDENT_REAUDIT.md`.

---

## 1. Executive Summary

AUD-MAJ-01 Round 3 closes the four remaining custom `ExchangeCalendarPort` contract-validation weaknesses in [`backend/app/market_data/calendar.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py) before any empty-input (`[]`) or date-scoped path can return:

1. **Summary Exchange Identity Mismatch:** A custom port returning a `COMPLETE` `ExchangeCoverageSummary` for `"BSE"` when asked for `"NSE"` is rejected with `CalendarCoverageError` (`expected_exchange="NSE"`, `returned_exchange="BSE"`), and crossing the `"SAMPLE"` boundary raises `SyntheticCalendarIsolationError`.
2. **Version Identity Mismatch:** When `version_seq` is requested for a real exchange, `_validate_missing_sessions_calendar` validates both `summary.version.version_seq` and `calendar.get_version_identity(version_seq=version_seq)` against the requested `version_seq` (raising `RegistryNoActiveVersionError` with `error_code="calendar_version_not_found"` on mismatch) and rejects disagreement between `get_version_identity()` and `summary.version` with `CalendarCoverageError`.
3. **Null Coverage / Null Identity Returns:** `get_coverage_summary()` or `get_version_identity()` returning `None` (or a non-port `calendar` object lacking required methods) raises `CalendarCoverageError` instead of leaking raw `AttributeError`.
4. **Duck-Typed / Malformed Summary Objects:** Fake `SimpleNamespace` summaries and bypassed/corrupt `ExchangeCoverageSummary` or `CalendarVersionIdentity` objects (e.g., list instead of `tuple` for `yearly_coverage`, non-`ExchangeCoverageMetadata` entries, duplicate years, mismatched entry exchange, invalid `year`, `bool` `version_seq`, invalid dates) are rejected with `CalendarCoverageError`.

No unrelated files were modified, no Git operations (`commit`, `push`, `tag`, `reset`, `stash`, `checkout`, `clean`) were run, `data/legendquant.db` and `data/sample/lqdemo_daily.csv` remain byte-for-byte unchanged, and live order routing remains permanently disabled.

---

## 2. Modified & Created Files

Only the three files authorized for Round 3 were modified or created:

| File | Action | Pre-Round-3 Size / Lines / SHA-256 | Post-Round-3 Size / Lines / SHA-256 |
| :--- | :--- | :--- | :--- |
| [`backend/app/market_data/calendar.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py) | Modified (`+339 / -17`) | `64,251` B / `1,633` lines<br>`5dc6b97dcfeb4c9a0d0260b541b38305f263ec8350f6d2f9dfe1cf6c365fd180` | `79,227` B / `1,955` lines<br>`66a3676f994004fd138cd17a2f7a67914f138ccc03cd50b0a14156ad6eedcaf5` |
| [`backend/tests/test_calendar_domain.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_domain.py) | Modified (`+330 / -0`) | `51,534` B / `1,152` lines<br>`5b69747d36905f34d89f5141de13fab759cd58d6bf53559a5669be0047ef4124` | `66,774` B / `1,482` lines<br>`abe92062c78fe98a22b156e420e7434a78daeff664b10d47a0415a87fc2442bb` |
| [`PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md) | Created | — | Computed and recorded after finalization |

Round 3 diff hunks in [`backend/app/market_data/calendar.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py):
- `@@ -1496,6 +1496,258 @@`
- `@@ -1503,7 +1755,7 @@`
- `@@ -1521,31 +1773,101 @@`

---

## 3. Implementation Details

In [`backend/app/market_data/calendar.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py), the Round 3 validation layer introduces two contract helpers used by `_validate_missing_sessions_calendar`:

1. `_validate_version_identity_contract(identity, *, role, exch, requested_version_seq)`
   - Requires `isinstance(identity, CalendarVersionIdentity)`.
   - Validates `isinstance(identity.calendar_mode, CalendarMode)` and non-empty string `version_tag`.
   - Rejects `bool` / non-`int` / `< 1` `version_seq`, enforces non-`None` integer `version_seq >= 1` for `CalendarMode.VERIFIED_REGISTRY`, and verifies `manifest_sha256` type (`None` or `str`).
2. `_validate_coverage_summary_contract(raw_summary, *, exch, requested_version_seq)`
   - Requires `isinstance(raw_summary, ExchangeCoverageSummary)`.
   - Validates `summary.version` via `_validate_version_identity_contract`.
   - Validates `summary.exchange` is a `str`, normalizes via `normalize_exchange_code`, raises `SyntheticCalendarIsolationError` across the `SAMPLE` boundary, and raises `CalendarCoverageError` if `summary_exch != exch`.
   - Enforces `summary.yearly_coverage` is a `tuple` of `ExchangeCoverageMetadata` items whose normalized `exchange == exch`, `year` is a non-`bool` `int` in `[1990, 2100]` without duplicates, `coverage_status` is a `CoverageStatus`, and optional `coverage_start_date`/`coverage_end_date` are `date` (not `datetime`) values within `year` with `start <= end`.
3. `_validate_missing_sessions_calendar(calendar, *, exch, raw_exchange, version_seq)`
   - Preserves upfront `SAMPLE` vs non-`SAMPLE` adapter isolation.
   - Verifies callable `get_coverage_summary` and `get_version_identity` methods before invoking them.
   - Validates `raw_summary` via `_validate_coverage_summary_contract` and preserves `CalendarMode` isolation checks.
   - Rejects real-exchange `version_seq` mismatches on both `summary.version.version_seq` and `calendar.get_version_identity(version_seq=version_seq).version_seq` with `RegistryNoActiveVersionError(error_code="calendar_version_not_found")`.
   - Rejects `identity != summary.version` with `CalendarCoverageError`.

Because `_validate_missing_sessions_calendar` executes before both the empty-input branch and non-empty `1d`/`5m` branches in `missing_exchange_sessions()`, all custom-port contract failures are caught uniformly on both empty and non-empty inputs.

---

## 4. Before / After Reproduction Results

| Weakness | Pre-Fix Behavior | Post-Fix Behavior |
| :--- | :--- | :--- |
| 1. `NSE` request receiving `BSE` summary | `OK: []` | `CalendarCoverageError(code=calendar_coverage_incomplete): Calendar coverage summary exchange 'BSE' does not match requested exchange 'NSE'.` |
| 2. Requested `version_seq=999` receiving `version_seq=42` summary | `OK: []` | `RegistryNoActiveVersionError(code=calendar_version_not_found): Calendar coverage summary version_seq=42 does not match requested version_seq=999 for 'NSE'.` |
| 3. `get_coverage_summary()` returning `None` | `AttributeError(code=None): 'NoneType' object has no attribute 'version'` | `CalendarCoverageError(code=calendar_coverage_incomplete): Calendar returned invalid coverage summary type 'NoneType' for 'NSE'.` |
| 4. Duck-typed `SimpleNamespace` summary | `OK: []` | `CalendarCoverageError(code=calendar_coverage_incomplete): Calendar returned invalid coverage summary type 'SimpleNamespace' for 'NSE'.` |

---

## 5. Regression Test Coverage & Verification Runs

Added `test_aud_maj_01_round3_custom_port_summary_and_version_contract` in [`backend/tests/test_calendar_domain.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/tests/test_calendar_domain.py) exercising public `missing_exchange_sessions()` directly across all 10 Round 3 test cases:

1. Summary exchange mismatch (`NSE` -> `BSE` on `[]` and non-empty bar, `1d`/`5m`; plus `NSE` -> `SAMPLE` `SyntheticCalendarIsolationError`).
2. Version identity mismatch (`version_seq=999` -> `42` on `[]` and non-empty bar, `1d`/`5m`; `get_version_identity()` tag/version disagreement against `summary.version`).
3. `None` returns (`get_coverage_summary() -> None`, `get_version_identity() -> None`, and non-port object `"not-a-calendar"`).
4. Duck-typed `SimpleNamespace` summary and bypassed `ExchangeCoverageSummary` / `CalendarVersionIdentity` instances (`list` instead of `tuple`, invalid element type, duplicate year, mismatched item exchange, `bool` `version_seq`).
5. Valid custom `COMPLETE` port matching `exchange="NSE"` and `version_seq=42` returning `[]` across `1d` and `5m`.
6. Built-in `VersionedExchangeCalendar` with `COMPLETE` NSE 2024 returning `[]` on empty input across `1d` and `5m`.
7. Built-in `VersionedExchangeCalendar` `UNVERIFIED` and `PARTIAL` empty-input fail-closed checks verifying exact `error_code == "calendar_coverage_incomplete"` and `coverage_status` (`UNVERIFIED` / `PARTIAL`), plus unseeded `create_fail_closed_unverified_calendar()` raising `RegistryNoActiveVersionError`.
8. Both `1d` and `5m` timeframes covered across all custom and built-in checks.
9. `SyntheticSampleCalendarAdapter` `SAMPLE` isolation on empty and non-empty inputs and cross-exchange contamination.
10. Non-empty `COMPLETE` NSE `1d` compatibility (`2024-01-24`..`2024-01-29` with `2024-01-26` `CLOSED_HOLIDAY` override returning `["2024-01-25"]`).

### Executed Pytest Runs (Post-Final-Edit)

1. **Focused Calendar & Provider Suite:**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_domain.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_registry.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_consumer_integration.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_api.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_market_data_providers.py -v`
   - Result: `47 passed, 1 warning in 29.59s` (`exit code 0`; zero failures, zero skips).
2. **Full Backend Regression Suite:**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests -ra`
   - Result: `215 passed, 1 warning in 111.07s (0:01:51)` (`exit code 0`; zero failures, zero skips; single warning is upstream `StarletteDeprecationWarning` from `.venv\Lib\site-packages\fastapi\testclient.py:1`).

---

## 6. Database, Safety, and Git Integrity Verification

- **Database File:** `data/legendquant.db` (`1,388,544` bytes) — SHA-256 `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432` (unchanged from baseline).
- **SQLite Integrity & Foreign Keys:** `PRAGMA integrity_check` = `[('ok',)]`; `PRAGMA foreign_key_check` = `[]`.
- **Alembic Head:** `alembic_version` = `[('0007_phase4g2_calendar_registry',)]`.
- **Calendar Registry State:**
  - `calendar_registry_state`: `(1, 1, 'alembic_0007_seed', '2026-12-20 07:30:00.000000', 'Initial migration 0007 seed (NSE unverified, BSE partial)')` — `v1` (`cal-v1-initial-unverified-seed`) remains active.
  - Candidate versions `v2–v10` (`nse-cm-2023-candidate-v1`, `nse-cm-2024-candidate-v1`, `nse-cm-2025-candidate-v1`, `nse-cm-2023-candidate-v2`, `nse-cm-2023-2025-consolidated-v1`, `bse-eq-2023-candidate-v1`, `bse-eq-2024-candidate-v1`, `bse-eq-2025-candidate-v1`, `nse-bse-2023-2025-consolidated-v1`) remain inactive.
- **Frozen Sample Dataset:** `data/sample/lqdemo_daily.csv` (`2,227` bytes) — SHA-256 `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (unchanged).
- **Live Trading Disabled:** `live_order_routing_enabled()` evaluated to `False` across `app.execution.live_disabled`, `app.api.routers.calendar`, `app.api.routers.health`, `app.api.routers.portfolio`, `app.services.orders`, `app.services.paper_execution`, and `app.services.paper_workflow`.
- **Secret & Order-Routing Scan:** Zero secret or order-routing keyword matches (`API_TOKEN`, `SECRET`, `PASSWORD`, `KITE_`, `UPSTOX_`, `ANGEL_`, `place_order`, `live_order`) in the Round 3 diff regions of `calendar.py` and `test_calendar_domain.py`.
- **Git State:** Baseline `master @ 1be69cb2cfe2f27311a18389514757b1bb90aa92` had `30` modified and `46` untracked (`git ls-files --others --exclude-standard`) files; post-edit state preserved `30` modified files and added only this report as an untracked file (`47` untracked via `git ls-files --others --exclude-standard`). No commits, tags, pushes, stashes, resets, or cleanups were performed; temporary diff folder `%TEMP%\lq_r3_pre` was cleaned up (`TEMP_CLEANUP=OK`).

**READY FOR INDEPENDENT RE-AUDIT.**
