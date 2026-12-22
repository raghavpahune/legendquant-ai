"""Phase 4D automated tests: NSE/BSE provider architecture, resilience, DB integrity, and strategy regression."""

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import json
import logging
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pytest
from sqlalchemy import select

from app.core.config import Settings
from app.core.logging import RedactingFormatter, SecretFilter, redact_text
from app.database.session import make_engine, make_session_factory, session_scope
from app.main import create_app
from app.market_data.bars import Bar
from app.market_data.calendar import (
    CalendarCoverageError,
    KNOWN_NSE_BSE_HOLIDAYS,
    MARKET_TZ,
    is_indian_session_time,
    missing_exchange_sessions,
    normalize_exchange_symbol,
    normalize_market_timestamp,
)
from calendar_test_helpers import build_test_calendar_port, seed_test_verified_calendar
from app.market_data.providers import (
    AngelOneSmartApiProvider,
    CorporateActionRecord,
    HistoricalFetchRequest,
    InstrumentMetadataRecord,
    KiteConnectProvider,
    LicensedCsvMarketDataProvider,
    MockMarketDataProvider,
    ProviderNotConfiguredError,
    ProviderRateLimitError,
    ProviderRateLimiter,
    ProviderRegistry,
    ProviderRequestError,
    UpstoxProvider,
    build_provider_registry,
)
from app.models.tables import Instrument
from app.services import (
    get_or_create_instrument,
    ingest_from_provider,
    list_corporate_actions,
    list_instrument_mappings,
    register_instrument_mapping,
)


def _build_nse_daily_bars(
    *,
    symbol: str = "INFY",
    exchange: str = "NSE",
    source: str = "mock",
    start_day: date = date(2024, 1, 1),
    trading_days: int = 260,
    start_price: Decimal = Decimal("1000.0000"),
    daily_step: Decimal = Decimal("1.5000"),
    holidays: set[date] | frozenset[date] = KNOWN_NSE_BSE_HOLIDAYS,
) -> list[Bar]:
    """Generate monotonically ordered valid NSE weekday bars skipping NSE holidays."""
    bars: list[Bar] = []
    cur = start_day
    while len(bars) < trading_days:
        if cur.weekday() < 5 and cur not in holidays:
            idx = len(bars)
            base = start_price + daily_step * Decimal(idx)
            # Gentle cyclical pullbacks near the start, strong Stage-2/Trend-Template advance later
            wave = Decimal("0") if idx > 180 else Decimal(str((idx % 5) - 2)) * Decimal("0.80")
            open_p = (base + wave).quantize(Decimal("0.0001"))
            close_p = (open_p + Decimal("2.2500")).quantize(Decimal("0.0001"))
            high_p = (max(open_p, close_p) + Decimal("3.0000")).quantize(Decimal("0.0001"))
            low_p = (min(open_p, close_p) - Decimal("2.5000")).quantize(Decimal("0.0001"))
            vol = 150000 + idx * 500 + (80000 if idx == trading_days - 1 else 0)
            bar_dt = datetime(cur.year, cur.month, cur.day, 9, 15, tzinfo=MARKET_TZ)
            bars.append(
                Bar(
                    symbol=symbol,
                    exchange=exchange,
                    timeframe="1d",
                    bar_time=bar_dt.isoformat(),
                    open=open_p,
                    high=high_p,
                    low=low_p,
                    close=close_p,
                    volume=vol,
                    source=source,
                    quality_status="ok",
                )
            )
        cur += timedelta(days=1)
    return bars


# ---------------------------------------------------------------------------
# 1. Calendar & Symbol Normalization Tests
# ---------------------------------------------------------------------------


def test_exchange_symbol_normalization_formats() -> None:
    assert normalize_exchange_symbol("reliance.ns") == ("RELIANCE", "NSE")
    assert normalize_exchange_symbol("NSE:tcs-eq") == ("TCS", "NSE")
    assert normalize_exchange_symbol("bom:500325") == ("500325", "BSE")
    assert normalize_exchange_symbol("hdfcbank.bo") == ("HDFCBANK", "BSE")
    assert normalize_exchange_symbol("SAMPLE:lqdemo") == ("LQDEMO", "SAMPLE")

    with pytest.raises(ValueError, match="Exchange conflict"):
        normalize_exchange_symbol("RELIANCE.NS", "BSE")

    with pytest.raises(ValueError, match="Unsupported exchange"):
        normalize_exchange_symbol("AAPL", "NASDAQ")


