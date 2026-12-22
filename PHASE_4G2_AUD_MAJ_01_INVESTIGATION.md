# PHASE 4G-2 — STEP 4K-A FOLLOW-UP: `AUD-MAJ-01` READ-ONLY TECHNICAL INVESTIGATION

**Project:** LegendQuant AI (Antigravity Repository Only)  
**Workspace:** `C:\Users\Lenovo\legendquant-ai`  
**Branch:** `master`  
**Git HEAD:** `1be69cb2cfe2f27311a18389514757b1bb90aa92`  
**Active Calendar Version:** `v1` (`cal-v1-initial-unverified-seed`)  
**Live Order Routing:** Disabled (`live_order_routing_enabled() == False`)  
**Mode:** Strictly READ-ONLY Investigation & Design Only (No Fixes Applied)  
**Date:** `2026-12-21`

---

## 1. Executive Summary & Verdict

`AUD-MAJ-01` is **CONFIRMED** as a **MAJOR** fail-open defect in `backend/app/market_data/calendar.py` (`ExchangeCalendarPort`, `VersionedExchangeCalendar`, `_build_session_range_resolution`, `is_indian_session_time`, and `missing_exchange_sessions`).

Under active seed `v1` (`cal-v1-initial-unverified-seed`), any date carrying an `UNVERIFIED_WINDOW` override inside a `PARTIAL` (or `UNVERIFIED`) year — specifically `BSE` on **`2024-11-01`** and **`2026-11-08`** — causes four calendar domain/helper entry points to silently treat unverified sessions as open or `COMPLETE` verified ranges:

1. **`ExchangeCalendarPort.is_timestamp_in_session(..., timeframe="1d")`**: bypasses verified-window enforcement (`require_verified_windows=False`) and skips both `session.is_unverified_window` and `session.coverage_status == CoverageStatus.COMPLETE`, returning **`True`** for any timestamp on `BSE 2024-11-01` or `BSE 2026-11-08` (including `23:59:59+05:30` and UTC equivalents).
2. **`ExchangeCalendarPort.is_timestamp_in_session(..., timeframe="1w")`**: shares the exact same bypass (`tf not in {"1d", "1w"}`) and returns **`True`** instead of failing closed.
3. **`VersionedExchangeCalendar.resolve_session_range(...)`** and **`_build_session_range_resolution(...)`**: default to `require_verified_windows=False` and hardcode `coverage_status=CoverageStatus.COMPLETE`. On any range made exclusively of `UNVERIFIED_WINDOW` dates (such as `2024-11-01..2024-11-01` or `2026-11-08..2026-11-08`), `resolve_session_range` returns `SessionRangeResolution` with `coverage_status == CoverageStatus.COMPLETE`, includes the unverified date in `trading_dates`, and emits empty `warnings=()`.
4. **`ExchangeCalendarPort.missing_trading_sessions(...)`**: invokes `self.resolve_session_range(..., require_verified_windows=False)` and fails to check `resolved_range.coverage_status == CoverageStatus.COMPLETE`, returning unverified dates such as `[date(2024, 11, 1)]` / `[date(2026, 11, 8)]` instead of failing closed.
5. **Module-level wrappers (`is_indian_session_time`, `missing_exchange_sessions`)**: propagate the defects directly. Notably, `missing_exchange_sessions` fails closed when given **1** timestamp on `2024-11-01` / `2026-11-08` (`SessionWindowUnverifiedError`), yet fails **open** returning `[]` when given **2 or more** timestamps falling on that same `UNVERIFIED_WINDOW` date (`len(observed_dates) >= 2`).

Meanwhile, several higher-level service consumers (`validate_series_calendar`, `ingest_from_provider`, `_validate_trading_session_for_order_or_fill`, `filter_bars_by_session_calendar`, and `services/daily_risk.py`) currently remain protected **only** because they invoke `resolve_session(..., require_verified_windows=True)` or `is_trading_day(...)` before or instead of the buggy domain methods. Fixing the core domain contract eliminates the split behavior and prevents future callers from hitting the bypass.

No application code, tests, manifests, databases, migrations, or existing audit reports were modified during this investigation.

---

## 2. Step 4K-A Audit & Restoration Document Verification

All four required Step 4J / 4K-A governance documents were read completely and verified against their exact byte sizes and SHA-256 checksums:

| Document | Bytes | Lines | Recomputed SHA-256 | Verification Result |
|---|---:|---:|---|---|
| `PHASE_4G2_STEP_4K_A_RESTORATION_REAUDIT.md` | 14,907 | 162 | `aee4cf1634c791b9030447b5dec740d4301c6d948dfbce8a65fc4a48b508bb50` | Exact match with expected addendum SHA-256 |
| `PHASE_4G2_STEP_4K_A_INDEPENDENT_AUDIT.md` | 35,286 | 238 | `2299f86f15ea9efd39aef54ac93631c246c6c383069647755b6873bef54fd389` | Verified complete |
| `PHASE_4G2_STEP_4J_INDEPENDENT_AUDIT.md` | 33,591 | 179 | `0a1c9d0f7d53a5300cc508b55c0859a98183c5b42b738f7e7197f637cccf7566` | Verified complete |
| `PHASE_4G2_STEP_4J_REPORT.md` | 41,329 | 219 | `92047a8ffcfebfcadf1310da15496595c670475c8611b7889ec7c5a83b6573e2` | Verified complete |

