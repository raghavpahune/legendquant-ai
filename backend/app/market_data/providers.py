"""Provider-based NSE/BSE market-data architecture and broker/CSV adapters.

This module intentionally handles market data ingestion and normalization ONLY.
Order routing remains strictly paper-only (`live_trading_enabled == False`).

Documented provider capabilities & licensing summaries:
- Licensed Historical CSV (`historical_csv`): offline NSE/BSE vendor/Bhavcopy CSV import; free locally.
- Zerodha Kite Connect (`kite_connect`): `GET /instruments/historical/{token}/{interval}`;
  requires paid Connect Plan (INR 500/month per API key; Personal free tier excludes historical data);
  rate limit 3 requests/sec; intervals minute..60minute and day.
- Upstox API v3 (`upstox`): `GET /v3/historical-candle/{instrumentKey}/{unit}/{interval}/{to}/{from}`;
  v2 historical API is officially deprecated by Upstox; included for Upstox account holders via OAuth;
  rate limits 50 req/sec, 500 req/min, 2000 req/30min; days/weeks/months since Jan 2000, intraday since Jan 2022.
- Angel One SmartAPI (`angel_one`): `POST /rest/secure/angelbroking/historical/v1/getCandleData`;
  free for active Angel One trading accounts; documented limits 3 req/sec, 180 req/min, 5000 req/hour
  (throttles via HTTP 403 / AB1021 requiring exponential backoff).
"""

from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
import csv
from dataclasses import dataclass, field
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
import json
from pathlib import Path
from threading import Lock
import time

import httpx

from app.core.config import Settings
from app.core.money import price, to_decimal
from app.market_data.bars import Bar
from app.market_data.calendar import (
    normalize_exchange_symbol,
    normalize_market_timestamp,
)
from app.market_data.quality import validate_ohlc


class ProviderNotImplemented(NotImplementedError):
    """Legacy exception kept for backwards compatibility."""


class MarketDataProviderError(RuntimeError):
    """Base error raised when a market-data provider cannot serve valid data."""


class ProviderNotConfiguredError(MarketDataProviderError):
    """Raised fail-closed when required provider credentials are absent."""


class ProviderRateLimitError(MarketDataProviderError):
    """Raised when provider throttling persists across retries."""

    def __init__(self, message: str, *, retry_after_seconds: int = 1) -> None:
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class ProviderRequestError(MarketDataProviderError):
    """Raised on network failures, HTTP errors, invalid paths, or malformed payloads."""


@dataclass(frozen=True)
class ProviderCapabilities:
    name: str
    display_name: str
    exchanges: tuple[str, ...]
    supports_daily: bool
    supports_intraday: bool
    supported_timeframes: tuple[str, ...]
    supports_corporate_actions: bool
    pricing_summary: str
    rate_limit_summary: str
    historical_coverage_summary: str
    requires_credentials: bool
    license_notes: str


@dataclass(frozen=True)
class InstrumentMetadataRecord:
    symbol: str
    exchange: str
    name: str
    isin: str | None = None
    sector: str | None = None
    lot_size: int = 1
    provider: str = ""
    provider_symbol: str = ""
    provider_token: str | None = None
    currency: str = "INR"
    provenance: str = "historical_import"


@dataclass(frozen=True)
class CorporateActionRecord:
    symbol: str
    exchange: str
    action_type: str  # dividend | split | bonus | rights | merger | other
    ex_date: date
    ratio_numerator: Decimal | None = None
    ratio_denominator: Decimal | None = None
    cash_amount: Decimal | None = None
    source: str = ""
    notes: str = ""


@dataclass(frozen=True)
class HistoricalFetchRequest:
    symbol: str
    exchange: str
    timeframe: str = "1d"
    start_date: date | None = None
    end_date: date | None = None
    provider_symbol: str | None = None
    provider_token: str | None = None
    csv_path: str | None = None
    corporate_actions_path: str | None = None
    isin: str | None = None
    sector: str | None = None


@dataclass(frozen=True)
class HistoricalFetchResult:
    provider: str
    provenance: str
    bars: list[Bar]
    corporate_actions: list[CorporateActionRecord] = field(default_factory=list)
    instrument_metadata: InstrumentMetadataRecord | None = None
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProviderHealthStatus:
    provider: str
    configured: bool
    healthy: bool
    status: str  # healthy | unconfigured | degraded | unreachable
    latency_ms: int | None
    message: str
    capabilities: ProviderCapabilities
    checked_at: str


class ProviderRateLimiter:
    """Thread-safe minimum-interval rate limiter for outbound broker API requests."""

    def __init__(
        self,
        max_requests_per_second: Decimal | float | int,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        rate = float(max_requests_per_second)
        if rate <= 0:
            raise ValueError("max_requests_per_second must be positive")
        self._min_interval = 1.0 / rate
        self._clock = clock
        self._sleep = sleep_fn
        self._lock = Lock()
        self._last_call: float | None = None

    def acquire(self) -> None:
        with self._lock:
            now = self._clock()
            if self._last_call is not None:
                elapsed = now - self._last_call
                if elapsed < self._min_interval:
                    self._sleep(self._min_interval - elapsed)
                    now = self._clock()
            self._last_call = now


def _safe_decimal_from_raw(value: object, *, field_name: str) -> Decimal:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"Invalid {field_name}: {value!r}")
    if isinstance(value, Decimal):
        return to_decimal(value, name=field_name)
    if isinstance(value, (int, float)):
        # Broker JSON arrays encode floats cleanly when converted via str() at network boundary
        try:
            dec = Decimal(str(value))
        except InvalidOperation as exc:
            raise ValueError(f"Invalid {field_name}: {value!r}") from exc
        if not dec.is_finite():
            raise ValueError(f"Non-finite {field_name}: {value!r}")
        return dec
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"Missing {field_name}")
        try:
            dec = Decimal(stripped)
        except InvalidOperation as exc:
            raise ValueError(f"Invalid decimal for {field_name}: {value!r}") from exc
        if not dec.is_finite():
            raise ValueError(f"Non-finite {field_name}: {value!r}")
        return dec
    raise ValueError(f"Unsupported type for {field_name}: {type(value).__name__}")