def test_timestamp_normalization_and_nse_holiday_sessions() -> None:
    # UTC -> Asia/Kolkata (+05:30)
    assert normalize_market_timestamp("2024-01-22T03:45:00Z") == "2024-01-22T09:15:00+05:30"
    # Bare NSE Bhavcopy EOD date
    assert normalize_market_timestamp("22-Jan-2024", is_daily=True) == "2024-01-22T09:15:00+05:30"
    # Naive broker datetime explicitly interpreted as IST
    assert normalize_market_timestamp("2024-01-22 10:30:00") == "2024-01-22T10:30:00+05:30"

    cal_port = build_test_calendar_port(years=(2024,))
    with pytest.raises(CalendarCoverageError):
        is_indian_session_time("2024-01-23T10:15:00+05:30", exchange="NSE", timeframe="5m")
    with pytest.raises(CalendarCoverageError):
        missing_exchange_sessions(["2024-01-24T09:15:00+05:30"], exchange="NSE", timeframe="1d")

    assert is_indian_session_time(
        "2024-01-23T10:15:00+05:30", exchange="NSE", timeframe="5m", calendar=cal_port
    )
    assert not is_indian_session_time(
        "2024-01-22T10:15:00+05:30", exchange="NSE", timeframe="5m", calendar=cal_port
    )  # Verified holiday closed in 2024 fixture
    assert not is_indian_session_time(
        "2024-01-23T16:00:00+05:30", exchange="NSE", timeframe="5m", calendar=cal_port
    )
    assert not is_indian_session_time(
        "2024-01-21T10:15:00+05:30", exchange="NSE", timeframe="5m", calendar=cal_port
    )

    # 2024-01-26 is Republic Day (verified closed holiday in fixture), so jumping 25 -> 29 has NO missing session
    present_with_holiday = [
        "2024-01-24T09:15:00+05:30",
        "2024-01-25T09:15:00+05:30",
        "2024-01-29T09:15:00+05:30",
    ]
    assert (
        missing_exchange_sessions(
            present_with_holiday, exchange="NSE", timeframe="1d", calendar=cal_port
        )
        == []
    )

    # Removing 2024-01-25 detects 1 genuinely missing trading session (not the holiday!)
    assert missing_exchange_sessions(
        ["2024-01-24T09:15:00+05:30", "2024-01-29T09:15:00+05:30"],
        exchange="NSE",
        timeframe="1d",
        calendar=cal_port,
    ) == ["2024-01-25"]


# ---------------------------------------------------------------------------
# 2. Provider Registry & Capabilities
# ---------------------------------------------------------------------------


def test_provider_registry_default_unconfigured_state_and_capabilities(tmp_path: Path) -> None:
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'reg.db').as_posix()}",
        api_token="test-token-123",
        historical_data_dir=str(tmp_path),
    )
    registry = build_provider_registry(settings)
    assert set(registry.names()) == {
        "historical_csv",
        "mock",
        "kite_connect",
        "upstox",
        "angel_one",
    }

    health = {item.provider: item for item in registry.health_report()}
    assert health["historical_csv"].configured is True
    assert health["historical_csv"].healthy is True
    assert health["mock"].configured is True
    assert health["mock"].healthy is True

    # Brokers fail closed as unconfigured with zero outbound HTTP calls
    for broker_name in ("kite_connect", "upstox", "angel_one"):
        assert health[broker_name].configured is False
        assert health[broker_name].healthy is False
        assert health[broker_name].status == "unconfigured"
        assert health[broker_name].capabilities.requires_credentials is True

    assert "500" in health["kite_connect"].capabilities.pricing_summary
    assert "v3" in health["upstox"].capabilities.license_notes
    assert "AB1021" in health["angel_one"].capabilities.rate_limit_summary


# ---------------------------------------------------------------------------
# 3. Licensed Historical CSV Provider + Path/Provenance Safety
# ---------------------------------------------------------------------------