Key governance findings recorded across those documents remain intact:
- `PHASE_4G2_STEP_4K_A_RESTORATION_REAUDIT.md` closed `FAIL-4KA-01` after byte-for-byte restoration of `PHASE_4G2_STEP_4K_A_REPORT.md` (`30,129` bytes, `245` lines, SHA-256 `9e05701f4372c5f7cc8d36cdd503cca1e7b8ac398b46fcd9de89db024a3f3e9e`) and recorded open findings `AUD-MAJ-01`, `AUD-MAJ-02`, `AUD-MAJ-03`, and `MOD-4KA-01`..`04`.
- Consistent with user instructions, this investigation covers **only `AUD-MAJ-01`** and does not alter `AUD-MAJ-02`, `AUD-MAJ-03`, or existing reports.

---

## 3. Exact Code-Level Root Cause Analysis

### 3.1 The Upstream Trigger: `resolve_session_with_metadata` Short-Circuit (`calendar.py:L791-817`)

In `VersionedExchangeCalendar.resolve_session_with_metadata`:
1. Before checking whether `year_cov is None` or `year_cov.coverage_status != CoverageStatus.COMPLETE`, `resolve_session_with_metadata` checks:
   ```python
   override = snap.overrides.get((exch, session_date))
   if (
       override is not None
       and override.session_type == SessionType.UNVERIFIED_WINDOW
   ):
       resolved_unverified = ResolvedExchangeSession(
           ...
           is_open=override.is_open,  # always True for UNVERIFIED_WINDOW
           session_type=override.session_type,
           windows=override.windows,  # empty ()
           coverage_status=year_cov.coverage_status if year_cov else CoverageStatus.UNVERIFIED,
           verification_status=override.verification_status,  # 'unverified'
           ...
       )
       if require_verified_windows:
           resolved_unverified.assert_windows_verified()
       return CalendarResolutionResult(
           session=resolved_unverified,
           resolution_source="override_unverified_window",
           warnings=("unverified_session_windows",),
       )
   ```
2. By design (explicitly asserted by `test_calendar_domain.py:L395-408` and `test_calendar_registry.py:L288-291`), `resolve_session(..., require_verified_windows=False)` allows read-only callers to inspect an `UNVERIFIED_WINDOW` override and see `coverage_status=PARTIAL` / `verification_status=UNVERIFIED` / `is_unverified_window=True`, while `require_verified_windows=True` raises `SessionWindowUnverifiedError`.
3. Non-`UNVERIFIED_WINDOW` dates in a `PARTIAL` or `UNVERIFIED` year (e.g., `BSE 2024-01-23`, `BSE 2024-05-18`, `BSE 2026-01-15`, `BSE 2023-11-12`, `BSE 2025-10-21`, `NSE 2024-11-01`) do **not** hit that early return; they fall through to `year_cov.coverage_status != CoverageStatus.COMPLETE` and raise `CalendarCoverageError` regardless of `require_verified_windows`.

The root cause of `AUD-MAJ-01` is that **`is_timestamp_in_session` (`1d`/`1w`), `resolve_session_range`, and `missing_trading_sessions` pass `require_verified_windows=False` (or neglect `coverage_status == CoverageStatus.COMPLETE`) and consume the resulting `UNVERIFIED_WINDOW` session as if it were a verified, complete trading session.**

---

### 3.2 Defect Path 1 & 2 — `ExchangeCalendarPort.is_timestamp_in_session` (`calendar.py:L697-719`)

Exact implementation:
```python
def is_timestamp_in_session(
    self,
    exchange: str,
    raw_ts: str | datetime,
    *,
    timeframe: str = "1d",
    version_seq: int | None = None,
) -> bool:
    ist_dt = normalize_market_datetime(raw_ts)
    tf = timeframe.strip().lower()
    require_windows = tf not in {"1d", "1w"}
    session = self.resolve_session(
        exchange,
        ist_dt.date(),
        version_seq=version_seq,
        require_verified_windows=require_windows,
    )
    if not session.is_open:
        return False
    if not require_windows:
        return True
    return any(w.contains(ist_dt, ist_dt.date()) for w in session.normal_windows)
```

Exact flaws:
- When `timeframe` strips/lowercases to `"1d"` or `"1w"` (including `" 1D "`, `"1W"`), `require_windows` becomes `False`.
- `resolve_session(..., require_verified_windows=False)` skips `assert_windows_verified()`, returning `ResolvedExchangeSession` with `is_open=True`, `session_type=SessionType.UNVERIFIED_WINDOW`, `verification_status=VerificationStatus.UNVERIFIED`, and `coverage_status=CoverageStatus.PARTIAL` (or `UNVERIFIED`).
- `if not session.is_open:` does not trigger because `ExchangeSessionOverride` enforces `is_open=True` on `UNVERIFIED_WINDOW` (`calendar.py:L371-372`).
- `if not require_windows: return True` immediately returns **`True`** without checking `session.is_unverified_window` OR `session.coverage_status == CoverageStatus.COMPLETE`!
- **Contrast with `VersionedExchangeCalendar.is_trading_day` (`calendar.py:L986-1013`)**: `is_trading_day` explicitly calls `resolve_session(..., require_verified_windows=True)` AND explicitly raises `CalendarCoverageError` if `resolved.coverage_status != CoverageStatus.COMPLETE`. Thus on `BSE 2024-11-01` and `2026-11-08` under `v1`, `is_trading_day` raises `SessionWindowUnverifiedError`, intraday `is_timestamp_in_session(..., "5m")` raises `SessionWindowUnverifiedError`, yet `is_timestamp_in_session(..., "1d"|"1w")` returns **`True`**.
- **Secondary completeness gap for custom `ExchangeCalendarPort` implementations**: because `coverage_status == CoverageStatus.COMPLETE` is never checked in `is_timestamp_in_session`, even a closed session (`is_open=False`) or open session returned by an adapter under `PARTIAL`/`UNVERIFIED` coverage would silently return `False`/`True` rather than failing closed.