def _safe_int_from_raw(value: object, *, field_name: str) -> int:
    if isinstance(value, bool) or value is None:
        raise ValueError(f"Invalid {field_name}: {value!r}")
    if isinstance(value, int):
        return value
    if isinstance(value, float):
        if not float(value).is_integer():
            raise ValueError(f"Non-integer {field_name}: {value!r}")
        return int(value)
    if isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError(f"Missing {field_name}")
        return int(Decimal(stripped))
    raise ValueError(f"Unsupported type for {field_name}: {type(value).__name__}")


def _build_validated_bar(
    *,
    symbol: str,
    exchange: str,
    timeframe: str,
    bar_time: str,
    raw_open: object,
    raw_high: object,
    raw_low: object,
    raw_close: object,
    raw_volume: object,
    source: str,
) -> Bar:
    if source == "sample_file":
        raise ProviderRequestError("Provider cannot emit 'sample_file' source")
    o = price(_safe_decimal_from_raw(raw_open, field_name="open"))
    h = price(_safe_decimal_from_raw(raw_high, field_name="high"))
    l = price(_safe_decimal_from_raw(raw_low, field_name="low"))
    c = price(_safe_decimal_from_raw(raw_close, field_name="close"))
    vol = _safe_int_from_raw(raw_volume, field_name="volume")
    status = validate_ohlc(o, h, l, c, vol)
    if status != "ok":
        raise ProviderRequestError(f"Bar failed OHLCV validation at {bar_time}: {status}")
    return Bar(
        symbol=symbol,
        exchange=exchange,
        timeframe=timeframe,
        bar_time=bar_time,
        open=o,
        high=h,
        low=l,
        close=c,
        volume=vol,
        source=source,
        quality_status="ok",
    )


class BaseMarketDataProvider(ABC):
    """Abstract provider contract shared across local CSV, mock, and broker adapters."""

    @property
    @abstractmethod
    def name(self) -> str:
        """Canonical provider identifier."""

    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        """Static documentation of supported markets, pricing, limits, and coverage."""

    @abstractmethod
    def is_configured(self) -> bool:
        """Return True iff required credentials or paths exist to serve requests."""

    @abstractmethod
    def check_health(self) -> ProviderHealthStatus:
        """Return live provider health without leaking secrets."""

    @abstractmethod
    def lookup_instrument(self, symbol: str, exchange: str) -> InstrumentMetadataRecord:
        """Normalize symbol/exchange into provider-specific mapping metadata."""

    @abstractmethod
    def fetch_historical_bars(
        self, request: HistoricalFetchRequest
    ) -> HistoricalFetchResult:
        """Fetch and validate historical OHLCV bars (and optional corporate actions)."""

    def fetch_corporate_actions(
        self,
        symbol: str,  # noqa: ARG002
        exchange: str,  # noqa: ARG002
        start_date: date | None = None,  # noqa: ARG002
        end_date: date | None = None,  # noqa: ARG002
    ) -> list[CorporateActionRecord]:
        return []