def test_licensed_csv_ingestion_corporate_actions_and_idempotency(tmp_path: Path) -> None:
    hist_dir = tmp_path / "historical"
    hist_dir.mkdir()
    candles_csv = hist_dir / "tcs_nse_daily.csv"
    candles_csv.write_text(
        "\n".join(
            [
                "symbol,exchange,isin,date,open,high,low,close,volume",
                "TCS.NS,NSE,INE467B01029,24-Jan-2024,3800.00,3860.50,3790.00,3845.25,1850000",
                "TCS.NS,NSE,INE467B01029,25-Jan-2024,3846.00,3870.00,3815.00,3820.10,1620000",
                # 26-Jan-2024 is Republic Day (holiday) -> skipped lawfully
                "TCS.NS,NSE,INE467B01029,29-Jan-2024,3830.00,3895.00,3825.00,3888.40,2100000",
            ]
        ),
        encoding="utf-8",
    )
    corp_csv = hist_dir / "tcs_corp_actions.csv"
    corp_csv.write_text(
        "\n".join(
            [
                "symbol,exchange,action_type,ex_date,ratio_numerator,ratio_denominator,cash_amount,notes",
                "TCS,NSE,dividend,2024-01-25,,,75.00,Interim Dividend Q3",
                "TCS,NSE,split,2024-01-29,2,1,,Illustrative ratio test",
            ]
        ),
        encoding="utf-8",
    )

    provider = LicensedCsvMarketDataProvider(allowed_base_dir=hist_dir)
    registry = ProviderRegistry([provider])
    engine = make_engine(f"sqlite:///{(tmp_path / 'csv_ingest.db').as_posix()}")
    factory = make_session_factory(engine)
    from app.database.session import create_schema

    create_schema(engine)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))

    with session_scope(factory) as session:
        summary = ingest_from_provider(
            session,
            registry=registry,
            provider_name="historical_csv",
            request=HistoricalFetchRequest(
                symbol="TCS",
                exchange="NSE",
                timeframe="1d",
                csv_path="tcs_nse_daily.csv",
                corporate_actions_path="tcs_corp_actions.csv",
                sector="Information Technology",
            ),
        )
        assert summary.status == "success"
        assert summary.provenance == "historical_import"
        assert summary.candles_fetched == 3
        assert summary.candles_inserted == 3
        assert summary.candles_skipped_duplicate == 0
        assert summary.corporate_actions_inserted == 2
        assert summary.missing_sessions == []
        assert summary.instrument.isin == "INE467B01029"
        assert summary.instrument.sector == "Information Technology"
        assert summary.instrument.is_sample == 0

    # Re-ingest same CSV: must be idempotent (0 inserted, 3 skipped duplicate)
    with session_scope(factory) as session:
        summary2 = ingest_from_provider(
            session,
            registry=registry,
            provider_name="historical_csv",
            request=HistoricalFetchRequest(
                symbol="TCS",
                exchange="NSE",
                timeframe="1d",
                csv_path="tcs_nse_daily.csv",
                corporate_actions_path="tcs_corp_actions.csv",
            ),
        )
        assert summary2.candles_inserted == 0
        assert summary2.candles_skipped_duplicate == 3
        assert summary2.total_candles == 3
        assert summary2.corporate_actions_inserted == 0
        actions = list_corporate_actions(session, instrument_id=summary2.instrument.id)
        assert len(actions) == 2
        assert actions[0].cash_amount == Decimal("75.00")

    engine.dispose()


def test_licensed_csv_blocks_traversal_sample_contamination_and_bad_ohlc(tmp_path: Path) -> None:
    hist_dir = tmp_path / "hist"
    hist_dir.mkdir()
    outside = tmp_path / "outside.csv"
    outside.write_text("date,open,high,low,close,volume\n2024-01-22,10,12,9,11,100\n", encoding="utf-8")

    sample_leak = hist_dir / "leak.csv"
    sample_leak.write_text(
        "symbol,exchange,date,open,high,low,close,volume,source\nRELIANCE,NSE,2024-01-22,10,12,9,11,100,sample_file\n",
        encoding="utf-8",
    )

    corrupt_ohlc = hist_dir / "bad_ohlc.csv"
    corrupt_ohlc.write_text(
        "symbol,exchange,date,open,high,low,close,volume\nRELIANCE,NSE,2024-01-22,100,90,95,98,100\n",
        encoding="utf-8",
    )

    provider = LicensedCsvMarketDataProvider(allowed_base_dir=hist_dir)
    with pytest.raises(ProviderRequestError, match="HISTORICAL_DATA_DIR"):
        provider.fetch_historical_bars(
            HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", csv_path="../outside.csv")
        )

    with pytest.raises(ProviderRequestError, match="sample_file"):
        provider.fetch_historical_bars(
            HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", csv_path="leak.csv")
        )

    with pytest.raises(ProviderRequestError, match="high_below_low"):
        provider.fetch_historical_bars(
            HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", csv_path="bad_ohlc.csv")
        )


# ---------------------------------------------------------------------------
# 4. Broker Adapters via httpx.MockTransport + Rate Limiting + Retries
# ---------------------------------------------------------------------------