---

### 3.3 Defect Path 3 — `VersionedExchangeCalendar.resolve_session_range` (`calendar.py:L962-985`) & `_build_session_range_resolution` (`L1016-1053`)

Exact implementation:
```python
# ExchangeCalendarPort.resolve_session_range (L659-667) & VersionedExchangeCalendar.resolve_session_range (L962-985):
def resolve_session_range(
    self,
    exchange: str,
    start_date: date,
    end_date: date,
    *,
    version_seq: int | None = None,
    require_verified_windows: bool = False,
) -> SessionRangeResolution:
    ...
    return _build_session_range_resolution(
        port=self,
        exchange=exch,
        start_date=start_date,
        end_date=end_date,
        version=snap.version,
        coverage_status=CoverageStatus.COMPLETE,  # <--- HARDCODED!
        version_seq=snap.version.version_seq,
        require_verified_windows=require_verified_windows,
    )
```

And `_build_session_range_resolution` (`L1016-1053`):
- Iterates `cursor` from `start_date` to `end_date`, calling `port.resolve_session(exchange, cursor, version_seq=version_seq, require_verified_windows=require_verified_windows)`.
- Appends `cursor` to `trading_dates` whenever `resolved.is_open` is `True`.
- Constructs `SessionRangeResolution(..., coverage_status=coverage_status, ...)` using the caller-supplied `CoverageStatus.COMPLETE` without inspecting the `coverage_status` or `is_unverified_window` flags of the constituent `ResolvedExchangeSession` objects!

Exact failure under `v1`:
- For `start_date=date(2026, 11, 8), end_date=date(2026, 11, 8)` on `BSE` (or `2024-11-01..2024-11-01`), every date in the range is an `UNVERIFIED_WINDOW` override inside a `PARTIAL` year.
- `resolve_session_range("BSE", date(2026, 11, 8), date(2026, 11, 8))` returns:
  - `SessionRangeResolution.coverage_status == CoverageStatus.COMPLETE` (contradictory!)
  - `trading_dates == frozenset({date(2026, 11, 8)})`
  - `sessions[0].coverage_status == CoverageStatus.PARTIAL`
  - `sessions[0].verification_status == VerificationStatus.UNVERIFIED`
  - `sessions[0].is_unverified_window == True`
  - `warnings == ()`
- Any multi-day range spanning even one non-`UNVERIFIED_WINDOW` date in `PARTIAL`/`UNVERIFIED` years fails closed inside `resolve_session` with `CalendarCoverageError`. Only ranges composed 100% of `UNVERIFIED_WINDOW` dates (1 day in `v1`; arbitrary consecutive days in any future partial/unverified snapshot containing adjacent `UNVERIFIED_WINDOW` overrides) leak through.

---

### 3.4 Defect Path 4 — `ExchangeCalendarPort.missing_trading_sessions` (`calendar.py:L680-696`) & `missing_exchange_sessions` (`L1446-1495`)

Exact implementation (`ExchangeCalendarPort.missing_trading_sessions`):
```python
def missing_trading_sessions(
    self,
    exchange: str,
    observed_dates: Iterable[date],
    *,
    start_date: date,
    end_date: date,
    version_seq: int | None = None,
) -> list[date]:
    resolved_range = self.resolve_session_range(
        exchange,
        start_date,
        end_date,
        version_seq=version_seq,
    )
    return resolved_range.missing_trading_dates(observed_dates)
```

Exact defects:
1. `missing_trading_sessions` omits `require_verified_windows=True` when calling `self.resolve_session_range(...)` and never checks `resolved_range.coverage_status == CoverageStatus.COMPLETE`.
2. On `BSE` `2024-11-01..2024-11-01` or `2026-11-08..2026-11-08` under `v1`, `missing_trading_sessions("BSE", [], ...)` returns `[date(2024, 11, 1)]` / `[date(2026, 11, 8)]` instead of failing closed.
3. **`missing_exchange_sessions` (`calendar.py:L1446-1495`)**:
   - Returns `[]` early if `timeframe.strip().lower() != "1d"`.
   - When `len(observed_dates) == 1`: calls `calendar.resolve_session(exch, observed_dates[0], version_seq=version_seq, require_verified_windows=True)` -> **fails closed** with `SessionWindowUnverifiedError` on `2024-11-01` / `2026-11-08` (though note it relies on `resolve_session` to enforce `PARTIAL` rejection rather than checking `coverage_status == COMPLETE` itself).
   - When `len(observed_dates) >= 2` on the SAME `UNVERIFIED_WINDOW` date (e.g. `["2026-11-08T09:15:00+05:30", "2026-11-08T15:00:00+05:30"]`): delegates to `calendar.missing_trading_sessions(...)` with `start_date == end_date == date(2026, 11, 8)` -> **fails open**, returning `[]`!

---

### 3.5 Complete Repo-Wide Caller Impact Audit (`backend/app/`)

Every occurrence of the calendar query methods across `backend/app/` was located via `Select-String` and verified against actual source code:

