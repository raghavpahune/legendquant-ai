"""Unit, stage classification, Mansfield RS, causal, and API tests for Stan Weinstein."""

from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.database.session import make_engine, session_scope
from app.main import create_app
from app.market_data.bars import Bar
from app.services import ingest_bars
from app.strategies.framework import SignalAction, StrategyEvaluationInput
from app.strategies.legends import LEGEND_STATUS, run_legend
from app.strategies.legends.weinstein import (
    WeinsteinParameters,
    WeinsteinStage,
    WeinsteinStageAnalysisStrategy,
)
from calendar_test_helpers import as_sample_weekday_bars


def _series_from_closes(
    closes: list[Decimal],
    *,
    volumes: list[int] | None = None,
    symbol: str = "WSTN",
    exchange: str = "NSE",
    timeframe: str = "1d",
) -> list[Bar]:
    step_days = 7 if timeframe == "1w" else 1
    start = datetime(2024, 1, 1, 9, 15, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    bars: list[Bar] = []
    for idx, c in enumerate(closes):
        vol = volumes[idx] if volumes is not None else 30_000
        bars.append(
            Bar(
                symbol=symbol,
                exchange=exchange,
                timeframe=timeframe,
                bar_time=(start + timedelta(days=idx * step_days)).isoformat(),
                open=c,
                high=c + Decimal("1.00"),
                low=max(Decimal("1.00"), c - Decimal("1.00")),
                close=c,
                volume=vol,
                source="historical_import",
                quality_status="ok",
            )
        )
    return bars


def _stage2_breakout_daily() -> tuple[list[Bar], list[Bar]]:
    """Build 260 daily bars finishing with Stage 1 base -> Stage 2 volume breakout."""
    closes = [Decimal("100.00")] * 101 + [Decimal("118.00")] * 158 + [Decimal("128.00")]
    vols = [30_000] * 259 + [80_000]  # 2.67x prior avg volume on breakout
    asset = _series_from_closes(closes, volumes=vols)
    bench = _series_from_closes(
        [Decimal("20000.00")] * 260,
        volumes=[1_000_000] * 260,
        symbol="NIFTY50",
    )
    return asset, bench


def _stage2_breakout_weekly() -> tuple[list[Bar], list[Bar]]:
    """Build 55 weekly (`1w`) bars with 30-week MA rising out of base into Stage 2 breakout."""
    closes = [Decimal("100.00")] * 22 + [Decimal("118.00")] * 32 + [Decimal("130.00")]
    vols = [150_000] * 54 + [400_000]
    asset = _series_from_closes(closes, volumes=vols, timeframe="1w")
    bench = _series_from_closes(
        [Decimal("20000.00")] * 55,
        volumes=[5_000_000] * 55,
        symbol="NIFTY50",
        timeframe="1w",
    )
    return asset, bench


def test_weinstein_stage2_breakout_daily_and_weekly_with_mansfield_rs() -> None:
    # Daily (`1d`) mode
    asset_d, bench_d = _stage2_breakout_daily()
    strat_d = WeinsteinStageAnalysisStrategy()
    res_d = strat_d.evaluate(StrategyEvaluationInput(bars=asset_d, benchmark_bars=bench_d))
    assert res_d.action == SignalAction.BUY
    assert res_d.entry_conditions_met is True
    assert res_d.indicators["weinstein_stage"] == WeinsteinStage.STAGE_2_ADVANCING.value
    mansfield = res_d.indicators["mansfield_rs"]
    assert isinstance(mansfield, Decimal) and mansfield > Decimal("0")
    assert res_d.stop_loss_price is not None and res_d.stop_loss_price < asset_d[-1].close
    assert res_d.sizing_inputs is not None
    assert LEGEND_STATUS["weinstein"] == "IMPLEMENTED"
    assert (
        run_legend(
            "weinstein", StrategyEvaluationInput(bars=asset_d, benchmark_bars=bench_d)
        ).action
        == SignalAction.BUY
    )

    # Weekly (`1w`) mode (true 30-week MA)
    asset_w, bench_w = _stage2_breakout_weekly()
    strat_w = WeinsteinStageAnalysisStrategy(WeinsteinParameters(bar_interval="1w"))
    res_w = strat_w.evaluate(StrategyEvaluationInput(bars=asset_w, benchmark_bars=bench_w))
    assert res_w.action == SignalAction.BUY
    assert res_w.indicators["weinstein_stage"] == WeinsteinStage.STAGE_2_ADVANCING.value


def test_weinstein_classifies_all_four_stages_distinctly() -> None:
    strat = WeinsteinStageAnalysisStrategy(
        WeinsteinParameters(require_relative_strength=False)
    )

    # Stage 1 Basing: flat base around 150 with zero slope
    s1_closes = [Decimal("150.00")] * 260
    r1 = strat.evaluate(StrategyEvaluationInput(bars=_series_from_closes(s1_closes)))
    assert r1.indicators["weinstein_stage"] == WeinsteinStage.STAGE_1_BASING.value
    assert r1.action == SignalAction.NO_SIGNAL

    # Stage 2 Advancing: rising MA + breakout
    asset_d, _ = _stage2_breakout_daily()
    r2 = strat.evaluate(StrategyEvaluationInput(bars=asset_d))
    assert r2.indicators["weinstein_stage"] == WeinsteinStage.STAGE_2_ADVANCING.value
    assert r2.action == SignalAction.BUY

    # Stage 3 Topping: strong prior uptrend whose 30w MA flattens near top range
    s3_closes = (
        [Decimal("100.00") + Decimal(i) * Decimal("0.80") for i in range(200)]
        + [Decimal("212.00") if i % 2 == 0 else Decimal("206.00") for i in range(60)]
    )
    r3 = strat.evaluate(StrategyEvaluationInput(bars=_series_from_closes(s3_closes)))
    assert r3.indicators["weinstein_stage"] == WeinsteinStage.STAGE_3_TOPPING.value
    assert r3.action == SignalAction.NO_SIGNAL

    # Stage 4 Declining: falling 30w MA with price below MA -> NO_SIGNAL when flat, SELL when open!
    s4_closes = [Decimal("350.00") - Decimal(i) * Decimal("0.80") for i in range(260)]
    s4_bars = _series_from_closes(s4_closes)
    r4 = strat.evaluate(StrategyEvaluationInput(bars=s4_bars))
    assert r4.indicators["weinstein_stage"] == WeinsteinStage.STAGE_4_DECLINING.value
    assert r4.action == SignalAction.NO_SIGNAL

    r4_exit = strat.evaluate(
        StrategyEvaluationInput(
            bars=s4_bars,
            has_open_position=True,
            open_entry_price=Decimal("200.00"),
            open_stop_price=Decimal("100.00"),
        )
    )
    assert r4_exit.action == SignalAction.SELL
    assert r4_exit.exit_conditions_met is True


def test_weinstein_fails_closed_on_missing_rs_weak_volume_wide_base_and_bad_data() -> None:
    asset_d, bench_d = _stage2_breakout_daily()
    strat = WeinsteinStageAnalysisStrategy()

    # 1. Missing benchmark/RS fails closed with UNAVAILABLE_DATA
    no_rs = strat.evaluate(StrategyEvaluationInput(bars=asset_d))
    assert no_rs.action == SignalAction.NO_SIGNAL
    rs_chk = next(c for c in no_rs.rule_checks if c.code == "relative_strength_confirmation")
    assert rs_chk.status == "UNAVAILABLE_DATA"
    assert rs_chk.passed is False

    # 2. Insufficient breakout volume fails volume confirmation
    weak_vol = list(asset_d)
    weak_vol[-1] = replace(weak_vol[-1], volume=32_000)
    r_vol = strat.evaluate(StrategyEvaluationInput(bars=weak_vol, benchmark_bars=bench_d))
    assert r_vol.action == SignalAction.NO_SIGNAL
    assert any(c.code == "breakout_volume_confirmation" and not c.passed for c in r_vol.rule_checks)

    # 3. Overly wide chaotic prior base (>35%) fails base_formation_range
    wide_base = list(asset_d)
    wide_base[220] = replace(
        wide_base[220], high=Decimal("120.00"), low=Decimal("60.00"), close=Decimal("90.00")
    )
    r_wide = strat.evaluate(StrategyEvaluationInput(bars=wide_base, benchmark_bars=bench_d))
    assert r_wide.action == SignalAction.NO_SIGNAL
    assert any(c.code == "base_formation_range" and not c.passed for c in r_wide.rule_checks)

    # 4. Negative Mansfield RS (benchmark rallies faster than stock) blocks entry
    fast_bench = _series_from_closes(
        [Decimal("10000.00") + Decimal(i) * Decimal("50.00") for i in range(260)],
        volumes=[1_000_000] * 260,
        symbol="NIFTY50",
    )
    r_lag = strat.evaluate(StrategyEvaluationInput(bars=asset_d, benchmark_bars=fast_bench))
    assert r_lag.action == SignalAction.NO_SIGNAL
    assert any(
        c.code == "relative_strength_confirmation" and not c.passed and c.status == "FAIL"
        for c in r_lag.rule_checks
    )

    # 5. Insufficient bars, NaN, and wrong interval fail cleanly
    assert strat.evaluate(StrategyEvaluationInput(bars=asset_d[:100])).action == SignalAction.NO_SIGNAL
    bad_nan = list(asset_d)
    bad_nan[120] = replace(bad_nan[120], close=Decimal("NaN"))
    assert strat.evaluate(StrategyEvaluationInput(bars=bad_nan, benchmark_bars=bench_d)).data_issues
    weekly_strat = WeinsteinStageAnalysisStrategy(WeinsteinParameters(bar_interval="1w"))
    assert any(
        "bar_interval='1w'" in msg
        for msg in weekly_strat.evaluate(StrategyEvaluationInput(bars=asset_d)).data_issues
    )


def test_weinstein_anti_lookahead_and_api_paper_workflow_integration(tmp_path: Path) -> None:
    asset_d, bench_d = _stage2_breakout_daily()
    # Add 5 extra bars after breakout and mutate them to extreme crash prices
    start = datetime.fromisoformat(asset_d[-1].bar_time)
    asset_full = list(asset_d)
    bench_full = list(bench_d)
    for k in range(1, 6):
        ts = (start + timedelta(days=k)).isoformat()
        asset_full.append(
            Bar(
                symbol="WSTN",
                exchange="NSE",
                timeframe="1d",
                bar_time=ts,
                open=Decimal("5.00"),
                high=Decimal("6.00"),
                low=Decimal("4.00"),
                close=Decimal("5.00"),
                volume=1,
                source="historical_import",
                quality_status="ok",
            )
        )
        bench_full.append(
            Bar(
                symbol="NIFTY50",
                exchange="NSE",
                timeframe="1d",
                bar_time=ts,
                open=Decimal("99999"),
                high=Decimal("99999"),
                low=Decimal("99999"),
                close=Decimal("99999"),
                volume=1,
                source="historical_import",
                quality_status="ok",
            )
        )

    strat = WeinsteinStageAnalysisStrategy()
    assert strat.evaluate(
        StrategyEvaluationInput(bars=asset_d, benchmark_bars=bench_d, eval_index=259)
    ) == strat.evaluate(
        StrategyEvaluationInput(bars=asset_full, benchmark_bars=bench_full, eval_index=259)
    )

    # Full FastAPI persistence + risk engine + paper order + execution + trade journal test
    db_path = tmp_path / "weinstein_api.db"
    url = f"sqlite:///{db_path.as_posix()}"
    settings = Settings(database_url=url, api_token="weinstein-api-secret")
    engine = make_engine(url)
    app = create_app(settings=settings, engine=engine)
    client = TestClient(app)
    headers = {"Authorization": "Bearer weinstein-api-secret"}

    try:
        with session_scope(app.state.session_factory) as session:
            inst, _ = ingest_bars(session, as_sample_weekday_bars(asset_d))
            bench_inst, _ = ingest_bars(session, as_sample_weekday_bars(bench_d))
            inst_id = inst.id
            bench_id = bench_inst.id

        sigs = client.post(
            "/api/v1/signals/generate",
            json={
                "instrument_id": inst_id,
                "strategy_code": "weinstein",
                "benchmark_instrument_id": bench_id,
            },
            headers=headers,
        )
        assert sigs.status_code == 200
        assert len(sigs.json()) == 1
        sig_id = sigs.json()[0]["id"]

        acct_id = client.post(
            "/api/v1/accounts",
            json={"name": "weinstein_paper", "initial_cash": "1000000.00"},
            headers=headers,
        ).json()["account"]["id"]

        r_ok = client.post(
            "/api/v1/risk/evaluate",
            json={"account_id": acct_id, "instrument_id": inst_id, "signal_id": sig_id},
            headers=headers,
        ).json()
        assert r_ok["approved"] is True

        ord_res = client.post(
            "/api/v1/orders",
            json={
                "account_id": acct_id,
                "instrument_id": inst_id,
                "side": "buy",
                "order_type": "market_cap",
                "requested_quantity": r_ok["decision"]["quantity"],
                "signal_id": sig_id,
                "risk_decision_id": r_ok["decision"]["id"],
                "limit_price": r_ok["reference_price"],
                "stop_price": r_ok["stop_price"],
                "idempotency_key": f"weinstein-buy-{sig_id}",
            },
            headers=headers,
        ).json()
        assert ord_res["strategy_code"] == "weinstein"

        exec_res = client.post(
            f"/api/v1/orders/{ord_res['id']}/execute",
            json={"fill_price": r_ok["reference_price"]},
            headers=headers,
        )
        assert exec_res.status_code == 200
        pos_id = client.get(
            f"/api/v1/positions?account_id={acct_id}&status=open", headers=headers
        ).json()[0]["id"]
        client.post(
            f"/api/v1/positions/{pos_id}/close",
            json={"fill_price": str(Decimal(r_ok["reference_price"]) + Decimal("12.00"))},
            headers=headers,
        )
        jrn = client.get(f"/api/v1/journal?account_id={acct_id}", headers=headers).json()
        assert len(jrn) == 1
        assert jrn[0]["strategy_code"] == "weinstein"
        assert client.get("/api/v1/health").json()["live_trading_enabled"] is False
    finally:
        engine.dispose()
