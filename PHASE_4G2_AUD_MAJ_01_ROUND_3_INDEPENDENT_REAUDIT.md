# PHASE 4G-2 — `AUD-MAJ-01` ROUND 3 INDEPENDENT RE-AUDIT REPORT

**Mode:** Strictly READ-ONLY Independent Re-Audit (No Code/Test/DB/Git Modifications)  
**Workspace:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Baseline HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92` (`docs(research): finalize open-source component audit and integration roadmap`)  
**Remote:** `origin -> https://github.com/raghavpahune/legendquant-ai.git`  
**Remediation Report Audited:** [`PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md)  
**Active Calendar Version:** `v1` (`cal-v1-initial-unverified-seed`)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  
**Audit Date:** `2026-12-21`

---

## 1. Executive Verdict: **`PASS`**

All four custom `ExchangeCalendarPort` contract-validation weaknesses identified in [`PHASE_4G2_AUD_MAJ_01_ROUND_2_INDEPENDENT_REAUDIT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_ROUND_2_INDEPENDENT_REAUDIT.md) are **verified fixed** in [`backend/app/market_data/calendar.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py) across both empty (`[]`) and non-empty timestamps and across both `1d` and `5m` timeframes.

Legitimate custom `ExchangeCalendarPort` implementations (both `ABC` subclasses and duck-typed structural ports), clean domain subclasses, `VersionedExchangeCalendar`, `SyntheticSampleCalendarAdapter`, exchange aliases (`BOM`/`NSE_EQ`/`NFO`), custom-port exception propagation, and all production callers work with **zero false rejections**, and all `47` focused tests + `215` full backend tests pass cleanly.

**Non-Blocking Observations & Advisory Maintainability Findings (Do Not Block `PASS`):**
1. **Maintainability / Code Bloat (§5):** The `+339 / -17` line addition (`370` lines across three validation helpers protecting `77`-line `missing_exchange_sessions`) is disproportionate, duplicates constructor invariants already enforced by `CalendarVersionIdentity.__post_init__` / `ExchangeCoverageMetadata.__post_init__` / `ExchangeCoverageSummary.__post_init__`, and repeats ~25 explicit `CalendarCoverageError(...)` raise blocks.
2. **Artificial `object.__new__` Bypass Partial-Date Gap (§4 #11):** Because `_validate_coverage_summary_contract` manually re-implements half of `ExchangeCoverageMetadata.__post_init__`, it omits `(coverage_start_date is None) != (coverage_end_date is None)` and non-`None` date / `annual_circular_id` enforcement on `COMPLETE` records when `ExchangeCoverageMetadata` is forged via `object.__new__` (`start=date, end=None` or `COMPLETE` with `None` dates cannot happen through normal dataclass construction).
3. **Hostile Subclass Overrides (§4 #12):** Clean domain subclasses pass without false rejection, while adversarial subclasses that override `@property max_verified_year` on `ExchangeCoverageSummary` or `__eq__` on `CalendarVersionIdentity` can subvert those two comparisons.
4. **Generic Contract Error Code & Dirty Tree Attribution (§4 / §8):** Non-version contract errors (`None`, `SimpleNamespace`, exchange mismatch, `identity != summary.version`) reuse default `error_code="calendar_coverage_incomplete"` rather than a distinct contract-violation error code, and pre-existing Phase 4G-2 work remains uncommitted (`30` modified files) pending explicit Git checkpointing.

---

## 2. Independent Reproduction of Four Original Weaknesses (§3)

Fresh standalone probes (`ProbeCustomPort(ExchangeCalendarPort)`) were executed outside the author's test suite against empty (`[]`) and non-empty (`["2024-01-25T09:15:00+05:30"]`) inputs across both `"1d"` and `"5m"` (`16` combinations):

| Weakness | Probe Case | Timeframes & Inputs Tested | Independently Observed Result | Status |
| :--- | :--- | :--- | :--- | :--- |
| **3A. Exchange mismatch** | `exchange="NSE"`, custom port returns `COMPLETE` `ExchangeCoverageSummary(exchange="BSE", ...)` | `1d`/`5m` × `[]`/non-empty (`4` calls) | `CalendarCoverageError(code='calendar_coverage_incomplete', details={'expected_exchange': 'NSE', 'returned_exchange': 'BSE'})` | **PASS (FIXED)** |
| **3B. Version mismatch** | `exchange="NSE"`, `version_seq=999`, custom port ignores argument & returns `v42` | `1d`/`5m` × `[]`/non-empty (`4` calls) | `RegistryNoActiveVersionError(code='calendar_version_not_found', details={'requested_version_seq': 999, 'returned_version_seq': 42})` | **PASS (FIXED)** |
| **3C. Missing summary** | `get_coverage_summary()` returns `None` | `1d`/`5m` × `[]`/non-empty (`4` calls) | `CalendarCoverageError(code='calendar_coverage_incomplete', details={'actual_type': 'NoneType', 'expected_type': 'ExchangeCoverageSummary'})` (no `AttributeError`) | **PASS (FIXED)** |
| **3D. Duck-typed summary** | `get_coverage_summary()` returns `SimpleNamespace(exchange="NSE", ...)` | `1d`/`5m` × `[]`/non-empty (`4` calls) | `CalendarCoverageError(code='calendar_coverage_incomplete', details={'actual_type': 'SimpleNamespace', 'expected_type': 'ExchangeCoverageSummary'})` | **PASS (FIXED)** |

All `16` fresh weakness probes rejected fail-closed before returning `[]` or propagating raw attribute/type errors.

---

## 3. Challenge Probes Across All 17 Edge Cases & Compatibility (§4)

Inspected [`calendar.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py) (`L395–495`, `L1495–1955`), all `ExchangeCalendarPort` implementations (`VersionedExchangeCalendar`, `SyntheticSampleCalendarAdapter`), and production callers (`services/market_data.py:L745,758,1027`, `services/calendar_registry.py:L750–845`, `services/calendar_ingestion.py:L1962`), and executed fresh adversarial probes:

