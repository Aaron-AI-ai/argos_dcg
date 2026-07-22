"""Public, read-only exchange gateway contracts."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from typing import Protocol

from pydantic import Field

from argos_dcg.domain.models import (
    Candle,
    EvidenceCandidate,
    ExchangeId,
    Market,
    OrderBookSnapshot,
    ProviderBatch,
    StrictFrozenModel,
    TickerSnapshot,
    Trade,
)
from argos_dcg.domain.validation import AwareDateTime, MarketSymbol


class MarketRequest(StrictFrozenModel):
    market: MarketSymbol


class TradeRequest(MarketRequest):
    count: int = Field(default=100, ge=1, le=500)
    cursor: str | None = Field(default=None, max_length=200)


class OrderBookRequest(MarketRequest):
    depth: int = Field(default=15, ge=1, le=30)


class TickerRequest(MarketRequest):
    pass


class CandleRequest(MarketRequest):
    interval_seconds: int = Field(default=60, ge=60, le=86400)
    count: int = Field(default=200, ge=1, le=500)
    to: AwareDateTime | None = None


class NoticeQuery(StrictFrozenModel):
    market: MarketSymbol
    start: AwareDateTime
    end: AwareDateTime
    terms: tuple[str, ...] = Field(default_factory=tuple, max_length=10)


class ExchangeGateway(Protocol):
    @property
    def exchange(self) -> ExchangeId: ...

    async def list_markets(self) -> Sequence[Market]: ...

    async def fetch_trades(self, request: TradeRequest) -> ProviderBatch: ...

    async def fetch_orderbooks(self, request: OrderBookRequest) -> ProviderBatch: ...

    async def fetch_tickers(self, request: TickerRequest) -> ProviderBatch: ...

    async def fetch_candles(self, request: CandleRequest) -> ProviderBatch: ...

    async def search_notices(self, query: NoticeQuery) -> Sequence[EvidenceCandidate]: ...


MarketData = Trade | OrderBookSnapshot | TickerSnapshot | Candle


def ensure_chronological(items: Sequence[MarketData]) -> tuple[MarketData, ...]:
    def timestamp(item: MarketData) -> datetime:
        if isinstance(item, Trade):
            return item.occurred_at
        if isinstance(item, Candle):
            return item.opened_at
        return item.captured_at

    return tuple(sorted(items, key=timestamp))
