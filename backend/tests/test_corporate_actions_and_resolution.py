"""Phase 4G-1A automated tests for deterministic candle resolution, corporate actions, and open-position continuity."""

from dataclasses import replace
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import math
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.database.session import make_engine, make_session_factory, session_scope
from app.execution.live_disabled import live_order_routing_enabled
from app.main import create_app
from app.market_data.bars import Bar
from app.market_data.calendar import KNOWN_NSE_BSE_HOLIDAYS, MARKET_TZ
from app.market_data.corporate_actions import (
    CorporateActionConflictError,
    CorporateActionInput,
    CorporateActionValidationError,
    DoubleAdjustmentError,
    adjust_bars_for_corporate_actions,
    compute_position_continuity,
)
from app.market_data.providers import CorporateActionRecord
from app.models.tables import Account, Candle, CorporateAction, JournalEntry, Position, PositionCorporateAction
from app.research import MultiStockScanFilters, run_research_backtest, run_walk_forward_validation, scan_market_universe
from app.services import (
    apply_corporate_actions_to_position,
    close_open_position,
    create_order,
    create_paper_account,
    execute_paper_order,
    get_or_create_instrument,
    get_portfolio_summary,
    ingest_bars,
    list_position_corporate_actions,
    open_position,
    reconcile_account_positions_corporate_actions,
    record_corporate_actions,
    resolve_adjusted_bars,
    resolve_candles_as_bars,
    resolve_latest_bar,
)
from app.services.exceptions import ProvenanceMismatchError
from calendar_test_helpers import seed_test_verified_calendar

REPO_ROOT = Path(__file__).resolve().parents[2]


def _setup_factory(tmp_path: Path, name: str = "phase4g1a.db"):
    db_path = tmp_path / name
    db_url = f"sqlite:///{db_path.as_posix()}"
    cfg = Config(str(REPO_ROOT / "alembic.ini"))
    cfg.set_main_option("script_location", str(REPO_ROOT / "backend" / "alembic"))
    cfg.set_main_option("sqlalchemy.url", db_url)
    command.upgrade(cfg, "head")
    engine = make_engine(db_url)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))
    return db_url, engine, make_session_factory(engine)


def _trading_days(start_day: date, count: int) -> list[date]:
    days: list[date] = []
    cur = start_day
    while len(days) < count:
        if cur.weekday() < 5 and cur not in KNOWN_NSE_BSE_HOLIDAYS:
            days.append(cur)
        cur += timedelta(days=1)
    return days


def _make_bars_from_closes(
    *,
    symbol: str = "RELIANCE",
    exchange: str = "NSE",
    source: str = "historical_csv",
    start_day: date = date(2024, 1, 1),
    closes: list[Decimal],
    volume: int = 10000,
    hour_ist: int = 9,
    minute_ist: int = 15,
) -> list[Bar]:
    days = _trading_days(start_day, len(closes))
    bars: list[Bar] = []
    for d, c in zip(days, closes):
        ts = datetime(d.year, d.month, d.day, hour_ist, minute_ist, tzinfo=MARKET_TZ)
        o = (c * Decimal("0.995")).quantize(Decimal("0.0001"))
        h = (c * Decimal("1.015")).quantize(Decimal("0.0001"))
        l = (c * Decimal("0.985")).quantize(Decimal("0.0001"))
        bars.append(
            Bar(
                symbol=symbol,
                exchange=exchange,
                timeframe="1d",
                bar_time=ts.isoformat(),
                open=o,
                high=max(o, h, l, c),
                low=min(o, h, l, c),
                close=c.quantize(Decimal("0.0001")),
                volume=volume,
                source=source,
                quality_status="ok",
            )
        )
    return bars