def test_broker_adapters_mocked_http_fail_closed_and_parse() -> None:
    # Unconfigured fails closed
    with pytest.raises(ProviderNotConfiguredError):
        KiteConnectProvider().fetch_historical_bars(
            HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", provider_token="738561")
        )
    with pytest.raises(ProviderNotConfiguredError):
        UpstoxProvider().fetch_historical_bars(
            HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", isin="INE002A01018")
        )
    with pytest.raises(ProviderNotConfiguredError):
        AngelOneSmartApiProvider().fetch_historical_bars(
            HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", provider_token="2885")
        )

    # Kite Connect mocked response
    def kite_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-Kite-Version"] == "3"
        assert request.headers["Authorization"] == "token k_key:k_tok"
        assert request.url.path == "/instruments/historical/738561/day"
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "candles": [
                        ["2024-01-24T00:00:00+0530", 2680.5, 2710.0, 2675.0, 2701.25, 4500123],
                        ["2024-01-25T00:00:00+0530", 2702.0, 2720.0, 2690.0, 2712.5, 3980000],
                    ]
                },
            },
        )

    kite = KiteConnectProvider(
        api_key="k_key",
        access_token="k_tok",
        transport=httpx.MockTransport(kite_handler),
        sleep_fn=lambda _: None,
    )
    res_kite = kite.fetch_historical_bars(
        HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", provider_token="738561")
    )
    assert res_kite.provenance == "broker_feed"
    assert len(res_kite.bars) == 2
    assert res_kite.bars[0].close == Decimal("2701.2500")
    assert res_kite.bars[0].source == "kite_connect"

    # Upstox v3 mocked response
    def upstox_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer upstox-tok"
        assert request.url.path.startswith("/v3/historical-candle/NSE_EQ|INE002A01018/days/1/")
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {
                    "candles": [
                        ["2024-01-25T00:00:00+05:30", 2702.0, 2720.0, 2690.0, 2712.5, 3980000, 0],
                        ["2024-01-24T00:00:00+05:30", 2680.5, 2710.0, 2675.0, 2701.25, 4500123, 0],
                    ]
                },
            },
        )

    upstox = UpstoxProvider(
        access_token="upstox-tok",
        transport=httpx.MockTransport(upstox_handler),
        sleep_fn=lambda _: None,
    )
    res_upstox = upstox.fetch_historical_bars(
        HistoricalFetchRequest(
            symbol="RELIANCE",
            exchange="NSE",
            isin="INE002A01018",
            start_date=date(2024, 1, 24),
            end_date=date(2024, 1, 25),
        )
    )
    # Upstox returns descending order; provider must normalize ascending chronological
    assert res_upstox.bars[0].bar_time.startswith("2024-01-24")
    assert res_upstox.bars[1].bar_time.startswith("2024-01-25")

    # Angel One SmartAPI mocked response + AB1021 rate limit error
    def angel_handler(request: httpx.Request) -> httpx.Response:
        assert request.headers["X-PrivateKey"] == "angel-key"
        body = json.loads(request.content.decode())
        if body["symboltoken"] == "9999":
            return httpx.Response(
                200,
                json={"status": False, "errorcode": "AB1021", "message": "Access rate exceeded"},
            )
        assert body["exchange"] == "NSE"
        assert body["interval"] == "ONE_DAY"
        return httpx.Response(
            200,
            json={
                "status": True,
                "data": [["2024-01-24T00:00:00+05:30", 2680.5, 2710.0, 2675.0, 2701.25, 4500123]],
            },
        )

    angel = AngelOneSmartApiProvider(
        api_key="angel-key",
        jwt_token="angel-jwt",
        transport=httpx.MockTransport(angel_handler),
        sleep_fn=lambda _: None,
    )
    res_angel = angel.fetch_historical_bars(
        HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", provider_token="2885")
    )
    assert len(res_angel.bars) == 1
    assert res_angel.bars[0].source == "angel_one"

    with pytest.raises(ProviderRateLimitError, match="AB1021"):
        angel.fetch_historical_bars(
            HistoricalFetchRequest(symbol="RELIANCE", exchange="NSE", provider_token="9999")
        )


def test_rate_limiter_retries_on_500_and_fail_closed_on_401() -> None:
    now = 100.0
    slept: list[float] = []

    def fake_clock() -> float:
        return now

    def fake_sleep(seconds: float) -> None:
        nonlocal now
        slept.append(round(seconds, 4))
        now += seconds

    limiter = ProviderRateLimiter(2.0, clock=fake_clock, sleep_fn=fake_sleep)
    limiter.acquire()
    limiter.acquire()
    assert slept == [0.5]

    retry_sleeps: list[float] = []
    attempts = 0

    def flaky_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return httpx.Response(503, text="Upstream busy")
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {"candles": [["2024-01-24T00:00:00+05:30", 100, 105, 99, 104, 1000]]},
            },
        )

    kite = KiteConnectProvider(
        api_key="k1",
        access_token="t1",
        max_retries=2,
        backoff_base_seconds=0.1,
        transport=httpx.MockTransport(flaky_handler),
        sleep_fn=lambda s: retry_sleeps.append(round(s, 3)),
    )
    res = kite.fetch_historical_bars(
        HistoricalFetchRequest(symbol="INFY", exchange="NSE", provider_token="408065")
    )
    assert attempts == 3
    assert len(res.bars) == 1
    assert len(retry_sleeps) >= 2

    # 401 must fail immediately without retrying
    unauth_attempts = 0

    def unauth_handler(_request: httpx.Request) -> httpx.Response:
        nonlocal unauth_attempts
        unauth_attempts += 1
        return httpx.Response(401, json={"message": "Invalid token"})

    kite_bad = KiteConnectProvider(
        api_key="k1",
        access_token="bad_secret_token_xyz",
        max_retries=3,
        transport=httpx.MockTransport(unauth_handler),
        sleep_fn=lambda _: None,
    )
    with pytest.raises(ProviderRequestError, match="HTTP 401"):
        kite_bad.fetch_historical_bars(
            HistoricalFetchRequest(symbol="INFY", exchange="NSE", provider_token="408065")
        )
    assert unauth_attempts == 1


