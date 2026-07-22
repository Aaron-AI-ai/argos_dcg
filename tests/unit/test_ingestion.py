from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest

from argos_dcg.adapters.exchanges.upbit import UpbitAdapter
from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.application.contracts import CollectionCommand
from argos_dcg.application.ingestion import IngestionService
from argos_dcg.domain.models import DataType, ExchangeId

FIXTURE_DIR = Path(__file__).parents[1] / "fixtures" / "exchanges"


class FixedClock:
    def now(self) -> datetime:
        return datetime(2026, 1, 1, 0, 5, tzinfo=UTC)


def _fixture(name: str) -> Any:
    return json.loads((FIXTURE_DIR / name).read_text())


def _transport(request: httpx.Request) -> httpx.Response:
    fixtures = {
        "/v1/market/all": "markets.json",
        "/v1/trades/ticks": "trades.json",
        "/v1/orderbook": "orderbook.json",
        "/v1/ticker": "ticker.json",
        "/v1/candles/minutes/1": "candles.json",
    }
    return httpx.Response(200, json=_fixture(fixtures[request.url.path]))


@pytest.mark.asyncio
async def test_discovery_selects_stablecoins_and_collection_is_idempotent(
    repository: SQLiteRepository,
) -> None:
    async with httpx.AsyncClient(transport=httpx.MockTransport(_transport)) as client:
        adapter = UpbitAdapter(client=client)
        service = IngestionService({ExchangeId.UPBIT: adapter}, repository, clock=FixedClock())
        discovery = await service.discover(ExchangeId.UPBIT, correlation_id="corr:discover")
        command = CollectionCommand(
            exchange=ExchangeId.UPBIT,
            market="KRW-USDT",
            data_types=frozenset(DataType),
            correlation_id="corr:collect",
        )
        first = await service.collect_once(command)
        second = await service.collect_once(command)

    assert discovery.stablecoin_markets == ("KRW-USDT", "KRW-USDC")
    assert first.complete and second.complete
    assert sum(item.accepted for item in first.writes.values()) == 5
    assert sum(item.duplicates for item in second.writes.values()) == 5


@pytest.mark.asyncio
async def test_one_data_type_failure_is_isolated(repository: SQLiteRepository) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/v1/orderbook":
            return httpx.Response(400, json={"error": "bad market"})
        return _transport(request)

    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        service = IngestionService(
            {ExchangeId.UPBIT: UpbitAdapter(client=client)}, repository, clock=FixedClock()
        )
        result = await service.collect_once(
            CollectionCommand(
                exchange=ExchangeId.UPBIT,
                market="KRW-USDT",
                data_types=frozenset({DataType.ORDERBOOK, DataType.TICKER}),
                correlation_id="corr:isolation",
            )
        )
    assert not result.complete
    assert "ticker" in result.writes
    assert result.quality_messages == ("orderbook:permanent_provider",)