def test_source_priority_resolution_and_duplicate_timestamp_prevention(tmp_path: Path) -> None:
    _, engine, factory = _setup_factory(tmp_path)
    try:
        csv_bars = _make_bars_from_closes(
            symbol="RELIANCE",
            exchange="NSE",
            source="historical_csv",
            closes=[Decimal("2500"), Decimal("2510"), Decimal("2520"), Decimal("2530")],
            hour_ist=9,
            minute_ist=15,
        )
        # Overlapping session from Kite (00:00 IST on 2024-01-02/03 -> different UTC hour, same IST trading session)
        kite_bars = _make_bars_from_closes(
            symbol="RELIANCE",
            exchange="NSE",
            source="kite_connect",
            start_day=date(2024, 1, 2),
            closes=[Decimal("2510"), Decimal("2520")],
            hour_ist=0,
            minute_ist=0,
        )
        upstox_bars = _make_bars_from_closes(
            symbol="RELIANCE",
            exchange="NSE",
            source="upstox",
            start_day=date(2024, 1, 2),
            closes=[Decimal("2510")],
            hour_ist=0,
            minute_ist=0,
        )

        with session_scope(factory) as session:
            inst, _ = ingest_bars(
                session, csv_bars, provenance="historical_import", allow_real_provenance_coexistence=True
            )
            ingest_bars(
                session, upstox_bars, provenance="broker_feed", allow_real_provenance_coexistence=True
            )
            ingest_bars(
                session, kite_bars, provenance="broker_feed", allow_real_provenance_coexistence=True
            )

            first = resolve_candles_as_bars(session, instrument=inst, timeframe="1d")
            second = resolve_candles_as_bars(session, instrument=inst, timeframe="1d")

            assert first == second
            assert len(first.bars) == 4
            assert [b.source for b in first.bars] == [
                "historical_csv",
                "kite_connect",
                "kite_connect",
                "historical_csv",
            ]
            assert first.conflict_count == 0
            assert first.excluded_sources == {"historical_csv": 2, "upstox": 1}
            assert any("source_resolution_excluded_overlap" in w for w in first.warnings)

            # Custom reversed priority selects historical_csv cleanly on overlapping dates
            custom = resolve_candles_as_bars(
                session,
                instrument=inst,
                timeframe="1d",
                source_priority=("historical_csv", "upstox", "kite_connect"),
            )
            assert [b.source for b in custom.bars] == ["historical_csv"] * 4
            latest = resolve_latest_bar(session, instrument=inst, timeframe="1d")
            assert latest is not None and latest.close == Decimal("2530.0000")
            assert live_order_routing_enabled() is False
    finally:
        engine.dispose()


def test_conflicting_source_ohlcv_surfaces_warning_and_keeps_canonical(tmp_path: Path) -> None:
    _, engine, factory = _setup_factory(tmp_path)
    try:
        csv_bars = _make_bars_from_closes(
            symbol="TCS",
            exchange="NSE",
            source="historical_csv",
            closes=[Decimal("3800"), Decimal("3810")],
        )
        kite_bars = _make_bars_from_closes(
            symbol="TCS",
            exchange="NSE",
            source="kite_connect",
            closes=[Decimal("3800"), Decimal("3845")],
            hour_ist=0,
            minute_ist=0,
        )
        with session_scope(factory) as session:
            inst, _ = ingest_bars(
                session, csv_bars, provenance="historical_import", allow_real_provenance_coexistence=True
            )
            ingest_bars(
                session, kite_bars, provenance="broker_feed", allow_real_provenance_coexistence=True
            )
            resolved = resolve_candles_as_bars(session, instrument=inst, timeframe="1d")
            assert len(resolved.bars) == 2
            assert resolved.bars[1].source == "kite_connect"
            assert resolved.bars[1].close == Decimal("3845.0000")
            assert resolved.conflict_count == 1
            assert any(w.startswith("conflicting_source_ohlcv:1") for w in resolved.warnings)
    finally:
        engine.dispose()


def test_synthetic_real_isolation_strictly_enforced(tmp_path: Path) -> None:
    _, engine, factory = _setup_factory(tmp_path)
    try:
        with session_scope(factory) as session:
            real_inst = get_or_create_instrument(
                session,
                symbol="INFY",
                exchange="NSE",
                is_sample=False,
                provenance="historical_import",
            )
            real_bar = _make_bars_from_closes(
                symbol="INFY", exchange="NSE", source="historical_csv", closes=[Decimal("1500")]
            )[0]
            # Simulate direct/corrupt DB insertion mixing synthetic row into real instrument
            session.add(
                Candle(
                    instrument_id=real_inst.id,
                    timeframe="1d",
                    bar_time=datetime(2024, 1, 1, 3, 45, tzinfo=timezone.utc),
                    open=real_bar.open,
                    high=real_bar.high,
                    low=real_bar.low,
                    close=real_bar.close,
                    volume=real_bar.volume,
                    source="historical_csv",
                    quality_status="ok",
                )
            )
            session.add(
                Candle(
                    instrument_id=real_inst.id,
                    timeframe="1d",
                    bar_time=datetime(2024, 1, 2, 3, 45, tzinfo=timezone.utc),
                    open=Decimal("99.0000"),
                    high=Decimal("101.0000"),
                    low=Decimal("98.0000"),
                    close=Decimal("100.0000"),
                    volume=500,
                    source="sample_file",
                    quality_status="ok",
                )
            )
            session.flush()

            resolved = resolve_candles_as_bars(session, instrument=real_inst, timeframe="1d")
            assert len(resolved.bars) == 1
            assert resolved.bars[0].source == "historical_csv"
            assert any("excluded_provenance_violation:sample_file" in w for w in resolved.warnings)

            with pytest.raises(ProvenanceMismatchError):
                resolve_candles_as_bars(
                    session, instrument=real_inst, timeframe="1d", source="sample_file"
                )
    finally:
        engine.dispose()