# ---------------------------------------------------------------------------
# 5. Credential Redaction & API Security
# ---------------------------------------------------------------------------


def test_broker_credentials_are_redacted_in_logs_and_api_errors(tmp_path: Path) -> None:
    secret_kite_key = "kite_super_secret_key_999"
    secret_kite_tok = "kite_super_secret_tok_888"
    secret_upstox = "upstox_super_secret_777"
    text = f"Auth token {secret_kite_key}:{secret_kite_tok} bearer={secret_upstox}"
    redacted = redact_text(text, [secret_kite_key, secret_kite_tok, secret_upstox])
    assert secret_kite_key not in redacted
    assert secret_kite_tok not in redacted
    assert secret_upstox not in redacted

    record = logging.LogRecord(
        name="test",
        level=logging.ERROR,
        pathname="providers.py",
        lineno=1,
        msg="Failed using key=%s",
        args=(secret_kite_tok,),
        exc_info=None,
    )
    SecretFilter([secret_kite_tok]).filter(record)
    formatted = RedactingFormatter("%(message)s", [secret_kite_tok]).format(record)
    assert secret_kite_tok not in formatted

    # FastAPI endpoints must NOT leak secrets even when unconfigured or rate-limited
    settings = Settings(
        database_url=f"sqlite:///{(tmp_path / 'sec.db').as_posix()}",
        api_token="api-secret-header",
        kite_api_key=secret_kite_key,
        kite_access_token=secret_kite_tok,
        upstox_access_token=secret_upstox,
    )
    engine = make_engine(settings.resolved_database_url())
    app = create_app(settings=settings, engine=engine)
    client = TestClient(app)
    try:
        unauth = client.get("/api/v1/market-data/providers")
        assert unauth.status_code == 401

        resp = client.get(
            "/api/v1/market-data/providers",
            headers={"Authorization": "Bearer api-secret-header"},
        )
        assert resp.status_code == 200
        dumped = resp.text
        assert secret_kite_key not in dumped
        assert secret_kite_tok not in dumped
        assert secret_upstox not in dumped
    finally:
        engine.dispose()


# ---------------------------------------------------------------------------
# 6. Database Failure Logging, No Synthetic Substitution, Mappings & API Flow
# ---------------------------------------------------------------------------


def test_provider_failure_logs_failed_attempt_without_synthetic_fallback(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'fail_log.db').as_posix()}"
    settings = Settings(database_url=db_url, api_token="p4d-token")
    engine = make_engine(db_url)
    app = create_app(settings=settings, engine=engine)

    mock_provider: MockMarketDataProvider = app.state.provider_registry.get("mock")
    mock_provider.healthy = False

    client = TestClient(app)
    headers = {"Authorization": "Bearer p4d-token"}
    try:
        resp = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "HDFCBANK.NS"},
            headers=headers,
        )
        assert resp.status_code == 502

        # Zero candles invented!
        candles = client.get("/api/v1/market-data/candles", headers=headers).json()
        assert candles == []

        # Failure attempt STILL survived rollback in MarketDataIngestionLog
        logs = client.get("/api/v1/market-data/ingestion-logs", headers=headers).json()
        assert len(logs) == 1
        assert logs[0]["provider"] == "mock"
        assert logs[0]["symbol"] == "HDFCBANK"
        assert logs[0]["status"] == "failed"
        assert logs[0]["bars_inserted"] == 0

        # Cannot overwrite synthetic LQDEMO with historical provider
        client.post("/api/v1/market-data/ingest-sample", headers=headers)
        bad_mix = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "LQDEMO", "exchange": "SAMPLE"},
            headers=headers,
        )
        assert bad_mix.status_code == 400
    finally:
        engine.dispose()