class HttpResilientProvider(BaseMarketDataProvider, ABC):
    """Shared HTTP client with timeout, rate limiting, and bounded exponential backoff."""

    def __init__(
        self,
        *,
        rate_limit_per_second: float,
        timeout_seconds: float = 10.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.25,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if max_retries < 0:
            raise ValueError("max_retries must be >= 0")
        self._timeout = timeout_seconds
        self._max_retries = max_retries
        self._backoff_base = backoff_base_seconds
        self._transport = transport
        self._clock = clock
        self._sleep = sleep_fn
        self._limiter = ProviderRateLimiter(
            rate_limit_per_second, clock=clock, sleep_fn=sleep_fn
        )

    def _new_client(self) -> httpx.Client:
        return httpx.Client(timeout=self._timeout, transport=self._transport)

    def _request_json(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        params: dict[str, object] | None = None,
        json_body: dict[str, object] | None = None,
    ) -> dict[str, object]:
        last_exc: Exception | None = None
        for attempt in range(self._max_retries + 1):
            self._limiter.acquire()
            try:
                with self._new_client() as client:
                    resp = client.request(
                        method,
                        url,
                        headers=headers,
                        params=params,
                        json=json_body,
                    )
            except httpx.HTTPError as exc:
                last_exc = exc
                if attempt < self._max_retries:
                    self._sleep(self._backoff_base * (2**attempt))
                    continue
                raise ProviderRequestError(
                    f"{self.name}: network/timeout failure ({type(exc).__name__})"
                ) from exc

            if resp.status_code == 401:
                raise ProviderRequestError(
                    f"{self.name}: authentication failed (HTTP 401); check configured credentials."
                )

            if resp.status_code == 429 or (
                resp.status_code == 403 and "access rate" in resp.text.lower()
            ):
                retry_after = int(resp.headers.get("Retry-After", "1") or "1")
                if attempt < self._max_retries:
                    self._sleep(max(float(retry_after), self._backoff_base * (2**attempt)))
                    continue
                raise ProviderRateLimitError(
                    f"{self.name}: rate limit exceeded (HTTP {resp.status_code}).",
                    retry_after_seconds=retry_after,
                )

            if resp.status_code >= 500:
                last_exc = ProviderRequestError(
                    f"{self.name}: upstream HTTP {resp.status_code}"
                )
                if attempt < self._max_retries:
                    self._sleep(self._backoff_base * (2**attempt))
                    continue
                raise last_exc

            if resp.status_code >= 400:
                raise ProviderRequestError(
                    f"{self.name}: HTTP {resp.status_code} response rejected."
                )

            try:
                payload = resp.json()
            except ValueError as exc:
                raise ProviderRequestError(f"{self.name}: non-JSON response") from exc
            if not isinstance(payload, dict):
                raise ProviderRequestError(f"{self.name}: expected JSON object payload")
            return payload

        raise ProviderRequestError(f"{self.name}: request failed") from last_exc


class LicensedCsvMarketDataProvider(BaseMarketDataProvider):
    """Offline/local NSE & BSE historical CSV adapter with path-traversal protection."""

    def __init__(self, *, allowed_base_dir: Path | None = None) -> None:
        self._allowed_base_dir = allowed_base_dir.resolve() if allowed_base_dir else None

    @property
    def name(self) -> str:
        return "historical_csv"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name="historical_csv",
            display_name="Licensed Historical CSV / Bhavcopy Import",
            exchanges=("NSE", "BSE"),
            supports_daily=True,
            supports_intraday=True,
            supported_timeframes=("1d", "1w", "1m", "5m", "15m", "60m"),
            supports_corporate_actions=True,
            pricing_summary="Local file import; data sourcing subject to user's vendor/NSE/BSE license.",
            rate_limit_summary="Local I/O (no HTTP rate limits).",
            historical_coverage_summary="Supports full multi-year EOD & intraday history contained in imported CSVs.",
            requires_credentials=False,
            license_notes="Never substitutes synthetic sample data; rejects sample_file rows.",
        )

    def is_configured(self) -> bool:
        return True

    def check_health(self) -> ProviderHealthStatus:
        base_ok = self._allowed_base_dir is None or self._allowed_base_dir.exists()
        return ProviderHealthStatus(
            provider=self.name,
            configured=True,
            healthy=base_ok,
            status="healthy" if base_ok else "degraded",
            latency_ms=0,
            message=(
                "Historical CSV adapter ready."
                if base_ok
                else f"Configured historical directory missing: {self._allowed_base_dir}"
            ),
            capabilities=self.capabilities,
            checked_at=datetime.now(timezone.utc).isoformat(),
        )

    def lookup_instrument(self, symbol: str, exchange: str) -> InstrumentMetadataRecord:
        clean_sym, clean_exch = normalize_exchange_symbol(symbol, exchange)
        if clean_exch == "SAMPLE":
            raise ProviderRequestError("historical_csv refuses synthetic SAMPLE exchange")
        return InstrumentMetadataRecord(
            symbol=clean_sym,
            exchange=clean_exch,
            name=f"{clean_sym} ({clean_exch})",
            provider=self.name,
            provider_symbol=clean_sym,
            provenance="historical_import",
        )

    def _resolve_safe_path(self, raw_path: str) -> Path:
        if not raw_path or not raw_path.strip():
            raise ProviderRequestError("csv_path is required for historical_csv provider")
        p = Path(raw_path.strip())
        if not p.is_absolute() and self._allowed_base_dir is not None:
            resolved = (self._allowed_base_dir / p).resolve()
        else:
            resolved = p.resolve()
        if self._allowed_base_dir is not None and not resolved.is_relative_to(
            self._allowed_base_dir
        ):
            raise ProviderRequestError(
                "csv_path must reside inside configured HISTORICAL_DATA_DIR"
            )
        if not resolved.exists() or not resolved.is_file():
            raise ProviderRequestError(f"Historical CSV file not found: {resolved.name}")
        return resolved

    @staticmethod
    def _col(row: dict[str, str], *candidates: str) -> str | None:
        lower_map = {k.strip().lower(): v for k, v in row.items() if k is not None}
        for cand in candidates:
            if cand.lower() in lower_map and lower_map[cand.lower()] is not None:
                return lower_map[cand.lower()].strip()
        return None

    def _load_corporate_actions(
        self, raw_path: str | None, *, symbol: str, exchange: str
    ) -> list[CorporateActionRecord]:
        if not raw_path:
            return []
        resolved = self._resolve_safe_path(raw_path)
        actions: list[CorporateActionRecord] = []
        with resolved.open(newline="", encoding="utf-8") as handle:
            for row in csv.DictReader(handle):
                row_sym = self._col(row, "symbol", "SYMBOL") or symbol
                row_exch = self._col(row, "exchange", "EXCHANGE") or exchange
                ns, ne = normalize_exchange_symbol(row_sym, row_exch)
                if ns != symbol or ne != exchange:
                    continue
                atype = (self._col(row, "action_type", "type") or "other").lower()
                ex_raw = self._col(row, "ex_date", "date")
                if not ex_raw:
                    raise ProviderRequestError("Corporate action row missing ex_date")
                ex_dt = date.fromisoformat(ex_raw)
                num = self._col(row, "ratio_numerator", "numerator")
                den = self._col(row, "ratio_denominator", "denominator")
                cash = self._col(row, "cash_amount", "dividend", "amount")
                actions.append(
                    CorporateActionRecord(
                        symbol=symbol,
                        exchange=exchange,
                        action_type=atype,
                        ex_date=ex_dt,
                        ratio_numerator=_safe_decimal_from_raw(num, field_name="ratio_numerator") if num else None,
                        ratio_denominator=_safe_decimal_from_raw(den, field_name="ratio_denominator") if den else None,
                        cash_amount=_safe_decimal_from_raw(cash, field_name="cash_amount") if cash else None,
                        source="historical_csv",
                        notes=self._col(row, "notes", "remarks") or "",
                    )
                )
        return actions

    def fetch_historical_bars(
        self, request: HistoricalFetchRequest
    ) -> HistoricalFetchResult:
        clean_sym, clean_exch = normalize_exchange_symbol(request.symbol, request.exchange)
        if clean_exch == "SAMPLE":
            raise ProviderRequestError("historical_csv refuses synthetic SAMPLE exchange")
        csv_file = self._resolve_safe_path(request.csv_path or "")
        is_daily = request.timeframe in {"1d", "1w"}
        bars: list[Bar] = []
        discovered_isin = request.isin

        with csv_file.open(newline="", encoding="utf-8") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames:
                raise ProviderRequestError("Historical CSV file has no header row")
            for idx, row in enumerate(reader, start=1):
                src = self._col(row, "source", "SOURCE")
                if src == "sample_file":
                    raise ProviderRequestError(
                        "Refusing sample_file rows in historical_csv provider"
                    )
                row_sym = self._col(row, "symbol", "SYMBOL")
                row_exch = self._col(row, "exchange", "EXCHANGE")
                if row_sym:
                    ns, ne = normalize_exchange_symbol(row_sym, row_exch or clean_exch)
                    if ns != clean_sym or ne != clean_exch:
                        continue
                row_isin = self._col(row, "isin", "ISIN")
                if row_isin and not discovered_isin:
                    discovered_isin = row_isin
                raw_ts = self._col(row, "bar_time", "timestamp", "datetime", "date")
                if not raw_ts:
                    raise ProviderRequestError(f"Row {idx} missing date/bar_time column")
                norm_ts = normalize_market_timestamp(raw_ts, is_daily=is_daily)
                bar_date = datetime.fromisoformat(norm_ts).date()
                if request.start_date and bar_date < request.start_date:
                    continue
                if request.end_date and bar_date > request.end_date:
                    continue
                bar = _build_validated_bar(
                    symbol=clean_sym,
                    exchange=clean_exch,
                    timeframe=request.timeframe,
                    bar_time=norm_ts,
                    raw_open=self._col(row, "open", "OPEN", "open_price"),
                    raw_high=self._col(row, "high", "HIGH", "high_price"),
                    raw_low=self._col(row, "low", "LOW", "low_price"),
                    raw_close=self._col(row, "close", "CLOSE", "close_price"),
                    raw_volume=self._col(row, "volume", "VOLUME", "tottrdqty"),
                    source="historical_csv",
                )
                bars.append(bar)

        bars.sort(key=lambda b: datetime.fromisoformat(b.bar_time).astimezone(timezone.utc))
        corp_actions = self._load_corporate_actions(
            request.corporate_actions_path, symbol=clean_sym, exchange=clean_exch
        )
        meta = InstrumentMetadataRecord(
            symbol=clean_sym,
            exchange=clean_exch,
            name=f"{clean_sym} ({clean_exch})",
            isin=discovered_isin,
            sector=request.sector,
            provider=self.name,
            provider_symbol=clean_sym,
            provenance="historical_import",
        )
        return HistoricalFetchResult(
            provider=self.name,
            provenance="historical_import",
            bars=bars,
            corporate_actions=corp_actions,
            instrument_metadata=meta,
        )