def test_split_bonus_adjustments_and_raw_ohlcv_immutability(tmp_path: Path) -> None:
    _, engine, factory = _setup_factory(tmp_path)
    closes = [Decimal("1000"), Decimal("1020"), Decimal("515"), Decimal("520")]
    raw_bars = _make_bars_from_closes(
        symbol="HDFCBANK", exchange="NSE", source="historical_csv", closes=closes
    )
    day2 = datetime.fromisoformat(raw_bars[2].bar_time).astimezone(MARKET_TZ).date()

    # 2:1 split on bar index 2
    split_ca = CorporateActionInput(
        action_id="ca-split-2-1",
        action_type="split",
        ex_date=day2,
        ratio_numerator=Decimal("2"),
        ratio_denominator=Decimal("1"),
        source="historical_csv",
    )
    res_split = adjust_bars_for_corporate_actions(raw_bars, [split_ca], mode="split_bonus")
    assert res_split.raw_bars[0].close == Decimal("1000.0000")  # Raw immutable
    assert res_split.raw_bars[0].is_adjusted is False
    assert res_split.adjusted_bars[0].close == Decimal("500.0000")
    assert res_split.adjusted_bars[0].volume == 20000
    assert res_split.adjusted_bars[1].close == Decimal("510.0000")
    # Ex-date itself and later are untouched
    assert res_split.adjusted_bars[2].close == Decimal("515.0000")
    assert res_split.adjusted_bars[2].volume == 10000
    assert res_split.applied_actions[0].share_factor == Decimal("2.000000")
    assert res_split.applied_actions[0].bars_affected == 2

    # 1:1 Indian bonus convention (1 free share per 1 held => 2x shares, 0.5x pre-ex price)
    bonus_1_1 = CorporateActionInput(
        action_id="ca-bonus-1-1",
        action_type="bonus",
        ex_date=day2,
        ratio_numerator=Decimal("1"),
        ratio_denominator=Decimal("1"),
        source="historical_csv",
    )
    res_bonus_11 = adjust_bars_for_corporate_actions(raw_bars, [bonus_1_1], mode="split_bonus")
    assert res_bonus_11.adjusted_bars[0].close == Decimal("500.0000")
    assert res_bonus_11.adjusted_bars[0].volume == 20000

    # 1:2 bonus (1 free per 2 held => 1.5x shares, 2/3x price)
    bonus_1_2 = CorporateActionInput(
        action_id="ca-bonus-1-2",
        action_type="bonus",
        ex_date=day2,
        ratio_numerator=Decimal("1"),
        ratio_denominator=Decimal("2"),
        source="historical_csv",
    )
    res_bonus_12 = adjust_bars_for_corporate_actions(raw_bars, [bonus_1_2], mode="split_bonus")
    assert res_bonus_12.adjusted_bars[0].close == Decimal("666.6667")
    assert res_bonus_12.adjusted_bars[0].volume == 15000

    # Persist to DB and confirm resolve_adjusted_bars leaves stored raw Candle rows immutable
    try:
        with session_scope(factory) as session:
            inst, _ = ingest_bars(session, raw_bars, provenance="historical_import")
            record_corporate_actions(
                session,
                instrument=inst,
                actions=[
                    CorporateActionRecord(
                        symbol=inst.symbol,
                        exchange=inst.exchange,
                        action_type="split",
                        ex_date=day2,
                        ratio_numerator=Decimal("2"),
                        ratio_denominator=Decimal("1"),
                        source="historical_csv",
                    )
                ],
            )
            _, adj = resolve_adjusted_bars(session, instrument=inst, adjustment_mode="split_bonus")
            assert adj.adjusted_bars[0].close == Decimal("500.0000")
            db_first = session.scalar(
                select(Candle)
                .where(Candle.instrument_id == inst.id)
                .order_by(Candle.bar_time.asc())
                .limit(1)
            )
            assert db_first is not None and db_first.close == Decimal("1000.0000")
    finally:
        engine.dispose()