def test_api_mappings_missing_session_controls_and_full_strategy_regression(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'full_p4d.db').as_posix()}"
    settings = Settings(database_url=db_url, api_token="p4d-token")
    engine = make_engine(db_url)
    app = create_app(settings=settings, engine=engine)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))

    mock_provider: MockMarketDataProvider = app.state.provider_registry.get("mock")
    infy_bars = _build_nse_daily_bars(
        symbol="MOCKINFY",
        exchange="NSE",
        source="mock",
        trading_days=260,
        start_price=Decimal("1000.0000"),
        daily_step=Decimal("2.5000"),
    )
    nifty_bars = _build_nse_daily_bars(
        symbol="NIFTY50",
        exchange="NSE",
        source="mock",
        trading_days=260,
        start_price=Decimal("20000.0000"),
        daily_step=Decimal("8.0000"),
    )
    gappy_bars = _build_nse_daily_bars(
        symbol="GAPPY",
        exchange="NSE",
        source="mock",
        trading_days=10,
    )
    # Drop a trading weekday cleanly to verify missing-session enforcement
    del gappy_bars[4]

    mock_provider.register_series(
        symbol="MOCKINFY",
        exchange="NSE",
        timeframe="1d",
        bars=infy_bars,
        metadata=InstrumentMetadataRecord(
            symbol="MOCKINFY",
            exchange="NSE",
            name="Mock Infosys NSE",
            isin="INE009A01021",
            sector="IT Services",
            provider="mock",
            provider_symbol="NSE:MOCKINFY",
        ),
        corporate_actions=[
            CorporateActionRecord(
                symbol="MOCKINFY",
                exchange="NSE",
                action_type="dividend",
                ex_date=date(2024, 6, 3),
                cash_amount=Decimal("20.00"),
                source="mock",
                notes="Final Dividend",
            )
        ],
    )
    mock_provider.register_series(
        symbol="NIFTY50",
        exchange="NSE",
        timeframe="1d",
        bars=nifty_bars,
    )
    mock_provider.register_series(
        symbol="GAPPY",
        exchange="NSE",
        timeframe="1d",
        bars=gappy_bars,
    )

    client = TestClient(app)
    headers = {"Authorization": "Bearer p4d-token"}
    try:
        # 1. Strict mode rejects missing trading day and logs rejected status
        gappy_fail = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "GAPPY", "exchange": "NSE"},
            headers=headers,
        )
        assert gappy_fail.status_code == 400
        gappy_logs = client.get(
            "/api/v1/market-data/ingestion-logs?symbol=GAPPY", headers=headers
        ).json()
        assert gappy_logs[0]["status"] == "rejected"
        assert gappy_logs[0]["missing_sessions_count"] == 1

        # Explicit allow_missing_sessions=True records "partial" with warning
        gappy_ok = client.post(
            "/api/v1/market-data/ingest-historical",
            json={
                "provider": "mock",
                "symbol": "GAPPY",
                "exchange": "NSE",
                "allow_missing_sessions": True,
            },
            headers=headers,
        )
        assert gappy_ok.status_code == 200
        assert gappy_ok.json()["status"] == "partial"
        assert len(gappy_ok.json()["missing_sessions"]) == 1

        # 2. Ingest MOCKINFY + NIFTY50 NSE series via MockMarketDataProvider
        infy_res = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "MOCKINFY.NS", "timeframe": "1d"},
            headers=headers,
        )
        assert infy_res.status_code == 200
        infy_payload = infy_res.json()
        infy_id = infy_payload["instrument"]["id"]
        assert infy_payload["status"] == "success"
        assert infy_payload["candles_inserted"] == 260
        assert infy_payload["corporate_actions_inserted"] == 1
        assert infy_payload["instrument"]["isin"] == "INE009A01021"
        assert infy_payload["instrument"]["sector"] == "IT Services"

        # Register secondary broker mapping & test conflict protection
        map_res = client.post(
            f"/api/v1/instruments/{infy_id}/mappings",
            json={
                "provider": "kite_connect",
                "exchange": "NSE",
                "provider_symbol": "MOCKINFY",
                "provider_token": "408065",
            },
            headers=headers,
        )
        assert map_res.status_code == 201
        mappings = client.get(f"/api/v1/instruments/{infy_id}/mappings", headers=headers).json()
        assert {m["provider"] for m in mappings} == {"kite_connect", "mock"}

        actions = client.get(
            f"/api/v1/instruments/{infy_id}/corporate-actions", headers=headers
        ).json()
        assert len(actions) == 1
        assert Decimal(str(actions[0]["cash_amount"])) == Decimal("20.00")

        nifty_res = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "NIFTY50", "exchange": "NSE"},
            headers=headers,
        )
        assert nifty_res.status_code == 200
        nifty_id = nifty_res.json()["instrument"]["id"]

        # Conflict check: another instrument cannot claim kite_connect:NSE:MOCKINFY
        dup_map = client.post(
            f"/api/v1/instruments/{nifty_id}/mappings",
            json={
                "provider": "kite_connect",
                "exchange": "NSE",
                "provider_symbol": "MOCKINFY",
                "provider_token": "999999",
            },
            headers=headers,
        )
        assert dup_map.status_code == 400

        # 3. Seed & evaluate Phase 4B + 4C strategies on ingested NSE candles
        seed_res = client.post("/api/v1/strategies/seed-implemented", headers=headers)
        assert seed_res.status_code == 200

        min_eval = client.post(
            "/api/v1/strategies/evaluate",
            json={
                "instrument_id": infy_id,
                "strategy_code": "minervini",
                "timeframe": "1d",
                "benchmark_instrument_id": nifty_id,
            },
            headers=headers,
        )
        assert min_eval.status_code == 200
        assert min_eval.json()["action"] in {"BUY", "HOLD", "NO_SIGNAL"}
        assert len(min_eval.json()["rule_checks"]) >= 9

        # O'Neil MUST fail closed (NO_SIGNAL) without fundamental data
        oneil_no_fund = client.post(
            "/api/v1/strategies/evaluate",
            json={
                "instrument_id": infy_id,
                "strategy_code": "oneil",
                "timeframe": "1d",
                "benchmark_instrument_id": nifty_id,
            },
            headers=headers,
        )
        assert oneil_no_fund.status_code == 200
        assert oneil_no_fund.json()["action"] == "NO_SIGNAL"

        # With explicit FundamentalSnapshot, O'Neil evaluates cleanly
        oneil_with_fund = client.post(
            "/api/v1/strategies/evaluate",
            json={
                "instrument_id": infy_id,
                "strategy_code": "oneil",
                "timeframe": "1d",
                "benchmark_instrument_id": nifty_id,
                "fundamentals": {
                    "quarterly_eps_growth": "0.38",
                    "annual_eps_growth": "0.34",
                    "quarterly_sales_growth": "0.31",
                    "institutional_holders_count": 48,
                    "institutional_ownership_pct": "24.50",
                    "institutional_holders_change": 5,
                    "reported_at": infy_bars[255].bar_time,
                },
            },
            headers=headers,
        )
        assert oneil_with_fund.status_code == 200
        assert oneil_with_fund.json()["action"] in {"BUY", "HOLD", "NO_SIGNAL"}
        assert len(oneil_with_fund.json()["rule_checks"]) >= 6

        wein_eval = client.post(
            "/api/v1/strategies/evaluate",
            json={
                "instrument_id": infy_id,
                "strategy_code": "weinstein",
                "timeframe": "1d",
                "benchmark_instrument_id": nifty_id,
            },
            headers=headers,
        )
        assert wein_eval.status_code == 200
        assert wein_eval.json()["action"] in {"BUY", "HOLD", "SELL", "NO_SIGNAL"}
        assert any(
            "stage" in rc["code"].lower() or "stage" in rc["description"].lower()
            for rc in wein_eval.json()["rule_checks"]
        )

        # Out-of-session intraday NSE bar (16:00 IST) must be rejected cleanly
        bad_intraday_bar = Bar(
            symbol="MOCKINFY",
            exchange="NSE",
            timeframe="5m",
            bar_time="2024-06-03T16:00:00+05:30",
            open=Decimal("1500.00"),
            high=Decimal("1510.00"),
            low=Decimal("1495.00"),
            close=Decimal("1505.00"),
            volume=5000,
            source="mock",
            quality_status="ok",
        )
        mock_provider.register_series(
            symbol="MOCKINFY",
            exchange="NSE",
            timeframe="5m",
            bars=[bad_intraday_bar],
        )
        intraday_fail = client.post(
            "/api/v1/market-data/ingest-historical",
            json={"provider": "mock", "symbol": "MOCKINFY", "exchange": "NSE", "timeframe": "5m"},
            headers=headers,
        )
        assert intraday_fail.status_code == 400
    finally:
        engine.dispose()