class MockMarketDataProvider(BaseMarketDataProvider):
    """Deterministic in-memory provider for automated tests and verification."""

    def __init__(self) -> None:
        self._series: dict[tuple[str, str, str], list[Bar]] = {}
        self._actions: dict[tuple[str, str], list[CorporateActionRecord]] = {}
        self._metadata: dict[tuple[str, str], InstrumentMetadataRecord] = {}
        self._failures_remaining: int = 0
        self._failure_exc: MarketDataProviderError | None = None
        self.healthy: bool = True

    @property
    def name(self) -> str:
        return "mock"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name="mock",
            display_name="Deterministic Mock Provider (Testing Only)",
            exchanges=("NSE", "BSE"),
            supports_daily=True,
            supports_intraday=True,
            supported_timeframes=("1d", "1w", "1m", "5m", "15m", "60m"),
            supports_corporate_actions=True,
            pricing_summary="Test fixture provider (zero network calls).",
            rate_limit_summary="Unlimited in-memory.",
            historical_coverage_summary="Deterministic test fixtures registered by caller.",
            requires_credentials=False,
            license_notes="For automated tests only; never used in place of real broker downtime.",
        )

    def register_series(
        self,
        *,
        symbol: str,
        exchange: str,
        timeframe: str,
        bars: Sequence[Bar],
        metadata: InstrumentMetadataRecord | None = None,
        corporate_actions: Sequence[CorporateActionRecord] = (),
    ) -> None:
        ns, ne = normalize_exchange_symbol(symbol, exchange)
        self._series[(ns, ne, timeframe)] = list(bars)
        if metadata is not None:
            self._metadata[(ns, ne)] = metadata
        if corporate_actions:
            self._actions[(ns, ne)] = list(corporate_actions)

    def configure_transient_failure(
        self, count: int, exc: MarketDataProviderError
    ) -> None:
        self._failures_remaining = count
        self._failure_exc = exc

    def is_configured(self) -> bool:
        return True

    def check_health(self) -> ProviderHealthStatus:
        return ProviderHealthStatus(
            provider=self.name,
            configured=True,
            healthy=self.healthy,
            status="healthy" if self.healthy else "unreachable",
            latency_ms=1 if self.healthy else None,
            message="Mock provider healthy." if self.healthy else "Simulated outage.",
            capabilities=self.capabilities,
            checked_at=datetime.now(timezone.utc).isoformat(),
        )

    def lookup_instrument(self, symbol: str, exchange: str) -> InstrumentMetadataRecord:
        ns, ne = normalize_exchange_symbol(symbol, exchange)
        if (ns, ne) in self._metadata:
            return self._metadata[(ns, ne)]
        return InstrumentMetadataRecord(
            symbol=ns,
            exchange=ne,
            name=f"{ns} ({ne})",
            provider=self.name,
            provider_symbol=ns,
            provenance="historical_import",
        )

    def fetch_historical_bars(
        self, request: HistoricalFetchRequest
    ) -> HistoricalFetchResult:
        if self._failures_remaining > 0 and self._failure_exc is not None:
            self._failures_remaining -= 1
            raise self._failure_exc
        if not self.healthy:
            raise ProviderRequestError("Mock provider is simulated offline.")
        ns, ne = normalize_exchange_symbol(request.symbol, request.exchange)
        bars = list(self._series.get((ns, ne, request.timeframe), []))
        return HistoricalFetchResult(
            provider=self.name,
            provenance="historical_import",
            bars=bars,
            corporate_actions=list(self._actions.get((ns, ne), [])),
            instrument_metadata=self.lookup_instrument(ns, ne),
        )