def test_dividend_modes_multiple_actions_and_chronology() -> None:
    closes = [Decimal("1000"), Decimal("1000"), Decimal("500"), Decimal("500"), Decimal("480")]
    raw_bars = _make_bars_from_closes(
        symbol="ITC", exchange="NSE", source="historical_csv", closes=closes
    )
    ex_split = datetime.fromisoformat(raw_bars[2].bar_time).astimezone(MARKET_TZ).date()
    ex_div = datetime.fromisoformat(raw_bars[4].bar_time).astimezone(MARKET_TZ).date()

    actions = [
        CorporateActionInput(
            action_id="ca-1-split",
            action_type="split",
            ex_date=ex_split,
            ratio_numerator=Decimal("2"),
            ratio_denominator=Decimal("1"),
            source="historical_csv",
        ),
        CorporateActionInput(
            action_id="ca-2-div",
            action_type="dividend",
            ex_date=ex_div,
            cash_amount=Decimal("25"),  # pre-ex bar[3] raw close is 500 -> factor = 475/500 = 0.95
            source="historical_csv",
        ),
    ]

    unadj = adjust_bars_for_corporate_actions(raw_bars, actions, mode="unadjusted")
    assert [b.close for b in unadj.adjusted_bars] == [c.quantize(Decimal("0.0001")) for c in closes]

    sb_only = adjust_bars_for_corporate_actions(raw_bars, actions, mode="split_bonus")
    assert sb_only.adjusted_bars[0].close == Decimal("500.0000")
    assert sb_only.adjusted_bars[2].close == Decimal("500.0000")
    assert any("dividend_unadjusted" in w for w in sb_only.warnings)

    total_ret = adjust_bars_for_corporate_actions(raw_bars, actions, mode="split_bonus_dividend")
    # Bar 0/1 (< ex_split & < ex_div): 1000 * 0.5 * 0.95 = 475.0000; Vol = 20000
    # Bar 2/3 (>= ex_split, < ex_div): 500 * 0.95 = 475.0000; Vol = 10000
    # Bar 4 (>= ex_div): 480.0000; Vol = 10000
    assert total_ret.adjusted_bars[0].close == Decimal("475.0000")
    assert total_ret.adjusted_bars[0].volume == 20000
    assert total_ret.adjusted_bars[2].close == Decimal("475.0000")
    assert total_ret.adjusted_bars[2].volume == 10000
    assert total_ret.adjusted_bars[4].close == Decimal("480.0000")


def test_no_double_adjustment_and_ca_validation_conflicts() -> None:
    raw_bars = _make_bars_from_closes(closes=[Decimal("400"), Decimal("205")])
    ex_d = datetime.fromisoformat(raw_bars[1].bar_time).astimezone(MARKET_TZ).date()
    split = CorporateActionInput(
        action_id="ca-s",
        action_type="split",
        ex_date=ex_d,
        ratio_numerator=Decimal("2"),
        ratio_denominator=Decimal("1"),
        source="historical_csv",
    )
    once = adjust_bars_for_corporate_actions(raw_bars, [split], mode="split_bonus")
    with pytest.raises(DoubleAdjustmentError):
        adjust_bars_for_corporate_actions(once.adjusted_bars, [split], mode="split_bonus")
    # Passing already_applied_action_ids skips previously applied actions without scaling again
    idempotent = adjust_bars_for_corporate_actions(
        raw_bars,
        [split],
        mode="split_bonus",
        already_applied_action_ids=frozenset({"ca-s"}),
    )
    assert any("skipped_already_applied_action:ca-s" in w for w in idempotent.warnings)
    assert idempotent.adjusted_bars[0].close == Decimal("400.0000")

    with pytest.raises(CorporateActionValidationError):
        adjust_bars_for_corporate_actions(
            raw_bars,
            [
                CorporateActionInput(
                    action_id="bad-split",
                    action_type="split",
                    ex_date=ex_d,
                    ratio_numerator=Decimal("0"),
                    ratio_denominator=Decimal("1"),
                )
            ],
            mode="split_bonus",
        )

    with pytest.raises(CorporateActionValidationError):
        adjust_bars_for_corporate_actions(
            raw_bars,
            [
                CorporateActionInput(
                    action_id="bad-div",
                    action_type="dividend",
                    ex_date=ex_d,
                    cash_amount=Decimal("450"),
                )
            ],
            mode="split_bonus_dividend",
        )

    with pytest.raises(CorporateActionConflictError):
        adjust_bars_for_corporate_actions(
            raw_bars,
            [
                CorporateActionInput(
                    action_id="c1",
                    action_type="split",
                    ex_date=ex_d,
                    ratio_numerator=Decimal("2"),
                    ratio_denominator=Decimal("1"),
                    source="historical_csv",
                ),
                CorporateActionInput(
                    action_id="c2",
                    action_type="split",
                    ex_date=ex_d,
                    ratio_numerator=Decimal("5"),
                    ratio_denominator=Decimal("1"),
                    source="kite_connect",
                ),
            ],
            mode="split_bonus",
        )


