"""Shared strict normalizer for Upbit-style public quotation REST responses."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Coroutine, Sequence
from contextlib import suppress
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from functools import wraps
from typing import Any

import httpx
from pydantic import ValidationError

from argos_dcg.domain.errors import ArgosError, ErrorCategory
from argos_dcg.domain.models import (
    Candle,
    ExchangeId,
    Market,
    OrderBookLevel,
    OrderBookSnapshot,
    ProviderBatch,
    Side,
    TickerSnapshot,
    Trade,
)
from argos_dcg.ports.exchanges import (
    CandleRequest,
    OrderBookRequest,
    TickerRequest,
    TradeRequest,
)

SUPPORTED_MINUTE_UNITS = {1, 3, 5, 10, 15, 30, 60, 240}


def typed_provider_response[**P, R](
    function: Callable[P, Coroutine[Any, Any, R]],
) -> Callable[P, Coroutine[Any, Any, R]]:
    @wraps(function)
    async def wrapped(*args: P.args, **kwargs: P.kwargs) -> R:
        try:
            return await function(*args, **kwargs)
        except ArgosError:
            raise
        except (ValidationError, KeyError, TypeError, ValueError) as error:
            raise ArgosError(
                ErrorCategory.INVALID_RESPONSE, "exchange response failed schema validation"
            ) from error

    return wrapped


def _decimal(value: Any, *, field: str, positive: bool = False, signed: bool = False) -> Decimal:
    try:
        result = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as error:
        raise ArgosError(
            ErrorCategory.INVALID_RESPONSE, f"provider field {field} is not decimal"
        ) from error
    if (
        not result.is_finite()
        or (positive and result <= 0)
        or (not positive and not signed and result < 0)
    ):
        raise ArgosError(ErrorCategory.INVALID_RESPONSE, f"provider field {field} is out of bounds")
    return result


def _timestamp_ms(value: Any) -> datetime:
    try:
        milliseconds = int(value)
    except (TypeError, ValueError) as error:
        raise ArgosError(ErrorCategory.INVALID_RESPONSE, "provider timestamp is invalid") from error
    if milliseconds <= 0:
        raise ArgosError(ErrorCategory.INVALID_RESPONSE, "provider timestamp is invalid")
    return datetime.fromtimestamp(milliseconds / 1000, tz=UTC)


def _utc_text(value: Any) -> datetime:
    if not isinstance(value, str) or len(value) > 40:
        raise ArgosError(ErrorCategory.INVALID_RESPONSE, "provider UTC timestamp is invalid")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as error:
        raise ArgosError(
            ErrorCategory.INVALID_RESPONSE, "provider UTC timestamp is invalid"
        ) from error
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=UTC)
    return parsed.astimezone(UTC)


def _object(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict) or len(value) > 100:
        raise ArgosError(ErrorCategory.INVALID_RESPONSE, "provider item must be a bounded object")
    return value


def _array(value: Any, *, maximum: int = 1000) -> list[Any]:
    if not isinstance(value, list) or len(value) > maximum:
        raise ArgosError(ErrorCategory.INVALID_RESPONSE, "provider result must be a bounded array")
    return value


class QuotationV1Adapter:
    """Only public GET quotation endpoints are implemented by this adapter."""

    def __init__(
        self,
        *,
        exchange: ExchangeId,
        base_url: str,
        client: httpx.AsyncClient | None = None,
        timeout_seconds: float = 10.0,
        maximum_response_bytes: int = 5_000_000,
    ) -> None:
        if not base_url.startswith("https://"):
            raise ValueError("exchange base URL must use HTTPS")
        if not 0 < timeout_seconds <= 60 or not 1024 <= maximum_response_bytes <= 10_000_000:
            raise ValueError("exchange HTTP bounds are invalid")
        self._exchange = exchange
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.maximum_response_bytes = maximum_response_bytes
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=False,
            headers={"Accept": "application/json", "User-Agent": "argos-dcg/0.1"},
        )
        self._owns_client = client is None

    @property
    def exchange(self) -> ExchangeId:
        return self._exchange

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def _get_json(self, path: str, params: dict[str, Any]) -> Any:
        if not path.startswith("/v1/") or ".." in path:
            raise ValueError("exchange path is outside the public v1 allowlist")
        try:
            response = await self._client.get(
                f"{self.base_url}{path}", params=params, timeout=self.timeout_seconds
            )
        except httpx.TimeoutException as error:
            raise ArgosError(
                ErrorCategory.TIMEOUT, "exchange request timed out", retryable=True
            ) from error
        except httpx.TransportError as error:
            raise ArgosError(
                ErrorCategory.TRANSIENT_PROVIDER,
                "exchange transport failed",
                retryable=True,
            ) from error
        if len(response.content) > self.maximum_response_bytes:
            raise ArgosError(ErrorCategory.INVALID_RESPONSE, "exchange response is too large")
        if response.status_code == 429:
            retry_after: float | None = None
            with suppress(ValueError):
                retry_after = float(response.headers.get("Retry-After", ""))
            raise ArgosError(
                ErrorCategory.RATE_LIMITED,
                "exchange rate limit reached",
                retryable=True,
                retry_after_seconds=retry_after,
            )
        if 500 <= response.status_code < 600:
            raise ArgosError(
                ErrorCategory.TRANSIENT_PROVIDER,
                "exchange service is unavailable",
                retryable=True,
            )
        if response.status_code >= 400:
            raise ArgosError(ErrorCategory.PERMANENT_PROVIDER, "exchange request was rejected")
        try:
            return response.json()
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ArgosError(
                ErrorCategory.INVALID_RESPONSE, "exchange returned invalid JSON"
            ) from error

    @typed_provider_response
    async def list_markets(self) -> Sequence[Market]:
        payload = _array(await self._get_json("/v1/market/all", self._market_parameters()))
        discovered_at = datetime.now(UTC)
        markets: list[Market] = []
        for raw in payload:
            item = _object(raw)
            symbol = str(item.get("market", "")).upper()
            parts = symbol.split("-")
            if len(parts) != 2:
                raise ArgosError(
                    ErrorCategory.INVALID_RESPONSE, "exchange market symbol is invalid"
                )
            markets.append(
                Market(
                    exchange=self.exchange,
                    symbol=symbol,
                    quote_asset=parts[0],
                    base_asset=parts[1],
                    active=True,
                    discovered_at=discovered_at,
                    provider_metadata={
                        key: str(item[key])[:200]
                        for key in ("korean_name", "english_name", "market_warning")
                        if item.get(key) is not None
                    },
                )
            )
        return tuple(markets)

    def _market_parameters(self) -> dict[str, Any]:
        return {"is_details": "false"}

    @typed_provider_response
    async def fetch_trades(self, request: TradeRequest) -> ProviderBatch:
        params: dict[str, Any] = {"market": request.market, "count": request.count}
        if request.cursor:
            params["cursor"] = request.cursor
        payload = _array(await self._get_json("/v1/trades/ticks", params), maximum=500)
        trades: list[Trade] = []
        for raw in payload:
            item = _object(raw)
            occurred_at = _timestamp_ms(item.get("timestamp"))
            provider_id = str(item.get("sequential_id", ""))
            if not provider_id:
                provider_id = hashlib.sha256(
                    json.dumps(item, sort_keys=True, default=str).encode()
                ).hexdigest()[:32]
            side = {"BID": Side.BUY, "ASK": Side.SELL}.get(
                str(item.get("ask_bid", "")).upper(), Side.UNKNOWN
            )
            trades.append(
                Trade(
                    trade_key=f"{self.exchange.value}:{request.market}:{provider_id}",
                    exchange=self.exchange,
                    market=request.market,
                    provider_trade_id=provider_id,
                    occurred_at=occurred_at,
                    price=_decimal(item.get("trade_price"), field="trade_price", positive=True),
                    quantity=_decimal(
                        item.get("trade_volume"), field="trade_volume", positive=True
                    ),
                    side=side,
                    source_precision="millisecond",
                )
            )
        cursor = str(payload[-1].get("sequential_id")) if payload else None
        return ProviderBatch(
            items=tuple(sorted(trades, key=lambda value: value.occurred_at)),
            complete=True,
            provider=self.exchange.value,
            next_cursor=cursor,
        )

    @typed_provider_response
    async def fetch_orderbooks(self, request: OrderBookRequest) -> ProviderBatch:
        payload = _array(
            await self._get_json("/v1/orderbook", {"markets": request.market}), maximum=10
        )
        snapshots: list[OrderBookSnapshot] = []
        for raw in payload:
            item = _object(raw)
            raw_levels = _array(item.get("orderbook_units"), maximum=30)[: request.depth]
            levels = tuple(
                OrderBookLevel(
                    ask_price=_decimal(
                        _object(level).get("ask_price"), field="ask_price", positive=True
                    ),
                    ask_quantity=_decimal(_object(level).get("ask_size"), field="ask_size"),
                    bid_price=_decimal(
                        _object(level).get("bid_price"), field="bid_price", positive=True
                    ),
                    bid_quantity=_decimal(_object(level).get("bid_size"), field="bid_size"),
                )
                for level in raw_levels
            )
            snapshots.append(
                OrderBookSnapshot(
                    exchange=self.exchange,
                    market=request.market,
                    captured_at=_timestamp_ms(item.get("timestamp")),
                    levels=levels,
                    total_ask=_decimal(item["total_ask_size"], field="total_ask_size")
                    if item.get("total_ask_size") is not None
                    else None,
                    total_bid=_decimal(item["total_bid_size"], field="total_bid_size")
                    if item.get("total_bid_size") is not None
                    else None,
                )
            )
        return ProviderBatch(items=tuple(snapshots), complete=True, provider=self.exchange.value)

    @typed_provider_response
    async def fetch_tickers(self, request: TickerRequest) -> ProviderBatch:
        payload = _array(
            await self._get_json("/v1/ticker", {"markets": request.market}), maximum=10
        )
        tickers = tuple(
            TickerSnapshot(
                exchange=self.exchange,
                market=request.market,
                captured_at=_timestamp_ms(item.get("timestamp")),
                last_price=_decimal(item.get("trade_price"), field="trade_price", positive=True),
                accumulated_volume=_decimal(
                    item.get("acc_trade_volume_24h"), field="acc_trade_volume_24h"
                )
                if item.get("acc_trade_volume_24h") is not None
                else None,
                change_rate=_decimal(
                    item.get("signed_change_rate"), field="signed_change_rate", signed=True
                )
                if item.get("signed_change_rate") is not None
                else None,
            )
            for raw in payload
            for item in (_object(raw),)
        )
        return ProviderBatch(items=tickers, complete=True, provider=self.exchange.value)

    @typed_provider_response
    async def fetch_candles(self, request: CandleRequest) -> ProviderBatch:
        if request.interval_seconds % 60:
            raise ValueError("only minute candles are supported")
        unit = request.interval_seconds // 60
        if unit not in SUPPORTED_MINUTE_UNITS:
            raise ValueError("unsupported minute candle unit")
        params: dict[str, Any] = {"market": request.market, "count": min(request.count, 200)}
        if request.to:
            params["to"] = request.to.isoformat()
        payload = _array(await self._get_json(f"/v1/candles/minutes/{unit}", params), maximum=200)
        candles = tuple(
            Candle(
                exchange=self.exchange,
                market=request.market,
                interval_seconds=request.interval_seconds,
                opened_at=_utc_text(item.get("candle_date_time_utc")),
                open=_decimal(item.get("opening_price"), field="opening_price", positive=True),
                high=_decimal(item.get("high_price"), field="high_price", positive=True),
                low=_decimal(item.get("low_price"), field="low_price", positive=True),
                close=_decimal(item.get("trade_price"), field="trade_price", positive=True),
                volume=_decimal(item.get("candle_acc_trade_volume"), field="candle_volume"),
            )
            for raw in payload
            for item in (_object(raw),)
        )
        return ProviderBatch(
            items=tuple(sorted(candles, key=lambda value: value.opened_at)),
            complete=len(payload) <= request.count,
            provider=self.exchange.value,
        )