| # | Challenge Case | Actual Observed Behavior | Verdict |
| :--- | :--- | :--- | :--- |
| **1** | Valid custom `ExchangeCalendarPort` (ABC subclass **and** duck-typed `DuckCustomPort` with `get_version_identity`/`get_coverage_summary`) matching identity & summary (`version_seq=42`) | Accepted cleanly (`[]` on empty `1d` & `5m`; `['2024-01-25']` on non-empty `1d`, `[]` on `5m`) — **zero false rejection** | **PASS** |
| **2** | Valid custom port with `COMPLETE` coverage + empty `[]` timestamps | Returns `[]` cleanly (`1d` & `5m`) without fabricating trading days | **PASS** |
| **3** | `PARTIAL`, `UNVERIFIED`, and empty `yearly_coverage=()` summaries; plus mixed `(2024 COMPLETE, 2025 UNVERIFIED)` | `PARTIAL`/`UNVERIFIED`/empty `()` raise `CalendarCoverageError` (`partial`/`unverified`); mixed `(2024 COMPLETE, 2025 UNVERIFIED)` returns `[]` on empty `[]` and fails closed (`SessionWindowUnverifiedError`) on non-empty `2025` `5m` bars | **PASS** |
| **4** | Missing active version (`create_fail_closed_unverified_calendar()`) | Raises `RegistryNoActiveVersionError(code='calendar_no_active_version')` | **PASS** |
| **5** | Wrong requested `version_seq=999` on `VersionedExchangeCalendar` & custom port | Raises `RegistryNoActiveVersionError(code='calendar_version_not_found')` | **PASS** |
| **6** | Identity vs summary disagreement (`version_tag`, `version_seq`, `calendar_mode`, `manifest_sha256` mismatch, plus `LEGACY_PRE_0007`) | Raises `CalendarCoverageError` (`details` includes identity vs summary mismatch fields) / `RegistryNoActiveVersionError` (`version_seq` mismatch) | **PASS** |
| **7** | Malformed `yearly_coverage` (`list`, `set`, `None`, `str` via `object.__new__`) | All 4 raise `CalendarCoverageError(code='calendar_coverage_incomplete', details={'actual_type': ..., 'expected_type': 'tuple'})` | **PASS** |
| **8** | Duplicate or out-of-range years (`1989`, `2101`, `bool True`, `'2024'`, duplicate `2024`) | All 5 raise `CalendarCoverageError` (`index`/`year` or `duplicate_year`) | **PASS** |
| **9** | Invalid `coverage_status` (plain string `'complete'`, `None`, `int 1` via `object.__new__`) | All 3 raise `CalendarCoverageError` (`CoverageStatus` isinstance check rejects plain `str` `'complete'` cleanly) | **PASS** |
| **10** | Invalid metadata objects (`SimpleNamespace`, `dict` inside `yearly_coverage`) | Raises `CalendarCoverageError` (`actual_type` reported) | **PASS** |
| **11** | Malformed optional date fields (`datetime` instead of `date`, `2023` in `2024`, `start > end`, `'2024-01-01'` `str`, **and** `object.__new__` `(start=date, end=None)` / `COMPLETE` `dates=None`) | `datetime`, wrong year, `start > end`, `str` all raise `CalendarCoverageError`; **note:** `object.__new__`-bypassed `ExchangeCoverageMetadata` with `(start=date, end=None)` or `COMPLETE` + `dates=None` returned `[]` because those 2 `__post_init__` checks were omitted (impossible via normal constructors) | **PASS (with minor `object.__new__` caveat)** |
| **12** | Subclasses of `CalendarVersionIdentity`, `ExchangeCoverageMetadata`, `ExchangeCoverageSummary` | **Legitimate subclasses** pass without false rejection (`4.12a => OK: []`); **hostile** subclasses overriding `@property max_verified_year` (`4.12b`) or `__eq__` (`4.12c`) returned `[]` | **PASS (zero false rejections; minor hostile-subclass caveat)** |
| **13** | Frozen / immutable domain objects (`CalendarVersionIdentity` etc.) | Verified immutable (`FrozenInstanceError`) and Round 3 reads attributes without attempting mutation | **PASS** |
| **14** | Exceptions raised inside custom ports (`RuntimeError`, `ValueError`, `RegistryUnavailableError`) | Propagated cleanly unchanged — never swallowed by `_validate_missing_sessions_calendar` | **PASS** |
| **15** | `SAMPLE` and real-exchange boundaries (`NSE`, `BSE`, `BOM` -> `BSE`, `NSE_EQ`/`NFO` -> `NSE`, `SAMPLE`) | Exchange aliases accepted consistently; real-on-`SAMPLE`, `SAMPLE`-on-real, real port with `SYNTHETIC_SAMPLE` mode all raise `SyntheticCalendarIsolationError` | **PASS** |
| **16** | `1d` and `5m` timeframes across paths | Verified symmetric fail-closed validation on both `1d` and `5m` | **PASS** |
| **17** | Empty and non-empty timestamp paths (including `calendar=None`) | Both paths execute `_validate_missing_sessions_calendar` before any `if not observed_dates` or `tf != "1d"` branch; `calendar=None` allows `SAMPLE` and fails closed on NSE/BSE | **PASS** |