| Caller Module & Function | Location | How Calendar Is Called | Current Exposure under `v1` | Notes |
|---|---|---|---|---|
| `calendar.is_indian_session_time` | `backend/app/market_data/calendar.py:L1415-1443` | Delegates directly to `calendar.is_timestamp_in_session` | **EXPOSED (FAIL-OPEN)** | `1d`/`1w` returns `True` for `BSE 2024-11-01` & `2026-11-08` |
| `calendar.missing_exchange_sessions` | `backend/app/market_data/calendar.py:L1446-1495` | 1 ts: `resolve_session(..., req=True)`; 2+ ts (`1d`): `calendar.missing_trading_sessions(...)` | **EXPOSED (ASYMMETRIC)** | Fails closed for 1 ts; returns `[]` for 2+ timestamps on same `UNVERIFIED_WINDOW` day |
| `services.market_data.validate_series_calendar` | `backend/app/services/market_data.py:L132-228` | Pre-checks every unique IST date via `resolve_session(..., require_verified_windows=True)` BEFORE `L195`/`L206` | **Currently Guarded by Pre-Check** | Tested directly: raises `SessionWindowUnverifiedError` on `BSE 2024-11-01` and `2026-11-08` `1d` bars. Relies on `resolve_session` enforcing `PARTIAL` checks |
| `services.market_data.ingest_from_provider` & `ingest_bars` | `backend/app/services/market_data.py:L231+`, `L991-1035` | Runs `validate_series_calendar` before calling `missing_exchange_sessions` (`L1025`) or inserting candles | **Currently Guarded by Pre-Check** | Unverified `BSE` bars rejected prior to `missing_exchange_sessions`; API returns HTTP `422` (`main.py`) |
| `services.market_data.get_data_coverage` | `backend/app/services/market_data.py:L743,756` | Calls `missing_exchange_sessions(resolved_times_ist, ...)` on persisted `1d` candles (`GET /api/v1/market-data/coverage`) | **Guarded on 1 or 2 same-day `Candle` rows in test; Latent Contract Risk** | Isolated DB test with 1 and 2 same-day `2026-11-08` `Candle` rows raised `SessionWindowUnverifiedError` (`422`), because `resolved_times_ist` yielded 1 date check; still depends on buggy `missing_exchange_sessions` if `2+` distinct timestamps ever survive into `resolved_times_ist` |
| `services.paper_execution._validate_trading_session_for_order_or_fill` | `backend/app/services/paper_execution.py:L465-540` | Calls `resolve_session(..., require_verified_windows=True)` BEFORE intraday `is_timestamp_in_session` (`L497`) | **Currently Guarded** | Only intraday timeframes reach `is_timestamp_in_session` |
| `strategies.indicators.filter_bars_by_session_calendar` | `backend/app/strategies/indicators.py:L650-700` | `1d`/`1w` calls `calendar_port.is_trading_day(...)` (`L685`); intraday calls `is_timestamp_in_session(...)` (`L676`) | **Currently Guarded** | Tested directly: raises `SessionWindowUnverifiedError` on `BSE 2024-11-01` (`1d`) and `BSE 2026-11-08` (`1d`, `5m`) |
| `services.daily_risk` | `backend/app/services/daily_risk.py:L76,120,132,150,169` | Uses `is_trading_day(...)` only | **Not Affected (Safe)** | `is_trading_day` enforces both `require_verified_windows=True` and `CoverageStatus.COMPLETE` |
| `services.research` & `research.scanner` | `backend/app/services/research.py:L147,183`; `backend/app/research/scanner.py:L145` | Validates all target & benchmark series via `validate_series_calendar` | **Currently Guarded by Pre-Check** | Rejects `BSE 2024-11-01`/`2026-11-08` bars via `validate_series_calendar` |
| `api.routers.calendar` | `backend/app/api/routers/calendar.py:L1-251` | Uses `load_calendar_snapshot`, `get_coverage_summary`, `_serialize_overrides` | **Not Affected (Safe)** | Read-only inspection endpoints intentionally surface `UNVERIFIED_WINDOW` overrides |
| `SyntheticSampleCalendarAdapter` | `backend/app/market_data/calendar.py:L1150-1244` | Isolated to `"SAMPLE"`; sets `COMPLETE` + `VERIFIED` across `[coverage_start_year, coverage_end_year]` | **Not Affected (Safe)** | Raises `SyntheticCalendarIsolationError` for `NSE`/`BSE`; daily/weekly/intraday checks behave cleanly |

---

## 4. Isolated Empirical Reproduction Evidence

All reproduction runs executed in disposable `tempfile.TemporaryDirectory()` SQLite databases migrated cleanly to Alembic `head` (`0007_phase4g2_calendar_registry`). **`data/legendquant.db` was never opened, queried, or modified.**

### 4.1 Migrated Active `v1` Snapshot Inventory Observed in Isolated DB

- **Active version:** `version_seq=1`, `version_tag='cal-v1-initial-unverified-seed'`, `calendar_mode=CalendarMode.VERIFIED_REGISTRY`, `manifest_sha256='bffd5d74d2dfd95c1c0228dace64aff25992469b1b7cdaa38379be40e48025d0'`.
- **`NSE` yearly coverage:** `(2024, 'unverified')`, `(2025, 'unverified')`, `(2026, 'unverified')`; `0` overrides.
- **`BSE` yearly coverage:** `(2023, 'partial', 2023-11-12..2023-11-12)`, `(2024, 'partial', 2024-01-01..2024-12-31, '20231212-40')`, `(2025, 'partial', 2025-10-21..2025-10-21)`, `(2026, 'partial', 2026-01-01..2026-12-31, '20251212-8')`.
- **`BSE` `UNVERIFIED_WINDOW` overrides in `v1`:**
  - `('BSE', date(2024, 11, 1))`: `session_type=unverified_window`, `is_open=True`, `verification_status=unverified`, `windows=0`, `circular_id='20231212-40'`.
  - `('BSE', date(2026, 11, 8))`: `session_type=unverified_window`, `is_open=True`, `verification_status=unverified`, `windows=0`, `circular_id='20251212-8'`.