def test_stored_mapping_resolves_broker_token_automatically(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'map_auto.db').as_posix()}"
    engine = make_engine(db_url)
    from app.database.session import create_schema

    create_schema(engine)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))
    factory = make_session_factory(engine)

    seen_urls: list[str] = []

    def kite_handler(request: httpx.Request) -> httpx.Response:
        seen_urls.append(request.url.path)
        return httpx.Response(
            200,
            json={
                "status": "success",
                "data": {"candles": [["2024-01-24T00:00:00+0530", 1500, 1525, 1495, 1520, 90000]]},
            },
        )

    kite = KiteConnectProvider(
        api_key="k_key",
        access_token="k_tok",
        transport=httpx.MockTransport(kite_handler),
        sleep_fn=lambda _: None,
    )
    registry = ProviderRegistry([kite])

    with session_scope(factory) as session:
        inst = get_or_create_instrument(
            session,
            symbol="SBIN",
            exchange="NSE",
            is_sample=False,
            provenance="broker_feed",
        )
        register_instrument_mapping(
            session,
            instrument=inst,
            provider="kite_connect",
            exchange="NSE",
            provider_symbol="SBIN",
            provider_token="779521",
        )

    # Call ingest without passing provider_token explicitly: must resolve "779521" from DB mapping!
    with session_scope(factory) as session:
        summary = ingest_from_provider(
            session,
            registry=registry,
            provider_name="kite_connect",
            request=HistoricalFetchRequest(symbol="SBIN", exchange="NSE", timeframe="1d"),
        )
        assert summary.candles_inserted == 1
        assert seen_urls == ["/instruments/historical/779521/day"]
        stored = list_instrument_mappings(session, instrument_id=summary.instrument.id)
        assert stored[0].provider_token == "779521"

    engine.dispose()