def test_ex_date_causality_and_walk_forward_no_lookahead() -> None:
    days = _trading_days(date(2023, 1, 2), 270)
    # Rising series that has a 2:1 split at index 240 (only affecting late history, NOT Fold 1 train/test)
    raw_bars: list[Bar] = []
    split_day = days[240]
    for i, d in enumerate(days):
        base = 200.0 + i * 2.5 + math.sin(i / 4.0) * 12.0
        px = Decimal(f"{base:.4f}")
        if d >= split_day:
            px = (px / Decimal("2")).quantize(Decimal("0.0001"))
        ts = datetime(d.year, d.month, d.day, 9, 15, tzinfo=MARKET_TZ)
        o = (px * Decimal("0.996")).quantize(Decimal("0.0001"))
        h = (px * Decimal("1.02")).quantize(Decimal("0.0001"))
        l = (px * Decimal("0.985")).quantize(Decimal("0.0001"))
        raw_bars.append(
            Bar(
                symbol="TESTWF",
                exchange="NSE",
                timeframe="1d",
                bar_time=ts.isoformat(),
                open=o,
                high=max(o, h, l, px),
                low=min(o, h, l, px),
                close=px,
                volume=50000 if d < split_day else 100000,
                source="historical_csv",
                quality_status="ok",
            )
        )

    split_action = CorporateActionInput(
        action_id="wf-split",
        action_type="split",
        ex_date=split_day,
        ratio_numerator=Decimal("2"),
        ratio_denominator=Decimal("1"),
        source="historical_csv",
    )

    # Boundary check: as_of_date strictly prior to ex_date ignores future split
    before_ex = adjust_bars_for_corporate_actions(
        raw_bars[:239], [split_action], mode="split_bonus", as_of_date=days[238]
    )
    assert before_ex.applied_actions == []
    assert before_ex.adjusted_bars[0].close == raw_bars[0].close

    wf_without_ca = run_walk_forward_validation(
        strategy_code="quant_mean_reversion",
        bars_by_symbol={"TESTWF@NSE": raw_bars},
        n_splits=3,
        train_ratio=Decimal("0.70"),
        embargo_bars=1,
        adjustment_mode="split_bonus",
    )
    wf_with_future_ca = run_walk_forward_validation(
        strategy_code="quant_mean_reversion",
        bars_by_symbol={"TESTWF@NSE": raw_bars},
        corporate_actions_by_symbol={"TESTWF@NSE": [split_action]},
        n_splits=3,
        train_ratio=Decimal("0.70"),
        embargo_bars=1,
        adjustment_mode="split_bonus",
    )
    # Fold 1 finishes strictly before day index 150 -> Fold 1 IS & OOS metrics must match identically!
    f1_no = wf_without_ca.folds[0]
    f1_yes = wf_with_future_ca.folds[0]
    assert date.fromisoformat(f1_yes.test_end) < split_day
    assert f1_yes.is_total_return_pct == f1_no.is_total_return_pct
    assert f1_yes.oos_total_return_pct == f1_no.oos_total_return_pct