- **`BSE` verified overrides inside `partial` years in `v1`:** `2023-11-12` (`muhurat`), `2024-05-18` (`special_weekend`), `2025-10-21` (`muhurat`), plus `15` `closed_holiday` rows in `2024` and `17` `closed_holiday` rows in `2026` (including `2026-01-15`).

### 4.2 Verbatim Observed Matrix Across Paths (Isolated `v1` & Reference Fixtures)

| Case / Call | Observed Output (Isolated `v1` / Test Fixture) | Expected Fail-Closed Behavior | Status |
|---|---|---|---|
| `cal1.resolve_session("BSE", date(2024, 11, 1), require_verified_windows=False)` | `OK: ResolvedExchangeSession(..., session_type=UNVERIFIED_WINDOW, coverage_status=PARTIAL, verification_status=UNVERIFIED, windows=())` | Inspection mode preserves unverified metadata | Expected (Tested in `test_calendar_domain.py:L395`) |
| `cal1.resolve_session("BSE", date(2024, 11, 1), require_verified_windows=True)` | `EXC SessionWindowUnverifiedError(error_code='session_window_unverified', coverage_status='partial')` | `SessionWindowUnverifiedError` | Pass |
| `cal1.is_trading_day("BSE", date(2024, 11, 1))` | `EXC SessionWindowUnverifiedError(error_code='session_window_unverified', coverage_status='partial')` | `SessionWindowUnverifiedError` | Pass |
| `cal1.is_timestamp_in_session("BSE", "2024-11-01T09:15:00+05:30", timeframe="1d")` | **`OK: True`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.is_timestamp_in_session("BSE", "2024-11-01T23:59:59+05:30", timeframe="1d")` | **`OK: True`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.is_timestamp_in_session("BSE", "2024-11-01T03:45:00Z", timeframe=" 1D ")` | **`OK: True`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.is_timestamp_in_session("BSE", "2024-11-01T09:15:00+05:30", timeframe="1w")` | **`OK: True`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.is_timestamp_in_session("BSE", "2024-11-01T18:15:00+05:30", timeframe="5m" / "15m")` | `EXC SessionWindowUnverifiedError(error_code='session_window_unverified', coverage_status='partial')` | `SessionWindowUnverifiedError` | Pass |
| `is_indian_session_time("2024-11-01T09:15:00+05:30", exchange="BSE", timeframe="1d" / "1w", calendar=cal1)` | **`OK: True`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.resolve_session_range("BSE", date(2024, 11, 1), date(2024, 11, 1))` (`req=False` default) | **`OK: SessionRangeResolution(coverage_status='complete', trading_dates=[2024-11-01], sessions=[(2024-11-01, 'unverified_window', 'partial', 'unverified', True)])`** | **Fail closed or honestly reflect incomplete/unverified status** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.resolve_session_range("BSE", date(2024, 11, 1), date(2024, 11, 1), require_verified_windows=True)` | `EXC SessionWindowUnverifiedError(error_code='session_window_unverified', coverage_status='partial')` | `SessionWindowUnverifiedError` | Pass |
| `cal1.missing_trading_sessions("BSE", [], start_date=date(2024, 11, 1), end_date=date(2024, 11, 1))` | **`OK: [datetime.date(2024, 11, 1)]`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `missing_exchange_sessions(["2024-11-01T09:15:00+05:30"], exchange="BSE", timeframe="1d", calendar=cal1)` | `EXC SessionWindowUnverifiedError(...)` | `SessionWindowUnverifiedError` | Pass |
| `missing_exchange_sessions(["2024-11-01T09:15:00+05:30", "2024-11-01T15:00:00+05:30"], exchange="BSE", timeframe="1d", calendar=cal1)` | **`OK: []`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.is_timestamp_in_session("BSE", "2026-11-08T09:15:00+05:30", timeframe="1d" / "1w")` | **`OK: True`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `is_indian_session_time("2026-11-08T09:15:00+05:30", exchange="BSE", timeframe="1d" / "1w", calendar=cal1)` | **`OK: True`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.resolve_session_range("BSE", date(2026, 11, 8), date(2026, 11, 8))` (`req=False` default) | **`OK: SessionRangeResolution(coverage_status='complete', trading_dates=[2026-11-08], sessions=[(2026-11-08, 'unverified_window', 'partial', 'unverified', True)])`** | **Raise `SessionWindowUnverifiedError` (or not report `COMPLETE`)** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `cal1.missing_trading_sessions("BSE", [], start_date=date(2026, 11, 8), end_date=date(2026, 11, 8))` | **`OK: [datetime.date(2026, 11, 8)]`** | **Raise `SessionWindowUnverifiedError`** | **FAIL OPEN (`AUD-MAJ-01`)** |
| `missing_exchange_sessions(["2026-11-08T09:15:00+05:30"], ...)` vs `["2026-11-08T09:15:00+05:30", "2026-11-08T15:00:00+05:30"]` | 1 ts: `EXC SessionWindowUnverifiedError`; 2 ts: **`OK: []`** | Both raise `SessionWindowUnverifiedError` | **Asymmetric Fail-Open** |
| `BSE 2023-11-12`, `2025-10-21`, `2024-01-23`, `2024-01-26`, `2024-05-18`, `2026-01-15` across all methods (`v1`) | `EXC CalendarCoverageError(error_code='calendar_coverage_incomplete', coverage_status='partial')` | Fail closed | Pass |
| `NSE 2024-11-01`, `BSE/NSE 2027-01-04` across all methods (`v1`) | `EXC CalendarCoverageError(error_code='calendar_coverage_incomplete', coverage_status='unverified')` | Fail closed | Pass |
| `validate_series_calendar` & `filter_bars_by_session_calendar` on `BSE 2024-11-01` & `2026-11-08` `1d` | `EXC SessionWindowUnverifiedError` | Fail closed | Pass (Caller Guard) |
| `get_data_coverage` on isolated DB with 1 or 2 same-day `Candle` rows on `BSE 2026-11-08` (`1d`) | `EXC SessionWindowUnverifiedError` | Fail closed | Pass via `resolved_times_ist` collapsing to 1 check |
| `SyntheticSampleCalendarAdapter` (`SAMPLE`) on `1d`/`1w`/`5m`/range/missing + `"NSE"` rejection | Valid open=`True`, closed=`False`, range=`COMPLETE`; `"NSE"` -> `SyntheticCalendarIsolationError` | Isolated `SAMPLE` works; real exchange rejected | Pass |
| Naive datetime `"2024-11-01 18:15:00"` passed directly to `is_timestamp_in_session` | `EXC ValueError: Invalid or timezone-ambiguous market timestamp` | Reject ambiguous naive strings | Pass |