def test_data_coverage_provider_health_logs_and_duplicate_overlap_guard(tmp_path: Path) -> None:
    db_url = f"sqlite:///{(tmp_path / 'coverage_p4e.db').as_posix()}"
    settings = Settings(database_url=db_url, api_token="p4e-token")
    engine = make_engine(db_url)
    app = create_app(settings=settings, engine=engine)
    seed_test_verified_calendar(engine, years=(2024, 2025, 2026))

    mock_provider: MockMarketDataProvider = app.state.provider_registry.get("mock")
    nse_bars = _build_nse_daily_bars(symbol="RELIANCE", exchange="NSE", source="mock", trading_days=8)
    mock_provider.register_series(
        symbol="RELIANCE",
        exchange="NSE",
        timeframe="1d",
        bars=nse_bars,
        corporate_actions=[
            CorporateActionRecord(
                symbol="RELIANCE",
                exchange="NSE",
                action_type="dividend",
                ex_date=date(2024, 1, 5),
                cash_amount=Decimal("10.00"),
                source="mock",
            )
        ],
    )
    gappy_bars = _build_nse_daily_bars(symbol="WIPRO", exchange="NSE", source="mock", trading_days=6)
    del gappy_bars[2]
    mock_provider.register_series(symbol="WIPRO", exchange="NSE", timeframe="1d", bars=gappy_bars)

    client = TestClient(app)
    headers = {"Authorization": "Bearer p4e-token"}
    try:
        # Ingest sample (synthetic), valid RELIANCE (real), partial WIPRO, and a failed outage run
        assert client.post("/api/v1/market-data/ingest-sample", headers=headers).status_code == 200
        assert (
            client.post(
                "/api/v1/market-data/ingest-historical",
                json={"provider": "mock", "symbol": "RELIANCE", "exchange": "NSE"},
                headers=headers,
            ).status_code
            == 200
        )

        # Duplicate range guard must block accidental re-ingestion when enabled
        dup_guard = client.post(
            "/api/v1/market-data/ingest-historical",
            json={
                "provider": "mock",
                "symbol": "RELIANCE",
                "exchange": "NSE",
                "prevent_duplicate_range": True,
            },
            headers=headers,
        )
        assert dup_guard.status_code == 400
        assert "Duplicate ingestion prevented" in dup_guard.json()["detail"]

        # Partial WIPRO with allow_missing_sessions=True
        assert (
            client.post(
                "/api/v1/market-data/ingest-historical",
                json={
                    "provider": "mock",
                    "symbol": "WIPRO",
                    "exchange": "NSE",
                    "allow_missing_sessions": True,
                },
                headers=headers,
            ).status_code
            == 200
        )

        # Failed outage attempt
        mock_provider.healthy = False
        assert (
            client.post(
                "/api/v1/market-data/ingest-historical",
                json={"provider": "mock", "symbol": "INFY", "exchange": "NSE"},
                headers=headers,
            ).status_code
            == 502
        )
        mock_provider.healthy = True

        # Provider health includes last_success_at, last_error_at, last_error_message, counts
        providers = {p["provider"]: p for p in client.get("/api/v1/market-data/providers", headers=headers).json()}
        mock_status = providers["mock"]
        assert mock_status["last_status"] == "failed"
        assert mock_status["last_success_at"] is not None
        assert mock_status["last_error_at"] is not None
        assert "offline" in (mock_status["last_error_message"] or "").lower()
        assert mock_status["recent_success_count"] == 2
        assert mock_status["recent_failure_count"] == 2

        # Coverage endpoint separates synthetic sample cleanly and reports exact gaps & corporate actions
        cov = {(c["symbol"], c["timeframe"]): c for c in client.get("/api/v1/market-data/coverage", headers=headers).json()}
        assert cov[("LQDEMO", "1d")]["is_sample"] is True
        assert cov[("LQDEMO", "1d")]["provenance"] == "synthetic_sample"
        assert cov[("LQDEMO", "1d")]["candle_count"] == 26

        rel = cov[("RELIANCE", "1d")]
        assert rel["is_sample"] is False
        assert rel["provenance"] == "historical_import"
        assert rel["candle_count"] == 8
        assert rel["missing_sessions_count"] == 0
        assert rel["corporate_actions_count"] == 1
        assert rel["invalid_ohlcv_count"] == 0
        assert "mock" in rel["sources"]

        wipro = cov[("WIPRO", "1d")]
        assert wipro["missing_sessions_count"] == 1
        assert wipro["last_ingestion_status"] == "partial"
    finally:
        engine.dispose()
