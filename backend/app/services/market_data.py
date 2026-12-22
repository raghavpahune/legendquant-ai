"""Market-data ingestion, provider persistence, corporate actions, and candle retrieval."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.money import money, price
from app.database.session import session_scope
from app.market_data.bars import Bar
from app.market_data.calendar import (
    CalendarMode,
    ExchangeCalendarPort,
    MARKET_TZ,
    SyntheticSampleCalendarAdapter,
    missing_exchange_sessions,
    normalize_exchange_code,
    normalize_exchange_symbol,
    normalize_market_datetime,
)
from app.market_data.corporate_actions import (
    AdjustedSeriesResult,
    AdjustmentMode,
    adjust_bars_for_corporate_actions,
    to_corporate_action_inputs,
)
from app.market_data.providers import (
    CorporateActionRecord,
    HistoricalFetchRequest,
    MarketDataProviderError,
    ProviderRegistry,
)
from app.market_data.quality import (
    duplicate_timestamps,
    parse_timestamp,
    series_issues,
    validate_ohlc,
)
from app.models.tables import (
    Candle,
    CorporateAction,
    Instrument,
    InstrumentSymbolMapping,
    MarketDataIngestionLog,
)
from app.services.calendar_registry import (
    PinnedExchangeCalendar,
    normalize_calendar_provenance,
    resolve_calendar_active_metadata,
    resolve_exchange_calendar,
    resolve_pinned_real_calendar,
    validate_requested_calendar_version_seq,
)
from app.services.exceptions import ProvenanceMismatchError
from app.services.instruments import get_or_create_instrument, register_instrument_mapping


DEFAULT_REAL_SOURCE_PRIORITY: tuple[str, ...] = (
    "kite_connect",
    "upstox",
    "angel_one",
    "historical_csv",
    "mock",
)
SAMPLE_SOURCE = "sample_file"


@dataclass(frozen=True)
class ResolvedCandleSeries:
    bars: list[Bar]
    selected_sources: list[str]
    excluded_sources: dict[str, int]
    conflict_count: int
    warnings: list[str]
    source_priority: tuple[str, ...]


@dataclass(frozen=True)
class ProviderIngestionSummary:
    provider: str
    provenance: str
    instrument: Instrument
    mapping: InstrumentSymbolMapping | None
    candles_fetched: int
    candles_inserted: int
    candles_skipped_duplicate: int
    total_candles: int
    corporate_actions_inserted: int
    missing_sessions: list[str]
    warnings: list[str]
    log_id: str
    status: str


@dataclass(frozen=True)
class ProviderLogSummary:
    last_status: str | None
    last_success_at: datetime | None
    last_error_at: datetime | None
    last_error_message: str | None
    recent_success_count: int
    recent_failure_count: int


@dataclass(frozen=True)
class InstrumentCoverageSummary:
    instrument_id: str
    symbol: str
    exchange: str
    name: str
    provenance: str
    is_sample: bool
    sector: str | None
    isin: str | None
    timeframe: str
    candle_count: int
    earliest_bar_time: datetime | None
    latest_bar_time: datetime | None
    sources: list[str]
    mapped_providers: list[str]
    missing_sessions_count: int
    missing_sessions: list[str]
    duplicate_records_count: int
    invalid_ohlcv_count: int
    corporate_actions_count: int
    earliest_action_date: date | None
    latest_action_date: date | None
    last_ingested_at: datetime | None
    last_ingestion_status: str | None
    calendar_version_seq: int | None = None
    calendar_version_tag: str | None = None
    calendar_mode: str = CalendarMode.LEGACY_PRE_0007.value
    is_active_calendar: bool | None = None


def validate_series_calendar(
    session: Session | None,
    bars: Sequence[Bar],
    *,
    exchange: str | None = None,
    timeframe: str | None = None,
    calendar_binding: PinnedExchangeCalendar | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
    holidays: Iterable[date] | None = None,
    check_missing_sessions: bool = True,
) -> tuple[PinnedExchangeCalendar | None, list[str], list[str]]:
    """Validate series structure and session dates/windows against a pinned ExchangeCalendarPort.

    Propagates Step 1A CalendarDomainError uncaught for unverified real exchanges instead of
    converting calendar failures into generic missing-data warnings.
    """
    bar_list = list(bars)
    if not bar_list:
        return None, ["empty bar series"], []

    issues = series_issues(bar_list, check_missing_sessions=False)
    raw_exch = exchange or bar_list[0].exchange
    try:
        clean_exch = normalize_exchange_code(raw_exch)
    except ValueError:
        return None, issues, []

    if any(i.startswith("inconsistent or missing exchange in series:") for i in issues):
        return None, issues, []

    has_bad_ts = any(i.startswith("invalid timestamps:") for i in issues)
    sample_port: ExchangeCalendarPort | None = calendar_port
    if clean_exch == "SAMPLE" and sample_port is None and holidays is not None:
        sample_port = SyntheticSampleCalendarAdapter(closed_dates=holidays)

    binding = calendar_binding or resolve_exchange_calendar(
        session,
        exchange=clean_exch,
        calendar_version_seq=calendar_version_seq,
        calendar_port=sample_port,
    )
    if has_bad_ts:
        return binding, issues, []

    tf = (timeframe or bar_list[0].timeframe).strip().lower()
    ist_dts = [normalize_market_datetime(b.bar_time) for b in bar_list]
    observed_dates = [dt.date() for dt in ist_dts]
    unique_dates = sorted(set(observed_dates))
    require_windows = tf not in {"1d", "1w"}

    for sess_date in unique_dates:
        resolved_sess = binding.calendar.resolve_session(
            clean_exch,
            sess_date,
            version_seq=binding.version_seq,
            require_verified_windows=True,
        )
        resolved_sess.assert_windows_verified()
        resolved_sess.assert_complete_coverage()
        if not resolved_sess.is_open:
            issues.append(f"non_trading_session:{sess_date.isoformat()}")

    if require_windows:
        for bar in bar_list:
            if not binding.calendar.is_timestamp_in_session(
                clean_exch,
                bar.bar_time,
                timeframe=tf,
                version_seq=binding.version_seq,
            ):
                issues.append(f"out_of_session_intraday:{bar.bar_time}")
                break

    missing_iso: list[str] = []
    if check_missing_sessions and tf == "1d" and len(observed_dates) >= 2:
        missing_dates = binding.calendar.missing_trading_sessions(
            clean_exch,
            observed_dates,
            start_date=min(observed_dates),
            end_date=max(observed_dates),
            version_seq=binding.version_seq,
        )
        missing_iso = [d.isoformat() for d in missing_dates]
        if missing_iso:
            issues.append(f"missing trading sessions: {', '.join(missing_iso)}")

    return binding, issues, missing_iso


def ingest_bars(
    session: Session,
    bars: list[Bar],
    *,
    instrument: Instrument | None = None,
    holidays: Iterable[date] | None = None,
    provenance: str | None = None,
    check_missing_sessions: bool = True,
    allow_real_provenance_coexistence: bool = False,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> tuple[Instrument, list[Candle]]:
    """Validate and idempotently persist OHLCV bars as UTC Candles."""
    if not bars:
        raise ValueError("Market data failed validation: empty bar series")

    sample_bar = bars[0]
    sources = {b.source for b in bars}
    if len(sources) != 1:
        raise ValueError(f"Mixed sources in single ingestion batch: {sorted(sources)}")
    source = sample_bar.source

    is_sample = source == "sample_file"
    resolved_provenance = provenance or ("synthetic_sample" if is_sample else "historical_import")
    if is_sample and resolved_provenance != "synthetic_sample":
        raise ProvenanceMismatchError("sample_file bars require synthetic_sample provenance")
    if not is_sample and resolved_provenance == "synthetic_sample":
        raise ProvenanceMismatchError("Non-sample source bars cannot use synthetic_sample provenance")

    _binding, issues, _missing = validate_series_calendar(
        session,
        bars,
        timeframe=sample_bar.timeframe,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
        holidays=holidays,
        check_missing_sessions=check_missing_sessions,
    )
    if issues:
        raise ValueError(f"Market data failed validation: {'; '.join(issues)}")

    if instrument is None:
        instrument = get_or_create_instrument(
            session,
            symbol=sample_bar.symbol,
            exchange=sample_bar.exchange,
            is_sample=is_sample,
            provenance=resolved_provenance,
            allow_real_provenance_coexistence=allow_real_provenance_coexistence,
        )
    else:
        expected_flag = 1 if is_sample else 0
        is_both_real = (
            allow_real_provenance_coexistence
            and instrument.is_sample == 0
            and expected_flag == 0
            and instrument.provenance in {"historical_import", "broker_feed"}
            and resolved_provenance in {"historical_import", "broker_feed"}
        )
        if not is_both_real and (
            instrument.provenance != resolved_provenance or instrument.is_sample != expected_flag
        ):
            raise ProvenanceMismatchError(
                f"Instrument provenance '{instrument.provenance}' does not match '{resolved_provenance}'"
            )

    existing_times = set(
        session.scalars(
            select(Candle.bar_time).where(
                Candle.instrument_id == instrument.id,
                Candle.timeframe == sample_bar.timeframe,
                Candle.source == source,
            )
        ).all()
    )

    created: list[Candle] = []
    for bar in bars:
        utc_time = parse_timestamp(bar.bar_time).astimezone(timezone.utc)
        if utc_time in existing_times:
            continue
        candle = Candle(
            instrument_id=instrument.id,
            timeframe=bar.timeframe,
            bar_time=utc_time,
            open=price(bar.open),
            high=price(bar.high),
            low=price(bar.low),
            close=price(bar.close),
            volume=bar.volume,
            source=bar.source,
            quality_status=bar.quality_status,
        )
        session.add(candle)
        created.append(candle)
        existing_times.add(utc_time)

    session.flush()
    return instrument, created


def _source_rank(source: str, priority: tuple[str, ...]) -> tuple[int, str]:
    clean = source.strip()
    if clean in priority:
        return (priority.index(clean), clean)
    return (len(priority), clean)


def _candle_to_bar(instrument: Instrument, row: Candle) -> Bar:
    return Bar(
        symbol=instrument.symbol,
        exchange=instrument.exchange,
        timeframe=row.timeframe,
        bar_time=row.bar_time.astimezone(timezone.utc).isoformat(),
        open=price(row.open),
        high=price(row.high),
        low=price(row.low),
        close=price(row.close),
        volume=row.volume,
        source=row.source,
        quality_status=row.quality_status,
    )


def resolve_candles_as_bars(
    session: Session,
    *,
    instrument: Instrument,
    timeframe: str = "1d",
    source: str | None = None,
    source_priority: Sequence[str] | None = None,
) -> ResolvedCandleSeries:
    """Resolve persisted candles deterministically into one bar per timestamp/session.

    Rules:
    - Synthetic sample instruments (`is_sample == 1` or `provenance == 'synthetic_sample'`)
      strictly accept only `sample_file` bars. Non-sample sources fail closed when
      explicitly requested or are quarantined with explicit warnings if present on disk.
    - Real NSE/BSE instruments (`is_sample == 0`) strictly reject/exclude `sample_file`.
    - Across multiple real providers covering the same UTC instant (or same `Asia/Kolkata`
      session date for `'1d'`/`'1w'` bars), the highest-priority valid source wins
      (`DEFAULT_REAL_SOURCE_PRIORITY` by default), excluded counts and OHLCV conflicts
      are recorded in `warnings`, and output bars remain strictly chronological.
    """
    is_synthetic = instrument.is_sample == 1 or instrument.provenance == "synthetic_sample"
    clean_tf = timeframe.strip()
    if source is not None:
        clean_src = source.strip()
        if is_synthetic and clean_src != SAMPLE_SOURCE:
            raise ProvenanceMismatchError(
                f"Synthetic instrument {instrument.symbol}@{instrument.exchange} cannot load source '{clean_src}'."
            )
        if not is_synthetic and clean_src == SAMPLE_SOURCE:
            raise ProvenanceMismatchError(
                f"Real instrument {instrument.symbol}@{instrument.exchange} cannot load '{SAMPLE_SOURCE}'."
            )
        priority_tuple: tuple[str, ...] = (clean_src,)
    elif is_synthetic:
        priority_tuple = (SAMPLE_SOURCE,)
    elif source_priority is not None:
        priority_tuple = tuple(s.strip() for s in source_priority if s and s.strip())
    else:
        priority_tuple = DEFAULT_REAL_SOURCE_PRIORITY

    stmt = (
        select(Candle)
        .where(
            Candle.instrument_id == instrument.id,
            Candle.timeframe == clean_tf,
        )
        .order_by(Candle.bar_time.asc(), Candle.source.asc())
    )
    if source is not None:
        stmt = stmt.where(Candle.source == source.strip())

    raw_rows = list(session.scalars(stmt).all())
    warnings: list[str] = []
    valid_rows: list[Candle] = []
    contaminated_counts: dict[str, int] = {}

    for row in raw_rows:
        if is_synthetic and row.source != SAMPLE_SOURCE:
            contaminated_counts[row.source] = contaminated_counts.get(row.source, 0) + 1
            continue
        if not is_synthetic and row.source == SAMPLE_SOURCE:
            contaminated_counts[row.source] = contaminated_counts.get(row.source, 0) + 1
            continue
        valid_rows.append(row)

    for bad_src, cnt in sorted(contaminated_counts.items()):
        warnings.append(
            f"excluded_provenance_violation:{bad_src} ({cnt} bars blocked to preserve synthetic/real isolation)"
        )

    is_session_bucketed = clean_tf in {"1d", "1w"}
    buckets: dict[object, list[Candle]] = {}
    for row in valid_rows:
        utc_dt = row.bar_time.astimezone(timezone.utc)
        key: object = utc_dt.astimezone(MARKET_TZ).date() if is_session_bucketed else utc_dt
        buckets.setdefault(key, []).append(row)

    resolved_bars: list[Bar] = []
    selected_sources_set: set[str] = set()
    excluded_sources: dict[str, int] = {}
    conflict_count = 0
    conflict_samples: list[str] = []

    for bucket_key in sorted(buckets.keys()):
        candidates = buckets[bucket_key]
        ranked = sorted(
            candidates,
            key=lambda r: (
                _source_rank(r.source, priority_tuple),
                r.bar_time.astimezone(timezone.utc),
            ),
        )
        winner = ranked[0]
        selected_sources_set.add(winner.source)
        winner_ohlcv = (
            price(winner.open),
            price(winner.high),
            price(winner.low),
            price(winner.close),
            winner.volume,
        )
        winner_label = (
            winner.bar_time.astimezone(MARKET_TZ).date().isoformat()
            if is_session_bucketed
            else winner.bar_time.astimezone(timezone.utc).isoformat()
        )
        bucket_had_conflict = False
        for loser in ranked[1:]:
            excluded_sources[loser.source] = excluded_sources.get(loser.source, 0) + 1
            loser_ohlcv = (
                price(loser.open),
                price(loser.high),
                price(loser.low),
                price(loser.close),
                loser.volume,
            )
            if loser_ohlcv != winner_ohlcv:
                bucket_had_conflict = True
                if len(conflict_samples) < 5:
                    conflict_samples.append(
                        f"{winner_label} (kept {winner.source} close={winner_ohlcv[3]}, excluded {loser.source} close={loser_ohlcv[3]})"
                    )
        if bucket_had_conflict:
            conflict_count += 1
        resolved_bars.append(_candle_to_bar(instrument, winner))

    if excluded_sources:
        summary_excl = ", ".join(
            f"{src}={cnt}" for src, cnt in sorted(excluded_sources.items())
        )
        warnings.append(
            f"source_resolution_excluded_overlap: kept {sorted(selected_sources_set)} over {summary_excl}"
        )
    if conflict_count > 0:
        warnings.append(
            f"conflicting_source_ohlcv:{conflict_count} timestamps disagreed ({'; '.join(conflict_samples)})"
        )

    return ResolvedCandleSeries(
        bars=resolved_bars,
        selected_sources=sorted(selected_sources_set),
        excluded_sources=excluded_sources,
        conflict_count=conflict_count,
        warnings=warnings,
        source_priority=priority_tuple,
    )


def resolve_latest_bar(
    session: Session,
    *,
    instrument: Instrument,
    timeframe: str = "1d",
    source: str | None = None,
    source_priority: Sequence[str] | None = None,
) -> Bar | None:
    """Return the latest deterministically resolved candle bar for an instrument."""
    resolved = resolve_candles_as_bars(
        session,
        instrument=instrument,
        timeframe=timeframe,
        source=source,
        source_priority=source_priority,
    )
    return resolved.bars[-1] if resolved.bars else None


def resolve_adjusted_bars(
    session: Session,
    *,
    instrument: Instrument,
    timeframe: str = "1d",
    source: str | None = None,
    source_priority: Sequence[str] | None = None,
    adjustment_mode: AdjustmentMode = "split_bonus",
    as_of_date: date | None = None,
) -> tuple[ResolvedCandleSeries, AdjustedSeriesResult]:
    """Load deterministically resolved bars and build a separate CA-adjusted research view."""
    resolved = resolve_candles_as_bars(
        session,
        instrument=instrument,
        timeframe=timeframe,
        source=source,
        source_priority=source_priority,
    )
    db_actions = list_corporate_actions(session, instrument_id=instrument.id)
    adjusted = adjust_bars_for_corporate_actions(
        resolved.bars,
        to_corporate_action_inputs(db_actions),
        mode=adjustment_mode,
        as_of_date=as_of_date,
    )
    return resolved, adjusted


def load_candles_as_bars(
    session: Session,
    *,
    instrument: Instrument,
    timeframe: str = "1d",
    source: str | None = None,
    source_priority: Sequence[str] | None = None,
) -> list[Bar]:
    """Load chronologically ordered canonical bars using deterministic source resolution."""
    return resolve_candles_as_bars(
        session,
        instrument=instrument,
        timeframe=timeframe,
        source=source,
        source_priority=source_priority,
    ).bars


def record_corporate_actions(
    session: Session,
    *,
    instrument: Instrument,
    actions: list[CorporateActionRecord],
) -> list[CorporateAction]:
    """Idempotently persist corporate action metadata (dividends, splits, bonuses)."""
    if not actions:
        return []
    existing_keys = set(
        session.execute(
            select(
                CorporateAction.action_type,
                CorporateAction.ex_date,
                CorporateAction.source,
            ).where(CorporateAction.instrument_id == instrument.id)
        ).all()
    )
    created: list[CorporateAction] = []
    for item in actions:
        action_type = item.action_type.strip().lower()
        if action_type not in {"dividend", "split", "bonus", "rights", "merger", "other"}:
            raise ValueError(f"Unsupported corporate action type: {item.action_type!r}")
        source = (item.source or "historical_import").strip()
        key = (action_type, item.ex_date, source)
        if key in existing_keys:
            continue
        row = CorporateAction(
            instrument_id=instrument.id,
            action_type=action_type,
            ex_date=item.ex_date,
            ratio_numerator=(
                price(item.ratio_numerator) if item.ratio_numerator is not None else None
            ),
            ratio_denominator=(
                price(item.ratio_denominator) if item.ratio_denominator is not None else None
            ),
            cash_amount=(
                money(item.cash_amount, allow_negative=False)
                if item.cash_amount is not None
                else None
            ),
            source=source,
            notes=item.notes.strip(),
        )
        session.add(row)
        created.append(row)
        existing_keys.add(key)

    session.flush()
    return created


def list_corporate_actions(
    session: Session,
    *,
    instrument_id: str,
) -> list[CorporateAction]:
    if session.get(Instrument, instrument_id) is None:
        raise LookupError(f"Instrument not found: {instrument_id}")
    return list(
        session.scalars(
            select(CorporateAction)
            .where(CorporateAction.instrument_id == instrument_id)
            .order_by(CorporateAction.ex_date.asc(), CorporateAction.created_at.asc())
        ).all()
    )


def list_ingestion_logs(
    session: Session,
    *,
    provider: str | None = None,
    symbol: str | None = None,
    limit: int = 100,
) -> list[MarketDataIngestionLog]:
    stmt = select(MarketDataIngestionLog)
    if provider is not None:
        stmt = stmt.where(MarketDataIngestionLog.provider == provider.strip().lower())
    if symbol is not None:
        stmt = stmt.where(MarketDataIngestionLog.symbol == symbol.strip().upper())
    stmt = stmt.order_by(MarketDataIngestionLog.created_at.desc()).limit(limit)
    return list(session.scalars(stmt).all())


def summarize_provider_logs(session: Session) -> dict[str, ProviderLogSummary]:
    """Summarize latest status, last success, and last error per provider from ingestion logs."""
    rows = list(
        session.scalars(
            select(MarketDataIngestionLog).order_by(MarketDataIngestionLog.created_at.desc())
        ).all()
    )
    grouped: dict[str, list[MarketDataIngestionLog]] = {}
    for row in rows:
        grouped.setdefault(row.provider, []).append(row)

    summaries: dict[str, ProviderLogSummary] = {}
    for provider_name, entries in grouped.items():
        latest = entries[0]
        successes = [e for e in entries if e.status in {"success", "partial"}]
        failures = [e for e in entries if e.status in {"failed", "rejected"}]
        last_success_at = successes[0].created_at if successes else None
        last_error_at = failures[0].created_at if failures else None
        last_error_message = (failures[0].error_message or None) if failures else None
        summaries[provider_name] = ProviderLogSummary(
            last_status=latest.status,
            last_success_at=last_success_at,
            last_error_at=last_error_at,
            last_error_message=last_error_message,
            recent_success_count=len(successes),
            recent_failure_count=len(failures),
        )
    return summaries


def get_data_coverage(
    session: Session,
    *,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> list[InstrumentCoverageSummary]:
    """Compute persisted data coverage, gaps, duplicates, invalid OHLCV, and corporate-action stats."""
    if calendar_version_seq is not None and calendar_port is None:
        validate_requested_calendar_version_seq(session, calendar_version_seq)

    instruments = list(
        session.scalars(
            select(Instrument).order_by(Instrument.is_sample.asc(), Instrument.symbol.asc())
        ).all()
    )
    all_logs = list(
        session.scalars(
            select(MarketDataIngestionLog).order_by(MarketDataIngestionLog.created_at.desc())
        ).all()
    )
    all_mappings = list(session.scalars(select(InstrumentSymbolMapping)).all())
    all_actions = list(
        session.scalars(select(CorporateAction).order_by(CorporateAction.ex_date.asc())).all()
    )

    mappings_by_inst: dict[str, list[str]] = {}
    for m in all_mappings:
        mappings_by_inst.setdefault(m.instrument_id, []).append(m.provider)

    actions_by_inst: dict[str, list[CorporateAction]] = {}
    for act in all_actions:
        actions_by_inst.setdefault(act.instrument_id, []).append(act)

    logs_by_key: dict[tuple[str, str, str], list[MarketDataIngestionLog]] = {}
    for lg in all_logs:
        logs_by_key.setdefault((lg.symbol, lg.exchange, lg.timeframe), []).append(lg)

    pinned_real: PinnedExchangeCalendar | None = None
    pinned_is_active: bool | None = None
    sample_adapter = SyntheticSampleCalendarAdapter()

    coverage: list[InstrumentCoverageSummary] = []
    for inst in instruments:
        candles = list(
            session.scalars(
                select(Candle)
                .where(Candle.instrument_id == inst.id)
                .order_by(Candle.timeframe.asc(), Candle.bar_time.asc())
            ).all()
        )
        by_tf: dict[str, list[Candle]] = {}
        for c in candles:
            by_tf.setdefault(c.timeframe, []).append(c)

        clean_exch = normalize_exchange_code(inst.exchange)
        timeframes = sorted(by_tf.keys()) if by_tf else ["1d"]
        mapped_providers = sorted(set(mappings_by_inst.get(inst.id, [])))
        inst_actions = actions_by_inst.get(inst.id, [])
        earliest_action = inst_actions[0].ex_date if inst_actions else None
        latest_action = inst_actions[-1].ex_date if inst_actions else None

        for tf in timeframes:
            rows = by_tf.get(tf, [])
            tf_logs = logs_by_key.get((inst.symbol, inst.exchange, tf), [])
            last_log = tf_logs[0] if tf_logs else None
            dup_logged = sum(lg.bars_skipped_duplicate for lg in tf_logs)
            invalid_logged = sum(lg.invalid_bars_count for lg in tf_logs)

            row_cal_seq: int | None = None
            row_cal_tag: str | None = None
            row_cal_mode: str = (
                CalendarMode.SYNTHETIC_SAMPLE.value
                if clean_exch == "SAMPLE"
                else CalendarMode.LEGACY_PRE_0007.value
            )
            row_is_active: bool | None = None

            if rows:
                resolved = resolve_candles_as_bars(session, instrument=inst, timeframe=tf)
                resolved_times_ist = [
                    parse_timestamp(b.bar_time).astimezone(MARKET_TZ).isoformat()
                    for b in resolved.bars
                ]
                if tf == "1d" and resolved_times_ist:
                    if clean_exch == "SAMPLE":
                        missing = missing_exchange_sessions(
                            resolved_times_ist,
                            exchange="SAMPLE",
                            timeframe="1d",
                            calendar=sample_adapter,
                        )
                    else:
                        if pinned_real is None:
                            pinned_real = resolve_pinned_real_calendar(
                                session,
                                calendar_version_seq=calendar_version_seq,
                                calendar_port=calendar_port,
                            )
                            pinned_is_active, _ = resolve_calendar_active_metadata(
                                session,
                                version_seq=pinned_real.version_seq,
                                version_tag=pinned_real.version_tag,
                                calendar_mode=pinned_real.calendar_mode,
                                include_warning=False,
                            )
                        missing = missing_exchange_sessions(
                            resolved_times_ist,
                            exchange=inst.exchange,
                            timeframe="1d",
                            calendar=pinned_real.calendar,
                            version_seq=pinned_real.version_seq,
                        )
                        row_cal_seq = pinned_real.version_seq
                        row_cal_tag = pinned_real.version_tag
                        row_cal_mode = pinned_real.calendar_mode
                        row_is_active = pinned_is_active
                else:
                    missing = []
                dup_series = sum(resolved.excluded_sources.values())
                invalid_stored = sum(
                    1
                    for r in rows
                    if validate_ohlc(r.open, r.high, r.low, r.close, r.volume) != "ok"
                    or r.quality_status != "ok"
                )
                sources = sorted({r.source for r in rows})
                earliest_bt = (
                    parse_timestamp(resolved.bars[0].bar_time).astimezone(timezone.utc)
                    if resolved.bars
                    else rows[0].bar_time.astimezone(timezone.utc)
                )
                latest_bt = (
                    parse_timestamp(resolved.bars[-1].bar_time).astimezone(timezone.utc)
                    if resolved.bars
                    else rows[-1].bar_time.astimezone(timezone.utc)
                )
                canonical_count = len(resolved.bars)
            else:
                missing = []
                dup_series = 0
                invalid_stored = 0
                sources = []
                earliest_bt = None
                latest_bt = None
                canonical_count = 0

            coverage.append(
                InstrumentCoverageSummary(
                    instrument_id=inst.id,
                    symbol=inst.symbol,
                    exchange=inst.exchange,
                    name=inst.name,
                    provenance=inst.provenance,
                    is_sample=bool(inst.is_sample),
                    sector=inst.sector,
                    isin=inst.isin,
                    timeframe=tf,
                    candle_count=canonical_count,
                    earliest_bar_time=earliest_bt,
                    latest_bar_time=latest_bt,
                    sources=sources,
                    mapped_providers=mapped_providers,
                    missing_sessions_count=len(missing),
                    missing_sessions=missing[:25],
                    duplicate_records_count=dup_series + dup_logged,
                    invalid_ohlcv_count=invalid_stored + invalid_logged,
                    corporate_actions_count=len(inst_actions),
                    earliest_action_date=earliest_action,
                    latest_action_date=latest_action,
                    last_ingested_at=last_log.created_at if last_log else None,
                    last_ingestion_status=last_log.status if last_log else None,
                    calendar_version_seq=row_cal_seq,
                    calendar_version_tag=row_cal_tag,
                    calendar_mode=row_cal_mode,
                    is_active_calendar=row_is_active,
                )
            )
    return coverage


def _write_failure_ingestion_log(
    session: Session,
    *,
    log_session_factory: sessionmaker[Session] | None,
    provider: str,
    instrument_id: str | None,
    symbol: str,
    exchange: str,
    timeframe: str,
    provenance: str,
    status: str,
    bars_fetched: int,
    missing_sessions_count: int,
    invalid_bars_count: int,
    error_message: str,
    calendar_binding: PinnedExchangeCalendar | None = None,
) -> None:
    cal_seq, cal_tag, cal_mode = normalize_calendar_provenance(
        calendar_version_seq=calendar_binding.version_seq if calendar_binding else None,
        calendar_version_tag=calendar_binding.version_tag if calendar_binding else None,
        calendar_mode=(
            calendar_binding.calendar_mode
            if calendar_binding
            else CalendarMode.LEGACY_PRE_0007.value
        ),
    )

    def _build(bound_instrument_id: str | None) -> MarketDataIngestionLog:
        return MarketDataIngestionLog(
            provider=provider,
            instrument_id=bound_instrument_id,
            symbol=symbol,
            exchange=exchange,
            timeframe=timeframe,
            provenance=provenance,
            status=status,
            bars_fetched=bars_fetched,
            bars_inserted=0,
            bars_skipped_duplicate=0,
            missing_sessions_count=missing_sessions_count,
            invalid_bars_count=invalid_bars_count,
            error_message=error_message[:1000],
            calendar_version_seq=cal_seq,
            calendar_version_tag=cal_tag,
            calendar_mode=cal_mode,
        )

    if log_session_factory is not None:
        # Release any active read/write transaction (important for SQLite write locks)
        # before persisting the failure log on an independent committed transaction.
        session.rollback()
        with session_scope(log_session_factory) as log_session:
            committed_inst_id = (
                instrument_id
                if instrument_id and log_session.get(Instrument, instrument_id) is not None
                else None
            )
            log_session.add(_build(committed_inst_id))
        return

    session.add(_build(instrument_id))
    session.flush()


def ingest_from_provider(
    session: Session,
    *,
    registry: ProviderRegistry,
    provider_name: str,
    request: HistoricalFetchRequest,
    holidays: Iterable[date] | None = None,
    allow_missing_sessions: bool = False,
    prevent_duplicate_range: bool = False,
    log_session_factory: sessionmaker[Session] | None = None,
    calendar_version_seq: int | None = None,
    calendar_port: ExchangeCalendarPort | None = None,
) -> ProviderIngestionSummary:
    """Fetch, normalize, validate, and persist NSE/BSE bars from a registered provider.

    Never generates synthetic replacement bars when a provider fails.
    """
    provider = registry.get(provider_name)
    clean_sym, clean_exch = normalize_exchange_symbol(request.symbol, request.exchange)
    if clean_exch == "SAMPLE":
        raise ProvenanceMismatchError(
            "Synthetic SAMPLE instruments cannot be ingested via market-data providers."
        )

    default_prov = (
        "broker_feed"
        if provider.name in {"kite_connect", "upstox", "angel_one"}
        else "historical_import"
    )
    existing_inst = session.scalar(
        select(Instrument).where(
            Instrument.symbol == clean_sym,
            Instrument.exchange == clean_exch,
        )
    )
    if existing_inst is not None and existing_inst.is_sample == 1:
        raise ProvenanceMismatchError(
            f"Instrument {clean_sym}@{clean_exch} is synthetic_sample; refusing real ingestion."
        )

    existing_mapping: InstrumentSymbolMapping | None = None
    if existing_inst is not None:
        existing_mapping = session.scalar(
            select(InstrumentSymbolMapping).where(
                InstrumentSymbolMapping.instrument_id == existing_inst.id,
                InstrumentSymbolMapping.provider == provider.name,
            )
        )

    resolved_request = replace(
        request,
        symbol=clean_sym,
        exchange=clean_exch,
        provider_symbol=request.provider_symbol
        or (existing_mapping.provider_symbol if existing_mapping else None),
        provider_token=request.provider_token
        or (existing_mapping.provider_token if existing_mapping else None),
    )

    try:
        fetch_result = provider.fetch_historical_bars(resolved_request)
    except (MarketDataProviderError, ValueError) as exc:
        _write_failure_ingestion_log(
            session,
            log_session_factory=log_session_factory,
            provider=provider.name,
            instrument_id=existing_inst.id if existing_inst else None,
            symbol=clean_sym,
            exchange=clean_exch,
            timeframe=resolved_request.timeframe,
            provenance=default_prov,
            status="failed",
            bars_fetched=0,
            missing_sessions_count=0,
            invalid_bars_count=0,
            error_message=str(exc),
        )
        raise

    if not fetch_result.bars:
        msg = "Provider returned zero historical bars."
        _write_failure_ingestion_log(
            session,
            log_session_factory=log_session_factory,
            provider=provider.name,
            instrument_id=existing_inst.id if existing_inst else None,
            symbol=clean_sym,
            exchange=clean_exch,
            timeframe=resolved_request.timeframe,
            provenance=fetch_result.provenance,
            status="rejected",
            bars_fetched=0,
            missing_sessions_count=0,
            invalid_bars_count=0,
            error_message=msg,
        )
        raise ValueError(msg)

    calendar_binding = resolve_exchange_calendar(
        session,
        exchange=clean_exch,
        calendar_version_seq=calendar_version_seq,
        calendar_port=calendar_port,
    )
    _cal_b, issues, _unused_missing = validate_series_calendar(
        session,
        fetch_result.bars,
        exchange=clean_exch,
        timeframe=resolved_request.timeframe,
        calendar_binding=calendar_binding,
        check_missing_sessions=False,
    )

    invalid_count = sum(
        1
        for bar in fetch_result.bars
        if validate_ohlc(bar.open, bar.high, bar.low, bar.close, bar.volume) != "ok"
    )
    if issues:
        msg = f"Market data failed validation: {'; '.join(issues)}"
        _write_failure_ingestion_log(
            session,
            log_session_factory=log_session_factory,
            provider=provider.name,
            instrument_id=existing_inst.id if existing_inst else None,
            symbol=clean_sym,
            exchange=clean_exch,
            timeframe=resolved_request.timeframe,
            provenance=fetch_result.provenance,
            status="rejected",
            bars_fetched=len(fetch_result.bars),
            missing_sessions_count=0,
            invalid_bars_count=invalid_count,
            error_message=msg,
            calendar_binding=calendar_binding,
        )
        raise ValueError(msg)

    missing_sessions = missing_exchange_sessions(
        [bar.bar_time for bar in fetch_result.bars],
        exchange=clean_exch,
        timeframe=resolved_request.timeframe,
        calendar=calendar_binding.calendar,
        version_seq=calendar_binding.version_seq,
    )
    if missing_sessions and not allow_missing_sessions:
        msg = (
            f"Missing exchange trading sessions detected ({len(missing_sessions)}): "
            f"{', '.join(missing_sessions[:5])}"
        )
        _write_failure_ingestion_log(
            session,
            log_session_factory=log_session_factory,
            provider=provider.name,
            instrument_id=existing_inst.id if existing_inst else None,
            symbol=clean_sym,
            exchange=clean_exch,
            timeframe=resolved_request.timeframe,
            provenance=fetch_result.provenance,
            status="rejected",
            bars_fetched=len(fetch_result.bars),
            missing_sessions_count=len(missing_sessions),
            invalid_bars_count=0,
            error_message=msg,
            calendar_binding=calendar_binding,
        )
        raise ValueError(msg)

    if existing_inst is not None and prevent_duplicate_range:
        existing_utc_times = set(
            session.scalars(
                select(Candle.bar_time).where(
                    Candle.instrument_id == existing_inst.id,
                    Candle.timeframe == resolved_request.timeframe,
                )
            ).all()
        )
        overlap_count = sum(
            1
            for bar in fetch_result.bars
            if parse_timestamp(bar.bar_time).astimezone(timezone.utc) in existing_utc_times
        )
        if overlap_count > 0:
            msg = (
                f"Duplicate ingestion prevented: {overlap_count} of {len(fetch_result.bars)} "
                f"bars already exist for {clean_sym}@{clean_exch} ({resolved_request.timeframe})."
            )
            _write_failure_ingestion_log(
                session,
                log_session_factory=log_session_factory,
                provider=provider.name,
                instrument_id=existing_inst.id,
                symbol=clean_sym,
                exchange=clean_exch,
                timeframe=resolved_request.timeframe,
                provenance=fetch_result.provenance,
                status="rejected",
                bars_fetched=len(fetch_result.bars),
                missing_sessions_count=len(missing_sessions),
                invalid_bars_count=0,
                error_message=msg,
                calendar_binding=calendar_binding,
            )
            raise ValueError(msg)

    meta = fetch_result.instrument_metadata
    instrument = get_or_create_instrument(
        session,
        symbol=clean_sym,
        exchange=clean_exch,
        name=meta.name if meta else None,
        currency=meta.currency if meta else "INR",
        is_sample=False,
        provenance=fetch_result.provenance,
        sector=resolved_request.sector or (meta.sector if meta else None),
        isin=resolved_request.isin or (meta.isin if meta else None),
        lot_size=meta.lot_size if meta else 1,
        allow_real_provenance_coexistence=True,
    )

    mapping_symbol = (
        resolved_request.provider_symbol
        or (meta.provider_symbol if meta and meta.provider_symbol else None)
        or clean_sym
    )
    mapping = register_instrument_mapping(
        session,
        instrument=instrument,
        provider=provider.name,
        exchange=clean_exch,
        provider_symbol=mapping_symbol,
        provider_token=resolved_request.provider_token or (meta.provider_token if meta else None),
    )

    _, inserted_candles = ingest_bars(
        session,
        fetch_result.bars,
        instrument=instrument,
        provenance=fetch_result.provenance,
        check_missing_sessions=False,
        allow_real_provenance_coexistence=True,
        calendar_version_seq=calendar_binding.version_seq,
        calendar_port=calendar_binding.calendar,
    )
    inserted_actions = record_corporate_actions(
        session,
        instrument=instrument,
        actions=fetch_result.corporate_actions,
    )

    total_candles = len(
        session.scalars(
            select(Candle.id).where(
                Candle.instrument_id == instrument.id,
                Candle.timeframe == resolved_request.timeframe,
            )
        ).all()
    )

    fetched_count = len(fetch_result.bars)
    inserted_count = len(inserted_candles)
    skipped_dup_count = max(0, fetched_count - inserted_count)
    warnings = list(fetch_result.warnings)
    if missing_sessions:
        warnings.append(f"missing_exchange_sessions:{len(missing_sessions)}")

    status_label = "partial" if missing_sessions else "success"
    log_row = MarketDataIngestionLog(
        provider=provider.name,
        instrument_id=instrument.id,
        symbol=clean_sym,
        exchange=clean_exch,
        timeframe=resolved_request.timeframe,
        provenance=fetch_result.provenance,
        status=status_label,
        bars_fetched=fetched_count,
        bars_inserted=inserted_count,
        bars_skipped_duplicate=skipped_dup_count,
        missing_sessions_count=len(missing_sessions),
        invalid_bars_count=0,
        error_message="; ".join(warnings)[:1000],
        calendar_version_seq=calendar_binding.version_seq,
        calendar_version_tag=calendar_binding.version_tag,
        calendar_mode=calendar_binding.calendar_mode,
    )
    session.add(log_row)
    session.flush()

    return ProviderIngestionSummary(
        provider=provider.name,
        provenance=fetch_result.provenance,
        instrument=instrument,
        mapping=mapping,
        candles_fetched=fetched_count,
        candles_inserted=inserted_count,
        candles_skipped_duplicate=skipped_dup_count,
        total_candles=total_candles,
        corporate_actions_inserted=len(inserted_actions),
        missing_sessions=missing_sessions,
        warnings=warnings,
        log_id=log_row.id,
        status=status_label,
    )