**In-Memory `PARTIAL` Snapshot Edge Case (`version_seq=99`):**
- Verified-window `CLOSED_HOLIDAY` (`2024-05-20`) and verified-window `SPECIAL_WEEKEND` (`2024-05-18`) overrides inside a `PARTIAL` year raised `CalendarCoverageError` (`partial`) across all methods (because `resolve_session_with_metadata` rejects non-`UNVERIFIED_WINDOW` dates in `PARTIAL` years at `year_cov.coverage_status != COMPLETE`).
- Only `UNVERIFIED_WINDOW` (`2024-11-01`) short-circuited `resolve_session_with_metadata` and reproduced the exact fail-open behavior on `is_timestamp_in_session(..., "1d"|"1w")`, `resolve_session_range`, and `missing_trading_sessions`.

---

## 5. Minimal Safe Remediation Design (Design Only — Not Implemented)

### 5.1 Non-Negotiable Constraints Preserved by Design

1. **Preserve `resolve_session(..., require_verified_windows=False)` inspection behavior:** Both `test_calendar_domain.py:L395-408` and `test_calendar_registry.py:L288-291` explicitly assert that `resolve_session("BSE", date(2026, 11, 8), require_verified_windows=False)` returns a `ResolvedExchangeSession` with `session_type=UNVERIFIED_WINDOW`, `verification_status=UNVERIFIED`, `coverage_status=PARTIAL`, and `is_unverified_window=True`, while `require_verified_windows=True` raises `SessionWindowUnverifiedError`. Therefore, `resolve_session_with_metadata`'s `require_verified_windows=False` return path must **not** be removed.
2. **Preserve `v1` active state & `v1–v10` DB immutability:** Pure Python domain fix in `backend/app/market_data/calendar.py` (with optional single-line defense-in-depth in `services/market_data.py:validate_series_calendar`). Zero database migrations, zero table changes, zero trigger changes, zero changes to `v1` seed or `v2–v10` manifests/hashes, and zero changes to `live_order_routing_enabled() == False`.
3. **Preserve `SyntheticSampleCalendarAdapter` (`SAMPLE`) behavior:** `SAMPLE` sessions always carry `coverage_status=CoverageStatus.COMPLETE` and `verification_status=VerificationStatus.VERIFIED` over `[coverage_start_year, coverage_end_year]`.
4. **Preserve HTTP error mapping (`main.py:L149-203`):** Raising `SessionWindowUnverifiedError` (`error_code='session_window_unverified'`) on `UNVERIFIED_WINDOW` and `CalendarCoverageError` (`error_code='calendar_coverage_incomplete'`) on non-complete coverage naturally maps to HTTP `422` via the existing FastAPI exception handlers.

### 5.2 Proposed Changes (Targeted & Minimal)

#### Change 1 — `ExchangeCalendarPort.is_timestamp_in_session` (`backend/app/market_data/calendar.py:L697-719`)

Make `is_timestamp_in_session` enforce the exact same two invariants as `VersionedExchangeCalendar.is_trading_day`: **verified windows** AND **complete coverage**, checked **before** `if not session.is_open` or `if not require_windows`:

```python
def is_timestamp_in_session(
    self,
    exchange: str,
    raw_ts: str | datetime,
    *,
    timeframe: str = "1d",
    version_seq: int | None = None,
) -> bool:
    ist_dt = normalize_market_datetime(raw_ts)
    tf = timeframe.strip().lower()
    require_windows = tf not in {"1d", "1w"}
    session = self.resolve_session(
        exchange,
        ist_dt.date(),
        version_seq=version_seq,
        require_verified_windows=True,
    )
    session.assert_windows_verified()
    if session.coverage_status != CoverageStatus.COMPLETE:
        raise CalendarCoverageError(
            f"Exchange {session.exchange} coverage for {ist_dt.date().year} is "
            f"'{session.coverage_status.value}', not 'complete'; refusing unverified session check.",
            exchange=session.exchange,
            session_date=ist_dt.date(),
            version_seq=session.calendar_version.version_seq,
            version_tag=session.calendar_version.version_tag,
            coverage_status=session.coverage_status,
            calendar_mode=session.calendar_version.calendar_mode,
        )
    if not session.is_open:
        return False
    if not require_windows:
        return True
    return any(w.contains(ist_dt, ist_dt.date()) for w in session.normal_windows)
```