class KiteConnectProvider(HttpResilientProvider):
    """Zerodha Kite Connect v3 historical candle adapter."""

    BASE_URL = "https://api.kite.trade"
    INTERVAL_MAP = {
        "1d": "day",
        "1m": "minute",
        "3m": "3minute",
        "5m": "5minute",
        "10m": "10minute",
        "15m": "15minute",
        "30m": "30minute",
        "60m": "60minute",
    }

    def __init__(
        self,
        *,
        api_key: str = "",
        access_token: str = "",
        timeout_seconds: float = 10.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.25,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(
            rate_limit_per_second=3.0,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            backoff_base_seconds=backoff_base_seconds,
            transport=transport,
            clock=clock,
            sleep_fn=sleep_fn,
        )
        self._api_key = api_key.strip()
        self._access_token = access_token.strip()

    @property
    def name(self) -> str:
        return "kite_connect"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name="kite_connect",
            display_name="Zerodha Kite Connect v3",
            exchanges=("NSE", "BSE"),
            supports_daily=True,
            supports_intraday=True,
            supported_timeframes=tuple(self.INTERVAL_MAP.keys()),
            supports_corporate_actions=False,
            pricing_summary="Paid Connect add-on required (INR 500/month per API key); Personal free tier excludes historical data.",
            rate_limit_summary="3 requests/second on historical candle endpoint; HTTP 429 on excess.",
            historical_coverage_summary="Supports minute..60minute and daily candles across multi-year chunked windows.",
            requires_credentials=True,
            license_notes="Requires KITE_API_KEY + KITE_ACCESS_TOKEN and Zerodha Connect subscription; single-user developer terms apply.",
        )

    def is_configured(self) -> bool:
        return bool(self._api_key and self._access_token)

    def _auth_headers(self) -> dict[str, str]:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "Kite Connect credentials missing (KITE_API_KEY / KITE_ACCESS_TOKEN)."
            )
        return {
            "X-Kite-Version": "3",
            "Authorization": f"token {self._api_key}:{self._access_token}",
        }

    def check_health(self) -> ProviderHealthStatus:
        ts = datetime.now(timezone.utc).isoformat()
        if not self.is_configured():
            return ProviderHealthStatus(
                provider=self.name,
                configured=False,
                healthy=False,
                status="unconfigured",
                latency_ms=None,
                message="KITE_API_KEY and KITE_ACCESS_TOKEN not configured.",
                capabilities=self.capabilities,
                checked_at=ts,
            )
        start = self._clock()
        try:
            self._request_json(
                "GET", f"{self.BASE_URL}/user/profile", headers=self._auth_headers()
            )
            ms = int((self._clock() - start) * 1000)
            return ProviderHealthStatus(
                provider=self.name,
                configured=True,
                healthy=True,
                status="healthy",
                latency_ms=ms,
                message="Kite Connect profile check succeeded.",
                capabilities=self.capabilities,
                checked_at=ts,
            )
        except MarketDataProviderError as exc:
            return ProviderHealthStatus(
                provider=self.name,
                configured=True,
                healthy=False,
                status="unreachable",
                latency_ms=None,
                message=str(exc),
                capabilities=self.capabilities,
                checked_at=ts,
            )

    def lookup_instrument(self, symbol: str, exchange: str) -> InstrumentMetadataRecord:
        ns, ne = normalize_exchange_symbol(symbol, exchange)
        return InstrumentMetadataRecord(
            symbol=ns,
            exchange=ne,
            name=f"{ns} ({ne})",
            provider=self.name,
            provider_symbol=f"{ne}:{ns}",
            provenance="broker_feed",
        )

    def fetch_historical_bars(
        self, request: HistoricalFetchRequest
    ) -> HistoricalFetchResult:
        headers = self._auth_headers()
        ns, ne = normalize_exchange_symbol(request.symbol, request.exchange)
        interval = self.INTERVAL_MAP.get(request.timeframe)
        if interval is None:
            raise ProviderRequestError(f"Unsupported Kite Connect timeframe: {request.timeframe}")
        token = (request.provider_token or "").strip()
        if not token:
            raise ProviderRequestError(
                "Kite Connect requires numeric instrument_token (`provider_token` / InstrumentSymbolMapping)."
            )
        from_dt = (request.start_date or date(2024, 1, 1)).strftime("%Y-%m-%d 09:15:00")
        to_dt = (request.end_date or date.today()).strftime("%Y-%m-%d 15:30:00")
        payload = self._request_json(
            "GET",
            f"{self.BASE_URL}/instruments/historical/{token}/{interval}",
            headers=headers,
            params={"from": from_dt, "to": to_dt},
        )
        candles = ((payload.get("data") or {}) if isinstance(payload.get("data"), dict) else {}).get("candles")
        if not isinstance(candles, list):
            raise ProviderRequestError("kite_connect: response missing data.candles list")

        is_daily = request.timeframe == "1d"
        bars: list[Bar] = []
        for row in candles:
            if not isinstance(row, (list, tuple)) or len(row) < 6:
                raise ProviderRequestError("kite_connect: malformed candle tuple")
            ts = normalize_market_timestamp(str(row[0]), is_daily=is_daily)
            bars.append(
                _build_validated_bar(
                    symbol=ns,
                    exchange=ne,
                    timeframe=request.timeframe,
                    bar_time=ts,
                    raw_open=row[1],
                    raw_high=row[2],
                    raw_low=row[3],
                    raw_close=row[4],
                    raw_volume=row[5],
                    source="kite_connect",
                )
            )
        bars.sort(key=lambda b: datetime.fromisoformat(b.bar_time).astimezone(timezone.utc))
        return HistoricalFetchResult(
            provider=self.name,
            provenance="broker_feed",
            bars=bars,
            instrument_metadata=InstrumentMetadataRecord(
                symbol=ns,
                exchange=ne,
                name=f"{ns} ({ne})",
                provider=self.name,
                provider_symbol=f"{ne}:{ns}",
                provider_token=token,
                provenance="broker_feed",
            ),
        )