def test_backtest_open_position_continuity_prevents_false_stop_loss() -> None:
    # Construct sample_sma_volume entry around bar 20-21 at ~1000, then 2:1 split at bar 25, followed by rally to 560 (=1120 pre-split)
    pre_closes = [Decimal("960")] * 20 + [Decimal("1000"), Decimal("1002"), Decimal("1015"), Decimal("1025"), Decimal("1030")]
    post_closes = [Decimal("520"), Decimal("535"), Decimal("550"), Decimal("565"), Decimal("580")]
    days = _trading_days(date(2024, 1, 1), len(pre_closes) + len(post_closes))
    split_ex_date = days[25]
    bars: list[Bar] = []
    for idx, (d, close_val) in enumerate(zip(days, pre_closes + post_closes)):
        ts = datetime(d.year, d.month, d.day, 9, 15, tzinfo=MARKET_TZ)
        vol = 500000 if idx < 20 else (1500000 if idx < 25 else 2500000)
        if idx == 20:
            vol = 2000000
        open_p = (close_val * Decimal("0.996")).quantize(Decimal("0.0001"))
        bars.append(
            Bar(
                symbol="SPLITTEST",
                exchange="NSE",
                timeframe="1d",
                bar_time=ts.isoformat(),
                open=open_p,
                high=(close_val * Decimal("1.01")).quantize(Decimal("0.0001")),
                low=(close_val * Decimal("0.99")).quantize(Decimal("0.0001")),
                close=close_val.quantize(Decimal("0.0001")),
                volume=vol,
                source="historical_csv",
                quality_status="ok",
            )
        )

    split_ca = CorporateActionInput(
        action_id="ca-split-test",
        action_type="split",
        ex_date=split_ex_date,
        ratio_numerator=Decimal("2"),
        ratio_denominator=Decimal("1"),
        source="historical_csv",
    )

    # Without corporate actions in unadjusted mode, price drop 1030 -> 520 triggers phantom stop_gap
    unadj_no_ca = run_research_backtest(
        strategy_code="sample_sma_volume",
        bars_by_symbol={"SPLITTEST@NSE": bars},
        adjustment_mode="unadjusted",
    )
    assert any(t.exit_reason == "stop_gap" for t in unadj_no_ca.trades)
    assert unadj_no_ca.ending_equity < unadj_no_ca.initial_cash

    # With CA continuity enabled in unadjusted mode, position shares double and stop halves BEFORE open check!
    unadj_with_ca = run_research_backtest(
        strategy_code="sample_sma_volume",
        bars_by_symbol={"SPLITTEST@NSE": bars},
        corporate_actions_by_symbol={"SPLITTEST@NSE": [split_ca]},
        adjustment_mode="unadjusted",
    )
    assert not any(t.exit_reason == "stop_gap" for t in unadj_with_ca.trades)
    assert len(unadj_with_ca.position_adjustments) == 1
    ev = unadj_with_ca.position_adjustments[0]
    assert ev.after_quantity == ev.before_quantity * 2
    assert ev.after_stop_price < ev.before_stop_price
    assert unadj_with_ca.ending_equity > unadj_with_ca.initial_cash


def test_db_position_continuity_fractional_entitlement_and_idempotency(tmp_path: Path) -> None:
    db_url, engine, factory = _setup_factory(tmp_path)
    from app.services import record_risk_decision

    with session_scope(factory) as session:
        acct, _ = create_paper_account(session, name="ca_paper_main", initial_cash=Decimal("500000.00"))
        inst = get_or_create_instrument(
            session, symbol="WIPRO", exchange="NSE", provenance="historical_import", is_sample=False
        )
        bars = _make_bars_from_closes(
            symbol="WIPRO",
            exchange="NSE",
            source="historical_csv",
            start_day=date(2024, 1, 1),
            closes=[Decimal("1500"), Decimal("1020"), Decimal("1080")],
        )
        # Adjust bar dates so ex_date sits cleanly between opened_at and closure
        b0_dt = datetime(2024, 1, 10, 9, 15, tzinfo=MARKET_TZ)
        b1_dt = datetime(2024, 2, 1, 9, 15, tzinfo=MARKET_TZ)
        b2_dt = datetime(2024, 2, 15, 9, 15, tzinfo=MARKET_TZ)
        dated_bars = [
            replace(bars[0], bar_time=b0_dt.isoformat()),
            replace(bars[1], bar_time=b1_dt.isoformat()),
            replace(bars[2], bar_time=b2_dt.isoformat()),
        ]
        ingest_bars(session, dated_bars, provenance="historical_import", check_missing_sessions=False)

        rd = record_risk_decision(
            session,
            account_id=acct.id,
            signal_id=None,
            verdict="approved",
            reason="ok",
            quantity=11,
            potential_loss=Decimal("1320.00"),
        )
        buy_order = create_order(
            session,
            account_id=acct.id,
            instrument_id=inst.id,
            signal_id=None,
            risk_decision_id=rd.id,
            strategy_code="minervini",
            side="buy",
            order_type="market",
            requested_quantity=11,
            status="pending",
        )
        pos = open_position(
            session,
            account_id=acct.id,
            instrument_id=inst.id,
            strategy_code="minervini",
            entry_order=buy_order,
            quantity=11,
            average_price=Decimal("1500.0000"),
            stop_price=Decimal("1380.0000"),
            target_price=Decimal("1800.0000"),
            opened_at=b0_dt,
        )
        assert pos.original_quantity == 11
        assert pos.original_average_price == Decimal("1500.0000")
        cash_before = acct.cash

        # Record 1:2 bonus on 2024-02-01 (11 * 1.5 = 16 whole + 0.500000 fractional entitlement, no cash-in-lieu)
        record_corporate_actions(
            session,
            instrument=inst,
            actions=[
                CorporateActionRecord(
                    symbol="WIPRO",
                    exchange="NSE",
                    action_type="bonus",
                    ex_date=date(2024, 2, 1),
                    ratio_numerator=Decimal("1"),
                    ratio_denominator=Decimal("2"),
                    source="historical_csv",
                )
            ],
        )
        applied = reconcile_account_positions_corporate_actions(
            session, account_id=acct.id, as_of_date=date(2024, 2, 15)
        )
        assert len(applied) == 1
        assert pos.quantity == 16
        assert pos.fractional_entitlement == Decimal("0.500000")
        assert pos.average_price == Decimal("1000.0000")
        assert pos.stop_price == Decimal("920.0000")
        assert pos.target_price == Decimal("1200.0000")
        assert pos.original_quantity == 11
        assert pos.original_stop_price == Decimal("1380.0000")
        assert acct.cash == cash_before  # NO invented cash-in-lieu!
        pos_id = pos.id
        acct_id = acct.id

    engine.dispose()

    # Simulate application restart with new engine + idempotent re-reconciliation
    engine2 = make_engine(db_url)
    factory2 = make_session_factory(engine2)
    try:
        with session_scope(factory2) as session:
            reapplied = reconcile_account_positions_corporate_actions(
                session, account_id=acct_id, as_of_date=date(2024, 2, 20)
            )
            assert reapplied == []
            history = list_position_corporate_actions(session, position_id=pos_id)
            assert len(history) == 1

            sell_ord = close_open_position(
                session,
                position_id=pos_id,
                fill_price=Decimal("1080.0000"),
                fill_time=datetime(2024, 2, 20, 15, 0, tzinfo=MARKET_TZ),
                exit_reason="target_hit",
            )
            assert sell_ord.filled_quantity == 16
            journal = session.scalar(select(JournalEntry).where(JournalEntry.position_id == pos_id))
            assert journal is not None
            assert journal.quantity == 16
            assert journal.entry_price == Decimal("1000.0000")
            assert "0.500000" in journal.explanation
            assert "no cash-in-lieu fabricated" in journal.explanation
    finally:
        engine2.dispose()

    # Reverse split shrinking <1 share must fail closed instead of inventing cash-in-lieu
    with pytest.raises(CorporateActionValidationError):
        compute_position_continuity(
            quantity=1,
            average_price=Decimal("100.00"),
            stop_price=Decimal("90.00"),
            target_price=None,
            action=CorporateActionInput(
                action_id="rev-split",
                action_type="split",
                ex_date=date(2024, 3, 1),
                ratio_numerator=Decimal("1"),
                ratio_denominator=Decimal("10"),
            ),
        )