Why both `require_verified_windows=True` and `session.coverage_status != CoverageStatus.COMPLETE`:
- `require_verified_windows=True` (plus `assert_windows_verified()` in case of a custom `ExchangeCalendarPort`) ensures `BSE 2024-11-01` and `2026-11-08` raise `SessionWindowUnverifiedError` uniformly across `1d`, `1w`, and intraday timeframes (matching `is_trading_day` and `validate_series_calendar`).
- Checking `session.coverage_status != CoverageStatus.COMPLETE` **before** `if not session.is_open: return False` ensures even a closed day or custom-adapter response inside a `PARTIAL`/`UNVERIFIED` year never slips through on `1d`/`1w`.
- For verified `COMPLETE` years (including `2026-01-15` holiday in `test_calendar_domain.py:L296`, NSE/BSE 2023–2025 candidates, and `SAMPLE`), `coverage_status` is `COMPLETE` and `is_unverified_window` is `False`, so `1d`/`1w` returns `True` on open sessions and `False` on closed holidays/weekends while intraday checks `normal_windows`.
- `is_indian_session_time` delegates directly to `is_timestamp_in_session` and is fixed automatically without signature changes.

#### Change 2 — `ExchangeCalendarPort.resolve_session_range`, `VersionedExchangeCalendar.resolve_session_range`, `SyntheticSampleCalendarAdapter.resolve_session_range`, & `_build_session_range_resolution` (`calendar.py:L659-670`, `L962-985`, `L1016-1053`, `L1224-1244`)

1. Change the default on `resolve_session_range` from `require_verified_windows: bool = False` to **`require_verified_windows: bool = True`** (fail-closed by default on `ExchangeCalendarPort`, `VersionedExchangeCalendar`, and `SyntheticSampleCalendarAdapter`).
2. Inside `_build_session_range_resolution`, **remove the hardcoded `coverage_status=CoverageStatus.COMPLETE` parameter** (or make `_build_session_range_resolution` compute range `coverage_status` honestly from `sessions`):
   - If `all(s.coverage_status == CoverageStatus.COMPLETE and not s.is_unverified_window for s in sessions)` -> `CoverageStatus.COMPLETE`
   - Else if `all(s.coverage_status == CoverageStatus.UNVERIFIED for s in sessions)` -> `CoverageStatus.UNVERIFIED`
   - Else -> `CoverageStatus.PARTIAL`
   - If `any(s.is_unverified_window for s in sessions)` (reachable only when a caller explicitly passes `require_verified_windows=False`), attach `"unverified_session_windows_in_range"` to `SessionRangeResolution.warnings` (and if `require_verified_windows=True`, reject non-`COMPLETE` ranges with `CalendarCoverageError` after `resolve_session(..., require_verified_windows=True)` has already checked `UNVERIFIED_WINDOW`).
3. Verify: even if a caller explicitly passes `require_verified_windows=False`, `SessionRangeResolution.coverage_status` can **never** claim `CoverageStatus.COMPLETE` unless every day in `[start_date, end_date]` has verified windows and `CoverageStatus.COMPLETE`.

*(Design note on `trading_dates` when `require_verified_windows=False` is passed explicitly: either leave `trading_dates` populated only with verified-window open dates or leave `is_open` semantics with `coverage_status != COMPLETE` + warning; better yet, requiring `require_verified_windows=True` by default and requiring `CoverageStatus.COMPLETE` in `missing_trading_sessions` prevents any operational range consumer from reading incomplete ranges.)*

#### Change 3 — `ExchangeCalendarPort.missing_trading_sessions` (`calendar.py:L680-696`)

Enforce fail-closed verification unconditionally:
```python
def missing_trading_sessions(
    self,
    exchange: str,
    observed_dates: Iterable[date],
    *,
    start_date: date,
    end_date: date,
    version_seq: int | None = None,
) -> list[date]:
    resolved_range = self.resolve_session_range(
        exchange,
        start_date,
        end_date,
        version_seq=version_seq,
        require_verified_windows=True,
    )
    for sess in resolved_range.sessions:
        sess.assert_windows_verified()
    if resolved_range.coverage_status != CoverageStatus.COMPLETE:
        raise CalendarCoverageError(
            f"Exchange {resolved_range.exchange} coverage for range "
            f"{start_date.isoformat()}..{end_date.isoformat()} is "
            f"'{resolved_range.coverage_status.value}', not 'complete'.",
            exchange=resolved_range.exchange,
            session_date=start_date,
            version_seq=resolved_range.calendar_version.version_seq,
            version_tag=resolved_range.calendar_version.version_tag,
            coverage_status=resolved_range.coverage_status,
            calendar_mode=resolved_range.calendar_version.calendar_mode,
        )
    return resolved_range.missing_trading_dates(observed_dates)
```

#### Change 4 — `missing_exchange_sessions` (`calendar.py:L1462-1479`) & Caller Hardening (`validate_series_calendar`)