class UpstoxProvider(HttpResilientProvider):
    """Upstox Historical Candle Data v3 adapter (v2 is deprecated)."""

    BASE_URL = "https://api.upstox.com"
    TIMEFRAME_MAP = {
        "1d": ("days", "1"),
        "1w": ("weeks", "1"),
        "1m": ("minutes", "1"),
        "5m": ("minutes", "5"),
        "15m": ("minutes", "15"),
        "60m": ("hours", "1"),
    }

    def __init__(
        self,
        *,
        access_token: str = "",
        timeout_seconds: float = 10.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.25,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(
            rate_limit_per_second=50.0,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            backoff_base_seconds=backoff_base_seconds,
            transport=transport,
            clock=clock,
            sleep_fn=sleep_fn,
        )
        self._access_token = access_token.strip()

    @property
    def name(self) -> str:
        return "upstox"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name="upstox",
            display_name="Upstox Market Data API v3",
            exchanges=("NSE", "BSE"),
            supports_daily=True,
            supports_intraday=True,
            supported_timeframes=tuple(self.TIMEFRAME_MAP.keys()),
            supports_corporate_actions=False,
            pricing_summary="Included with Upstox trading account via OAuth API token.",
            rate_limit_summary="50 req/sec, 500 req/min, 2000 req/30min on Historical Candle v3.",
            historical_coverage_summary="Days/weeks/months from Jan 2000 (1 decade/req); minutes/hours from Jan 2022 (1 month/quarter window).",
            requires_credentials=True,
            license_notes="Uses Upstox v3 endpoint; v2 historical candle endpoint is deprecated by vendor.",
        )

    def is_configured(self) -> bool:
        return bool(self._access_token)

    def _auth_headers(self) -> dict[str, str]:
        if not self.is_configured():
            raise ProviderNotConfiguredError("UPSTOX_ACCESS_TOKEN is not configured.")
        return {
            "Accept": "application/json",
            "Authorization": f"Bearer {self._access_token}",
        }

    def check_health(self) -> ProviderHealthStatus:
        ts = datetime.now(timezone.utc).isoformat()
        if not self.is_configured():
            return ProviderHealthStatus(
                provider=self.name,
                configured=False,
                healthy=False,
                status="unconfigured",
                latency_ms=None,
                message="UPSTOX_ACCESS_TOKEN not configured.",
                capabilities=self.capabilities,
                checked_at=ts,
            )
        start = self._clock()
        try:
            self._request_json(
                "GET", f"{self.BASE_URL}/v2/user/profile", headers=self._auth_headers()
            )
            ms = int((self._clock() - start) * 1000)
            return ProviderHealthStatus(
                provider=self.name,
                configured=True,
                healthy=True,
                status="healthy",
                latency_ms=ms,
                message="Upstox API connectivity verified.",
                capabilities=self.capabilities,
                checked_at=ts,
            )
        except MarketDataProviderError as exc:
            return ProviderHealthStatus(
                provider=self.name,
                configured=True,
                healthy=False,
                status="unreachable",
                latency_ms=None,
                message=str(exc),
                capabilities=self.capabilities,
                checked_at=ts,
            )

    def lookup_instrument(self, symbol: str, exchange: str) -> InstrumentMetadataRecord:
        ns, ne = normalize_exchange_symbol(symbol, exchange)
        return InstrumentMetadataRecord(
            symbol=ns,
            exchange=ne,
            name=f"{ns} ({ne})",
            provider=self.name,
            provider_symbol=f"{ne}_EQ|{ns}",
            provenance="broker_feed",
        )

    def fetch_historical_bars(
        self, request: HistoricalFetchRequest
    ) -> HistoricalFetchResult:
        headers = self._auth_headers()
        ns, ne = normalize_exchange_symbol(request.symbol, request.exchange)
        mapping = self.TIMEFRAME_MAP.get(request.timeframe)
        if mapping is None:
            raise ProviderRequestError(f"Unsupported Upstox timeframe: {request.timeframe}")
        unit, interval = mapping
        inst_key = (request.provider_symbol or request.provider_token or "").strip()
        if not inst_key:
            if request.isin:
                inst_key = f"{ne}_EQ|{request.isin.strip().upper()}"
            else:
                raise ProviderRequestError(
                    "Upstox requires instrument_key (e.g. 'NSE_EQ|INE002A01018') or ISIN."
                )

        to_str = (request.end_date or date.today()).isoformat()
        path = f"{self.BASE_URL}/v3/historical-candle/{inst_key}/{unit}/{interval}/{to_str}"
        if request.start_date is not None:
            path = f"{path}/{request.start_date.isoformat()}"

        payload = self._request_json("GET", path, headers=headers)
        candles = ((payload.get("data") or {}) if isinstance(payload.get("data"), dict) else {}).get("candles")
        if not isinstance(candles, list):
            raise ProviderRequestError("upstox: response missing data.candles list")

        is_daily = request.timeframe in {"1d", "1w"}
        bars: list[Bar] = []
        for row in candles:
            if not isinstance(row, (list, tuple)) or len(row) < 6:
                raise ProviderRequestError("upstox: malformed candle entry")
            ts = normalize_market_timestamp(str(row[0]), is_daily=is_daily)
            bars.append(
                _build_validated_bar(
                    symbol=ns,
                    exchange=ne,
                    timeframe=request.timeframe,
                    bar_time=ts,
                    raw_open=row[1],
                    raw_high=row[2],
                    raw_low=row[3],
                    raw_close=row[4],
                    raw_volume=row[5],
                    source="upstox",
                )
            )
        bars.sort(key=lambda b: datetime.fromisoformat(b.bar_time).astimezone(timezone.utc))
        return HistoricalFetchResult(
            provider=self.name,
            provenance="broker_feed",
            bars=bars,
            instrument_metadata=InstrumentMetadataRecord(
                symbol=ns,
                exchange=ne,
                name=f"{ns} ({ne})",
                isin=request.isin,
                provider=self.name,
                provider_symbol=inst_key,
                provider_token=inst_key,
                provenance="broker_feed",
            ),
        )