def test_api_phase4g1a_candles_scanner_backtest_portfolio_and_reconcile(tmp_path: Path) -> None:
    db_path = tmp_path / "api_4g1a.db"
    db_url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(database_url=db_url, api_token="phase4g1a-api-token")
    engine = make_engine(db_url)
    app = create_app(settings=settings, engine=engine)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))
    headers = {"Authorization": "Bearer phase4g1a-api-token"}

    try:
        # Seed multi-source bars & a corporate action directly into DB before querying endpoints
        raw_csv = _make_bars_from_closes(
            symbol="TATAELXSI",
            exchange="NSE",
            source="historical_csv",
            closes=[Decimal("2000"), Decimal("2020"), Decimal("1020"), Decimal("1040")],
        )
        ex_d = datetime.fromisoformat(raw_csv[2].bar_time).astimezone(MARKET_TZ).date()
        overlap_kite = _make_bars_from_closes(
            symbol="TATAELXSI",
            exchange="NSE",
            source="kite_connect",
            start_day=date.fromisoformat(raw_csv[3].bar_time[:10]),
            closes=[Decimal("1055")],
            hour_ist=0,
            minute_ist=0,
        )
        overlap_kite = [replace(overlap_kite[0], bar_time=raw_csv[3].bar_time)]

        client = TestClient(app)
        acct_resp = client.post(
            "/api/v1/accounts",
            json={"name": "api_4g1a_paper", "initial_cash": "500000.00"},
            headers=headers,
        )
        assert acct_resp.status_code == 201
        acct_id = acct_resp.json()["account"]["id"]

        factory = make_session_factory(engine)
        with session_scope(factory) as session:
            inst, _ = ingest_bars(
                session, raw_csv, provenance="historical_import", allow_real_provenance_coexistence=True
            )
            ingest_bars(
                session, overlap_kite, provenance="broker_feed", allow_real_provenance_coexistence=True
            )
            record_corporate_actions(
                session,
                instrument=inst,
                actions=[
                    CorporateActionRecord(
                        symbol="TATAELXSI",
                        exchange="NSE",
                        action_type="split",
                        ex_date=ex_d,
                        ratio_numerator=Decimal("2"),
                        ratio_denominator=Decimal("1"),
                        source="historical_csv",
                    )
                ],
            )
            acct = session.get(Account, acct_id)
            assert acct is not None
            from app.services import record_risk_decision

            rd = record_risk_decision(
                session,
                account_id=acct.id,
                signal_id=None,
                verdict="approved",
                reason="api test",
                quantity=5,
                potential_loss=Decimal("800.00"),
            )
            buy = create_order(
                session,
                account_id=acct.id,
                instrument_id=inst.id,
                signal_id=None,
                risk_decision_id=rd.id,
                strategy_code="minervini",
                side="buy",
                order_type="market",
                requested_quantity=5,
                status="pending",
            )
            open_position(
                session,
                account_id=acct.id,
                instrument_id=inst.id,
                strategy_code="minervini",
                entry_order=buy,
                quantity=5,
                average_price=Decimal("2000.0000"),
                stop_price=Decimal("1840.0000"),
                target_price=Decimal("2400.0000"),
                opened_at=datetime.fromisoformat(raw_csv[0].bar_time),
            )
            inst_id = inst.id

        # 1. Resolved + split_bonus adjusted candles endpoint keeps raw DB intact & prioritizes kite close on bar 3
        c_resp = client.get(
            f"/api/v1/market-data/candles?instrument_id={inst_id}&resolved=true&adjustment_mode=split_bonus",
            headers=headers,
        )
        assert c_resp.status_code == 200
        candles = c_resp.json()
        assert len(candles) == 4
        assert Decimal(candles[0]["close"]) == Decimal("1000.0000")
        assert candles[0]["is_adjusted"] is True
        assert candles[0]["adjustment_mode"] == "split_bonus"
        assert candles[3]["source"] == "kite_connect"
        assert Decimal(candles[3]["close"]) == Decimal("1055.0000")

        # 2. Scanner endpoint surfaces adjustment_mode & overlap warnings cleanly
        scan_resp = client.post(
            "/api/v1/research/scanner",
            json={"adjustment_mode": "split_bonus", "provenance_mode": "real_only", "save_history": False},
            headers=headers,
        )
        assert scan_resp.status_code == 200
        scan_data = scan_resp.json()
        assert scan_data["adjustment_mode"] == "split_bonus"
        assert scan_data["matched_instruments"] == 1
        assert scan_data["results"][0]["adjusted_action_count"] == 1
        assert any("source_resolution_excluded_overlap" in w for w in scan_data["warnings"])

        # 3. Position reconciliation & audit history endpoints
        rec_resp = client.post(
            "/api/v1/positions/reconcile-corporate-actions",
            json={"account_id": acct_id},
            headers=headers,
        )
        assert rec_resp.status_code == 200
        assert rec_resp.json()["applied_count"] == 1
        pos_id = rec_resp.json()["adjustments"][0]["position_id"]

        pos_resp = client.get(f"/api/v1/positions?account_id={acct_id}", headers=headers)
        assert pos_resp.status_code == 200
        p = pos_resp.json()[0]
        assert p["quantity"] == 10
        assert Decimal(p["average_price"]) == Decimal("1000.0000")
        assert Decimal(p["stop_price"]) == Decimal("920.0000")
        assert p["original_quantity"] == 5

        ca_hist = client.get(f"/api/v1/positions/{pos_id}/corporate-actions", headers=headers)
        assert ca_hist.status_code == 200
        assert len(ca_hist.json()) == 1

        # 4. Portfolio MTM reads resolved canonical latest bar (1055.0000 vs entry 1000.0000 on 10 shares = +550.00 unrealized)
        port_resp = client.get(f"/api/v1/portfolio/{acct_id}", headers=headers)
        assert port_resp.status_code == 200
        assert port_resp.json()["live_trading_enabled"] is False
        assert Decimal(port_resp.json()["unrealized_pnl"]) == Decimal("550.00")

        # 5. Research backtest endpoint applies adjustment_mode & preserves warnings
        rb_resp = client.post(
            "/api/v1/research/backtest",
            json={
                "strategy_code": "sample_sma_volume",
                "instrument_ids": [inst_id],
                "adjustment_mode": "split_bonus",
            },
            headers=headers,
        )
        assert rb_resp.status_code == 200
        rb = rb_resp.json()
        assert rb["adjustment_mode"] == "split_bonus"
        assert len(rb["applied_corporate_actions"]) == 1
        assert Decimal(rb["applied_corporate_actions"][0]["share_factor"]) == Decimal("2.000000")
        assert any("source_resolution_excluded_overlap" in w for w in rb["warnings"])
    finally:
        engine.dispose()
