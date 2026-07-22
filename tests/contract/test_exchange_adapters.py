from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from argos_dcg.adapters.exchanges.bithumb import BithumbAdapter
from argos_dcg.adapters.exchanges.upbit import UpbitAdapter
from argos_dcg.domain.errors import ArgosError, ErrorCategory
from argos_dcg.domain.models import ExchangeId, Side
from argos_dcg.ports.exchanges import (
    CandleRequest,
    NoticeQuery,
    OrderBookRequest,
    TickerRequest,
    TradeRequest,
)

FIXTURE_DIR = Path(__file__).parents[1] / "fixtures" / "exchanges"


def _fixture(name: str) -> Any:
    return json.loads((FIXTURE_DIR / name).read_text())


def _market_transport(request: httpx.Request) -> httpx.Response:
    assert "authorization" not in request.headers
    fixtures = {
        "/v1/market/all": "markets.json",
        "/v1/trades/ticks": "trades.json",
        "/v1/orderbook": "orderbook.json",
        "/v1/ticker": "ticker.json",
        "/v1/candles/minutes/1": "candles.json",
        "/v1/notices": "bithumb_notices.json",
    }
    name = fixtures.get(request.url.path)
    if name is None:
        return httpx.Response(404, json={"error": "not found"})
    return httpx.Response(200, json=_fixture(name))


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("adapter_type", "exchange"),
    ((UpbitAdapter, ExchangeId.UPBIT), (BithumbAdapter, ExchangeId.BITHUMB)),
)
async def test_public_market_contracts(
    adapter_type: type[UpbitAdapter] | type[BithumbAdapter], exchange: ExchangeId
) -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(_market_transport)) as client:
        adapter = adapter_type(client=client)
        markets = await adapter.list_markets()
        trades = await adapter.fetch_trades(TradeRequest(market="KRW-USDT", count=2))
        orderbooks = await adapter.fetch_orderbooks(OrderBookRequest(market="KRW-USDT", depth=2))
        tickers = await adapter.fetch_tickers(TickerRequest(market="KRW-USDT"))
        candles = await adapter.fetch_candles(
            CandleRequest(market="KRW-USDT", interval_seconds=60, count=1)
        )

    assert len(markets) == 2 and all(item.exchange is exchange for item in markets)
    assert len(trades.items) == 2 and trades.items[-1].side is Side.BUY
    assert len(orderbooks.items[0].levels) == 2
    assert tickers.items[0].change_rate < 0
    assert candles.items[0].market == "KRW-USDT"


@pytest.mark.asyncio
async def test_bithumb_official_notice_contract() -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(_market_transport)) as client:
        adapter = BithumbAdapter(client=client)
        evidence = await adapter.search_notices(
            NoticeQuery(
                market="KRW-USDT",
                start=datetime(2025, 12, 31, tzinfo=UTC),
                end=datetime(2026, 1, 2, tzinfo=UTC),
                terms=("USDT",),
            )
        )
    assert len(evidence) == 1
    assert evidence[0].source_name == "Bithumb"


@pytest.mark.asyncio
async def test_rate_limit_becomes_typed_retryable_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(429, headers={"Retry-After": "2"}, json={"error": "rate"})

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = UpbitAdapter(client=client)
        with pytest.raises(ArgosError) as captured:
            await adapter.list_markets()
    assert captured.value.category is ErrorCategory.RATE_LIMITED
    assert captured.value.retryable
    assert captured.value.retry_after_seconds == 2


@pytest.mark.asyncio
async def test_invalid_schema_becomes_typed_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[{"market": "invalid"}])

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        adapter = UpbitAdapter(client=client)
        with pytest.raises(ArgosError) as captured:
            await adapter.list_markets()
    assert captured.value.category is ErrorCategory.INVALID_RESPONSE


def test_gateway_exposes_no_private_or_trading_methods() -> None:
    names = {name.casefold() for name in dir(UpbitAdapter)} | {
        name.casefold() for name in dir(BithumbAdapter)
    }
    forbidden = {"create_order", "cancel_order", "balances", "withdraw", "deposit", "accounts"}
    assert names.isdisjoint(forbidden)