class AngelOneSmartApiProvider(HttpResilientProvider):
    """Angel One SmartAPI historical candle adapter (`getCandleData`)."""

    BASE_URL = "https://apiconnect.angelone.in"
    INTERVAL_MAP = {
        "1d": "ONE_DAY",
        "1m": "ONE_MINUTE",
        "3m": "THREE_MINUTE",
        "5m": "FIVE_MINUTE",
        "10m": "TEN_MINUTE",
        "15m": "FIFTEEN_MINUTE",
        "30m": "THIRTY_MINUTE",
        "60m": "ONE_HOUR",
    }

    def __init__(
        self,
        *,
        api_key: str = "",
        jwt_token: str = "",
        timeout_seconds: float = 10.0,
        max_retries: int = 2,
        backoff_base_seconds: float = 0.25,
        transport: httpx.BaseTransport | None = None,
        clock: Callable[[], float] = time.monotonic,
        sleep_fn: Callable[[float], None] = time.sleep,
    ) -> None:
        super().__init__(
            rate_limit_per_second=3.0,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
            backoff_base_seconds=backoff_base_seconds,
            transport=transport,
            clock=clock,
            sleep_fn=sleep_fn,
        )
        self._api_key = api_key.strip()
        self._jwt_token = jwt_token.strip()

    @property
    def name(self) -> str:
        return "angel_one"

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name="angel_one",
            display_name="Angel One SmartAPI",
            exchanges=("NSE", "BSE"),
            supports_daily=True,
            supports_intraday=True,
            supported_timeframes=tuple(self.INTERVAL_MAP.keys()),
            supports_corporate_actions=False,
            pricing_summary="Free for active Angel One trading account holders.",
            rate_limit_summary="3 req/sec, 180 req/min, 5000 req/hour (throttles via HTTP 403/AB1021).",
            historical_coverage_summary="Supports ONE_DAY and 1-60 minute intervals across NSE/BSE via symboltoken.",
            requires_credentials=True,
            license_notes="Requires ANGEL_API_KEY + ANGEL_JWT_TOKEN (TOTP session login); strictly rate-throttled during peak hours.",
        )

    def is_configured(self) -> bool:
        return bool(self._api_key and self._jwt_token)

    def _auth_headers(self) -> dict[str, str]:
        if not self.is_configured():
            raise ProviderNotConfiguredError(
                "Angel One SmartAPI credentials missing (ANGEL_API_KEY / ANGEL_JWT_TOKEN)."
            )
        return {
            "X-PrivateKey": self._api_key,
            "Authorization": f"Bearer {self._jwt_token}",
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-UserType": "USER",
            "X-SourceID": "WEB",
        }

    def check_health(self) -> ProviderHealthStatus:
        ts = datetime.now(timezone.utc).isoformat()
        if not self.is_configured():
            return ProviderHealthStatus(
                provider=self.name,
                configured=False,
                healthy=False,
                status="unconfigured",
                latency_ms=None,
                message="ANGEL_API_KEY and ANGEL_JWT_TOKEN not configured.",
                capabilities=self.capabilities,
                checked_at=ts,
            )
        start = self._clock()
        try:
            self._request_json(
                "GET",
                f"{self.BASE_URL}/rest/secure/angelbroking/user/v1/getProfile",
                headers=self._auth_headers(),
            )
            ms = int((self._clock() - start) * 1000)
            return ProviderHealthStatus(
                provider=self.name,
                configured=True,
                healthy=True,
                status="healthy",
                latency_ms=ms,
                message="Angel One SmartAPI profile check succeeded.",
                capabilities=self.capabilities,
                checked_at=ts,
            )
        except MarketDataProviderError as exc:
            return ProviderHealthStatus(
                provider=self.name,
                configured=True,
                healthy=False,
                status="unreachable",
                latency_ms=None,
                message=str(exc),
                capabilities=self.capabilities,
                checked_at=ts,
            )

    def lookup_instrument(self, symbol: str, exchange: str) -> InstrumentMetadataRecord:
        ns, ne = normalize_exchange_symbol(symbol, exchange)
        return InstrumentMetadataRecord(
            symbol=ns,
            exchange=ne,
            name=f"{ns} ({ne})",
            provider=self.name,
            provider_symbol=f"{ns}-EQ" if ne == "NSE" else ns,
            provenance="broker_feed",
        )

    def fetch_historical_bars(
        self, request: HistoricalFetchRequest
    ) -> HistoricalFetchResult:
        headers = self._auth_headers()
        ns, ne = normalize_exchange_symbol(request.symbol, request.exchange)
        interval = self.INTERVAL_MAP.get(request.timeframe)
        if interval is None:
            raise ProviderRequestError(f"Unsupported Angel One timeframe: {request.timeframe}")
        token = (request.provider_token or "").strip()
        if not token:
            raise ProviderRequestError(
                "Angel One SmartAPI requires numeric `provider_token` (`symboltoken`)."
            )
        from_dt = (request.start_date or date(2024, 1, 1)).strftime("%Y-%m-%d 09:15")
        to_dt = (request.end_date or date.today()).strftime("%Y-%m-%d 15:30")
        payload = self._request_json(
            "POST",
            f"{self.BASE_URL}/rest/secure/angelbroking/historical/v1/getCandleData",
            headers=headers,
            json_body={
                "exchange": ne,
                "symboltoken": token,
                "interval": interval,
                "fromdate": from_dt,
                "todate": to_dt,
            },
        )
        if payload.get("status") is False:
            error_code = str(payload.get("errorcode") or "unknown")
            if error_code.upper() == "AB1021":
                raise ProviderRateLimitError(
                    "angel_one: API rate limit exceeded (AB1021).",
                    retry_after_seconds=1,
                )
            raise ProviderRequestError(
                f"angel_one: API returned error ({error_code})"
            )
        candles = payload.get("data")
        if not isinstance(candles, list):
            raise ProviderRequestError("angel_one: response missing data list")

        is_daily = request.timeframe == "1d"
        bars: list[Bar] = []
        for row in candles:
            if not isinstance(row, (list, tuple)) or len(row) < 6:
                raise ProviderRequestError("angel_one: malformed candle row")
            ts = normalize_market_timestamp(str(row[0]), is_daily=is_daily)
            bars.append(
                _build_validated_bar(
                    symbol=ns,
                    exchange=ne,
                    timeframe=request.timeframe,
                    bar_time=ts,
                    raw_open=row[1],
                    raw_high=row[2],
                    raw_low=row[3],
                    raw_close=row[4],
                    raw_volume=row[5],
                    source="angel_one",
                )
            )
        bars.sort(key=lambda b: datetime.fromisoformat(b.bar_time).astimezone(timezone.utc))
        return HistoricalFetchResult(
            provider=self.name,
            provenance="broker_feed",
            bars=bars,
            instrument_metadata=InstrumentMetadataRecord(
                symbol=ns,
                exchange=ne,
                name=f"{ns} ({ne})",
                provider=self.name,
                provider_symbol=request.provider_symbol or (f"{ns}-EQ" if ne == "NSE" else ns),
                provider_token=token,
                provenance="broker_feed",
            ),
        )