1. In `missing_exchange_sessions` (`len(observed_dates) == 1`): after `resolved = calendar.resolve_session(exch, observed_dates[0], version_seq=version_seq, require_verified_windows=True)`, explicitly also assert `resolved.coverage_status == CoverageStatus.COMPLETE` (raising `CalendarCoverageError` if not), matching `missing_trading_sessions` and closing any adapter-level discrepancy between `len == 1` and `len >= 2`. Note that `len(observed_dates) >= 2` already delegates to `calendar.missing_trading_sessions(...)`, so Change 3 closes the `2024-11-01` / `2026-11-08` multi-timestamp gap automatically.
2. In `services/market_data.py:validate_series_calendar` (`L185-190`): add an explicit `if resolved_sess.coverage_status != CoverageStatus.COMPLETE: raise CalendarCoverageError(...)` right after `resolve_session(..., require_verified_windows=True)` for uniform defense in depth.

---

## 6. Compatibility, Test, API, and Schema Impact Assessment

- **Database Schema & Migrations:** None (`0007_phase4g2_calendar_registry` unchanged; no data migration required).
- **Versioned Registry (`v1`–`v10`) & Hashes:** Zero impact on manifest JSONs, SHA-256 checksums, immutability triggers, or `v1` active state.
- **API Endpoints & Schemas:** No breaking schema or route changes. FastAPI `/api/v1/calendar/*` read-only endpoints continue functioning identically. Any real-exchange request hitting unverified `UNVERIFIED_WINDOW` or incomplete dates via `market-data` or `research` endpoints continues returning HTTP `422` (`session_window_unverified` / `calendar_coverage_incomplete`).
- **Existing Test Suite Compatibility (Verified Against All Repo Call Sites):**
  - Baseline verified prior to writing this report: `30 passed` across `test_calendar_domain.py`, `test_calendar_registry.py`, `test_calendar_consumer_integration.py`, `test_calendar_api.py`.
  - `test_calendar_domain.py`:
    - `L296`: `cal.is_timestamp_in_session("BSE", "2026-01-15T10:00:00+05:30", timeframe="1d") is False` (uses `COMPLETE` 2026 fixture) -> **Compatible**.
    - `L395-408`: `cal.resolve_session("BSE", date(2026, 11, 8), require_verified_windows=False)` inspection test -> **Compatible** (preserved explicitly).
    - `L556`, `L576`, `L581`: `resolve_session_range` on `partial_cal` (expects `CalendarCoverageError`) and `sample_cal` (expects isolation/missing dates) -> **Compatible**.
  - `test_calendar_registry.py`: `L288-291` (`resolve_session("BSE", date(2026, 11, 8), require_verified_windows=False)`) -> **Compatible**.
  - `test_calendar_nse_candidates.py` (`L150, 256, 336`), `test_calendar_nse_step4e_correction.py` (`L262`), `test_calendar_nse_step4g_consolidation.py`, `test_calendar_bse_step4ka.py`, `test_calendar_ingestion.py`, `test_market_data_providers.py`, `test_calendar_api.py` -> **Compatible** (all full-year range assertions run on `COMPLETE` verified snapshots, and `test_calendar_api.py:L360-380` expects `422 session_window_unverified` on `BSE 2024-11-01`).

### Required New Tests for the Future Implementation Step

When remediation is authorized, add dedicated regression tests (in isolated `tmp_path` / in-memory fixtures) covering:
1. `cal1.is_timestamp_in_session("BSE", ts, timeframe=tf)` raising `SessionWindowUnverifiedError` for `tf` in `{"1d", " 1D ", "1w", "1W", "5m", "15m"}` on both `2024-11-01` and `2026-11-08` (including `09:15+05:30`, `23:59:59+05:30`, `03:45Z`).
2. `is_indian_session_time(ts, exchange="BSE", timeframe=tf, calendar=cal1)` raising `SessionWindowUnverifiedError` for `"1d"` and `"1w"` on `2024-11-01` and `2026-11-08`.
3. `cal1.resolve_session_range("BSE", d, d)` (default `require_verified_windows=True`) raising `SessionWindowUnverifiedError` on `2024-11-01` and `2026-11-08`.
4. Explicit `cal1.resolve_session_range("BSE", date(2026, 11, 8), date(2026, 11, 8), require_verified_windows=False)` reporting `coverage_status == CoverageStatus.PARTIAL` (never `COMPLETE`) and non-empty `warnings` (only if opt-in `require_verified_windows=False` is kept).
5. `cal1.missing_trading_sessions("BSE", [], start_date=d, end_date=d)` and `cal1.missing_trading_sessions("BSE", [d], start_date=d, end_date=d)` raising `SessionWindowUnverifiedError` on `2024-11-01` and `2026-11-08`.
6. `missing_exchange_sessions([ts1, ts2], exchange="BSE", timeframe="1d", calendar=cal1)` raising `SessionWindowUnverifiedError` for both 1 timestamp and >=2 same-day timestamps on `2024-11-01` and `2026-11-08`.
7. Custom/mock `ExchangeCalendarPort` returning `is_open=False` with `coverage_status=CoverageStatus.PARTIAL` failing closed (`CalendarCoverageError`) in `is_timestamp_in_session(..., timeframe="1d")` and `missing_exchange_sessions` (single-date and multi-date).
8. Regression confirmation that `COMPLETE` verified Muhurat (`NSE 2024-11-01` / `BSE 2024-11-01` candidate), `COMPLETE` closed holidays (`BSE 2026-01-15`), `resolve_session(..., require_verified_windows=False)`, and `SyntheticSampleCalendarAdapter` (`SAMPLE`) all continue to pass.