### Custom-Port Compatibility & Caller Impact Analysis

- All existing domain stubs (`_PartialClosedStubPort`, `_UnverifiedCustomPort`) and production adapters (`VersionedExchangeCalendar`, `SyntheticSampleCalendarAdapter`) satisfy both structural methods and `ExchangeCoverageSummary`/`CalendarVersionIdentity` contracts and pass all tests without modification.
- Checking `callable(getattr(..., "get_coverage_summary", None))` and `callable(getattr(..., "get_version_identity", None))` instead of strict `isinstance(calendar, ExchangeCalendarPort)` ensures legitimate duck-typed custom ports work cleanly without false rejection.
- Production callers in [`backend/app/services/market_data.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/services/market_data.py) (`L745`, `L758` in `get_data_coverage`, and `L1027` in `ingest_from_provider`) pass pinned `SyntheticSampleCalendarAdapter` or `VersionedExchangeCalendar` instances with matching `exchange` and `version_seq` and remain 100% compatible.

---

## 4. Critical Maintainability Assessment of the `+339`-Line Implementation (§5)

Measured exact source footprint in [`backend/app/market_data/calendar.py`](file:///C:/Users/Lenovo/legendquant-ai/backend/app/market_data/calendar.py):
- `_validate_version_identity_contract`: `L1499–1564` (`66` lines)
- `_validate_coverage_summary_contract`: `L1567–1748` (`182` lines)
- `_validate_missing_sessions_calendar`: `L1751–1872` (`122` lines)
- `missing_exchange_sessions`: `L1875–1951` (`77` lines)

**Critical Findings (Advisory — Do Not Refactor Now):**
1. **Disproportionate Size (`+339 / -17` lines):** `370` lines of validation helpers guard a `77`-line caller (`missing_exchange_sessions`) — nearly `5×` larger than the protected function itself.
2. **Helper Responsibilities:** The 3-way split (identity -> summary -> port/version coordination) has clear naming and shallow nesting (`<= 2`), which matches codebase readability standards.
3. **Duplicated Constructor Validation:** `_validate_version_identity_contract` and `_validate_coverage_summary_contract` re-check dataclass invariants already enforced by `__post_init__` (`year` bounds, `exchange` equality, `date.year == year`, `start <= end`, non-empty `version_tag`), while missing two existing `ExchangeCoverageMetadata.__post_init__` rules (`(start is None) == (end is None)` and `COMPLETE` non-`None` dates/circular ID) when `__post_init__` is bypassed via `object.__new__`.
4. **Repetitive Exception Boilerplate (~25 identical 7-line `raise CalendarCoverageError(...)` blocks):** Almost ~200 lines are repeated keyword arguments (`exchange=exch, version_seq=..., version_tag=..., calendar_mode=..., details={...}`).
5. **Conventions & Exception Semantics:** Exception classes (`CalendarCoverageError`, `RegistryNoActiveVersionError(error_code="calendar_version_not_found")`, `SyntheticCalendarIsolationError`) are semantically right. However, generic structural violations (`None`, `SimpleNamespace`, exchange mismatch, identity/summary mismatch) emit default `error_code="calendar_coverage_incomplete"` instead of a dedicated code like `"calendar_contract_violation"`.
6. **Simpler Safe Design (~50–70 lines, Recommended for Future Cleanup Only):**
   - Extract a single `_raise_coverage_contract_error(message, *, exch, version, details=...)` helper to eliminate ~200 lines of duplicated raise boilerplate.
   - Delegate field invariant checks to shared `.validate_invariants()` methods invoked by both dataclass `__post_init__` and runtime contract validation (zero drift, closing the `object.__new__` date-pair gap automatically).
   - Compare identity tuples `(identity.version_seq, identity.version_tag, identity.calendar_mode, identity.manifest_sha256)` rather than `identity != version`, and derive `has_complete = any(c.is_complete for c in summary.yearly_coverage)` directly from the validated tuple rather than `summary.max_verified_year`.

---

## 5. Independent Regression & Full Backend Test Results (§6)

Both suites were executed independently on the unchanged workspace:

1. **Five Focused Calendar & Provider Modules:**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_domain.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_registry.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_consumer_integration.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_calendar_api.py C:\Users\Lenovo\legendquant-ai\backend\tests\test_market_data_providers.py -v`
   - Exit Code: `0`
   - Result: **`47 passed, 1 warning in 34.79s`** (`0` failed, `0` skipped; includes `test_aud_maj_01_round3_custom_port_summary_and_version_contract`).
2. **Full Backend Regression Suite:**
   - Command: `C:\Users\Lenovo\legendquant-ai\.venv\Scripts\python.exe -m pytest C:\Users\Lenovo\legendquant-ai\backend\tests -ra`
   - Exit Code: `0`
   - Result: **`215 passed, 1 warning in 127.91s (0:02:07)`** (`215` collected across 33 modules, `0` failed, `0` skipped).
3. **Warning Note:** Single pre-existing upstream warning: `StarletteDeprecationWarning` in `.venv\Lib\site-packages\fastapi\testclient.py:1` (`Using httpx with starlette.testclient is deprecated; install httpx2 instead.`).

---

## 6. Safety & Data Integrity Verification (§7)

| Verification Check | Observed Evidence | Status |
| :--- | :--- | :--- |
| `live_order_routing_enabled()` | Returns `False` (`app.execution.live_disabled`) | **PASS** |
| Order routing / secrets scan | Zero secret literals or live order-routing calls in Round 3 additions | **PASS** |
| Runtime DB SHA-256 (`data/legendquant.db`) | `1,388,544` B — `84f4c1db08df44fc1f03b9bb59efdcfd344c4814bce5179c015560739985e432` (exact match) | **PASS** |
| Frozen CSV SHA-256 (`data/sample/lqdemo_daily.csv`) | `2,227` B — `f99f2cc0379740a42178cfa56464ad95d6f900af83d5091a93831bfa63c53f09` (exact match) | **PASS** |
| SQLite integrity & FKs | `PRAGMA integrity_check` = `[('ok',)]`; `PRAGMA foreign_key_check` = `[]` | **PASS** |
| Alembic & registry state | `0007_phase4g2_calendar_registry`; `active_version_seq=1` (`alembic_0007_seed`); `10` versions (`v1–v10`) | **PASS** |
| Runtime instruments & candles | Only `(id='428f7c91-686c-4f09-9e60-a255e57d8e4f', symbol='LQDEMO', exchange='SAMPLE')` with `26` `SAMPLE` candles; zero real `NSE`/`BSE` records | **PASS** |

---

## 7. Git & Workspace Preservation Reconciliation (§8)

Initial snapshot vs post-deliverable workspace state (captured verbatim via Python SHA-256 + `git` checks):

- **Branch & HEAD:** `master` @ `1be69cb2cfe2f27311a18389514757b1bb90aa92` (unchanged).
- **Remotes & Stashes:** `origin -> https://github.com/raghavpahune/legendquant-ai.git` (`fetch`/`push`), `STASHES=''` (unchanged).
- **Modified Tracked Files (`30` before == `30` after; `MOD_MISMATCHES=[]`):**
  - Round 3 files preserved byte-for-byte throughout audit:
    - `backend/app/market_data/calendar.py`: `79,227` B (`66a3676f994004fd138cd17a2f7a67914f138ccc03cd50b0a14156ad6eedcaf5`)
    - `backend/tests/test_calendar_domain.py`: `66,774` B (`abe92062c78fe98a22b156e420e7434a78daeff664b10d47a0415a87fc2442bb`)
  - All `28` pre-existing dirty tracked files preserved byte-for-byte (`MOD_MISMATCHES=[]`).
- **Untracked & Ignored Files (`PREEXISTING_UNT_MISMATCHES=[]`):**
  - Pre-audit untracked count (`git ls-files --others --exclude-standard`): `47` (including `PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md` at `12,561` B, SHA-256 `164c343ec77c6832c41d4eecbf31d463412e12268ed5e477319630c9700da61d`, unmodified).
  - Post-audit untracked count adds **only** this report (`NEW_UNTRACKED=['PHASE_4G2_AUD_MAJ_01_ROUND_3_INDEPENDENT_REAUDIT.md']`: `47 -> 48`).
  - Ignored top-level entries preserved (`27` entries including `.env`, `.venv/`, `.pytest_cache/`, `.run/`, `data/legendquant.db`, `frontend/dist/`, `frontend/node_modules/`, `frontend/tsconfig.tsbuildinfo`, `__pycache__/`).
- **Report Note on Historical Line Additions:** [`PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md`](file:///C:/Users/Lenovo/legendquant-ai/PHASE_4G2_AUD_MAJ_01_REMEDIATION_ROUND_3_REPORT.md) reports `+339 / -17` on `calendar.py` and `+330 / -0` on `test_calendar_domain.py`. Independently verified against Round 2's recorded end-of-audit baselines (`1,633` lines on `calendar.py` -> `1,955` lines = net `+322`; `1,152` lines on `test_calendar_domain.py` -> `1,482` lines = `+330` net across `L1153–1482`), both claims match cleanly.

---

## 8. Remaining Risks & Recommended Next Action

1. **Out-of-Scope Items Still Open (Unchanged):** `AUD-MAJ-02` (`backtests.py`), `AUD-MAJ-03` (`schemas.py` / router provenance), `MOD-4KA-01..04`, and any optional maintainability cleanup noted in Section 4 above.
2. **Recommended Next Action:** `AUD-MAJ-01` (Rounds 1, 2, and 3) is verified complete (`PASS`). Authorizing a clean Git checkpoint commit for the Phase 4G-2 Steps 1A–4K-A + `AUD-MAJ-01` worktree before starting `AUD-MAJ-02` and `AUD-MAJ-03` will resolve dirty-tree Git attribution cleanly going forward. Optional consolidation of the Round 3 validator boilerplate (Section 4 #6) can be folded into a future refactor pass without blocking progress.