class ProviderRegistry:
    """Central registry resolving market-data providers and querying capability/health."""

    def __init__(self, providers: Sequence[BaseMarketDataProvider]) -> None:
        self._providers: dict[str, BaseMarketDataProvider] = {
            p.name: p for p in providers
        }

    def get(self, name: str) -> BaseMarketDataProvider:
        key = name.strip().lower()
        provider = self._providers.get(key)
        if provider is None:
            raise ValueError(f"Unknown market-data provider: {name!r}")
        return provider

    def names(self) -> list[str]:
        return list(self._providers.keys())

    def list_capabilities(self) -> list[ProviderCapabilities]:
        return [p.capabilities for p in self._providers.values()]

    def health_report(self) -> list[ProviderHealthStatus]:
        return [p.check_health() for p in self._providers.values()]


def build_provider_registry(settings: Settings) -> ProviderRegistry:
    """Construct the application provider registry strictly from Settings/env."""
    return ProviderRegistry(
        [
            LicensedCsvMarketDataProvider(
                allowed_base_dir=settings.resolved_historical_data_dir()
            ),
            MockMarketDataProvider(),
            KiteConnectProvider(
                api_key=settings.kite_api_key,
                access_token=settings.kite_access_token,
                timeout_seconds=settings.market_data_timeout_seconds,
            ),
            UpstoxProvider(
                access_token=settings.upstox_access_token,
                timeout_seconds=settings.market_data_timeout_seconds,
            ),
            AngelOneSmartApiProvider(
                api_key=settings.angel_api_key,
                jwt_token=settings.angel_jwt_token,
                timeout_seconds=settings.market_data_timeout_seconds,
            ),
        ]
    )


def redact_json_credentials(payload: object, secrets: Sequence[str]) -> str:
    """Helper serializing diagnostics safely without credential leakage."""
    raw = json.dumps(payload, default=str)
    for sec in secrets:
        if sec and sec in raw:
            raw = raw.replace(sec, "***")
    return raw
