"""Public market discovery, collection and retention orchestration."""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Mapping
from typing import Any

from pydantic import Field

from argos_dcg.application.contracts import Clock, CollectionCommand, RetentionCommand, SystemClock
from argos_dcg.application.resilience import RetryPolicy, retry_async
from argos_dcg.domain.errors import ArgosError
from argos_dcg.domain.models import (
    AuditResult,
    Candle,
    DataQualityEvent,
    DataType,
    ExchangeId,
    OrderBookSnapshot,
    StrictFrozenModel,
    TickerSnapshot,
    Trade,
    WriteSummary,
)
from argos_dcg.ports.exchanges import (
    CandleRequest,
    ExchangeGateway,
    OrderBookRequest,
    TickerRequest,
    TradeRequest,
)
from argos_dcg.ports.repositories import Repository


class DiscoveryResult(StrictFrozenModel):
    exchange: ExchangeId
    discovered: int = Field(ge=0)
    stablecoin_markets: tuple[str, ...]
    writes: WriteSummary


class CollectionResult(StrictFrozenModel):
    exchange: ExchangeId
    market: str
    writes: dict[str, WriteSummary]
    complete: bool
    quality_messages: tuple[str, ...] = Field(default_factory=tuple, max_length=20)


class RetentionResult(StrictFrozenModel):
    deleted: dict[str, int]


class IngestionService:
    def __init__(
        self,
        gateways: Mapping[ExchangeId, ExchangeGateway],
        repository: Repository,
        *,
        stablecoins: tuple[str, ...] = ("USDT", "USDC"),
        clock: Clock | None = None,
        retry_policy: RetryPolicy | None = None,
    ) -> None:
        self.gateways = dict(gateways)
        self.repository = repository
        self.stablecoins = frozenset(stablecoins)
        self.clock = clock or SystemClock()
        self.retry_policy = retry_policy or RetryPolicy()

    def _gateway(self, exchange: ExchangeId) -> ExchangeGateway:
        if exchange not in self.gateways:
            raise ValueError(f"exchange {exchange.value} is not configured")
        return self.gateways[exchange]

    async def discover(self, exchange: ExchangeId, *, correlation_id: str) -> DiscoveryResult:
        markets = tuple(await self._gateway(exchange).list_markets())
        writes = self.repository.upsert_markets(markets)
        stablecoin_markets = tuple(
            item.symbol
            for item in markets
            if item.active and item.quote_asset == "KRW" and item.base_asset in self.stablecoins
        )
        self.repository.append_audit(
            actor="worker",
            action="market.discovery",
            resource=exchange.value,
            result=AuditResult.SUCCEEDED.value,
            correlation_id=correlation_id,
            occurred_at=self.clock.now(),
            detail={"discovered": len(markets), "stablecoin_markets": len(stablecoin_markets)},
        )
        return DiscoveryResult(
            exchange=exchange,
            discovered=len(markets),
            stablecoin_markets=stablecoin_markets,
            writes=writes,
        )

    async def collect_once(self, command: CollectionCommand) -> CollectionResult:
        gateway = self._gateway(command.exchange)
        writes: dict[str, WriteSummary] = {}
        quality: list[str] = []
        operations: tuple[tuple[DataType, Any], ...] = (
            (DataType.TRADE, lambda: gateway.fetch_trades(TradeRequest(market=command.market))),
            (
                DataType.ORDERBOOK,
                lambda: gateway.fetch_orderbooks(OrderBookRequest(market=command.market)),
            ),
            (DataType.TICKER, lambda: gateway.fetch_tickers(TickerRequest(market=command.market))),
            (
                DataType.CANDLE,
                lambda: gateway.fetch_candles(
                    CandleRequest(market=command.market, interval_seconds=60, count=200)
                ),
            ),
        )
        for data_type, operation in operations:
            if data_type not in command.data_types:
                continue
            try:
                batch = await retry_async(operation, policy=self.retry_policy)
                if data_type is DataType.TRADE:
                    summary = self.repository.add_trades(
                        tuple(item for item in batch.items if isinstance(item, Trade))
                    )
                elif data_type is DataType.ORDERBOOK:
                    summary = self.repository.add_orderbooks(
                        tuple(item for item in batch.items if isinstance(item, OrderBookSnapshot))
                    )
                elif data_type is DataType.TICKER:
                    summary = self.repository.add_tickers(
                        tuple(item for item in batch.items if isinstance(item, TickerSnapshot))
                    )
                else:
                    summary = self.repository.upsert_candles(
                        tuple(item for item in batch.items if isinstance(item, Candle))
                    )
                writes[data_type.value] = summary
                quality.extend(batch.quality_messages)
            except ArgosError as error:
                quality.append(f"{data_type.value}:{error.category.value}")
                digest = hashlib.sha256(
                    f"{command.exchange.value}|{command.market}|{data_type.value}|{error.category.value}".encode()
                ).hexdigest()
                self.repository.add_quality_events(
                    (
                        DataQualityEvent(
                            quality_event_id=f"quality:{uuid.uuid4().hex}",
                            exchange=command.exchange,
                            market=command.market,
                            data_type=data_type,
                            occurred_at=self.clock.now(),
                            reason=error.category.value,
                            record_hash=digest,
                            correlation_id=command.correlation_id,
                        ),
                    )
                )
        complete = len(writes) == len(command.data_types) and not quality
        totals = {
            "accepted": sum(item.accepted for item in writes.values()),
            "duplicates": sum(item.duplicates for item in writes.values()),
            "quality_count": len(quality),
        }
        self.repository.append_audit(
            actor="worker",
            action="market.collect",
            resource=f"{command.exchange.value}:{command.market}",
            result=(AuditResult.SUCCEEDED if complete else AuditResult.FAILED).value,
            correlation_id=command.correlation_id,
            occurred_at=self.clock.now(),
            detail=totals,
        )
        return CollectionResult(
            exchange=command.exchange,
            market=command.market,
            writes=writes,
            complete=complete,
            quality_messages=tuple(quality),
        )

    def prune(self, command: RetentionCommand) -> RetentionResult:
        deleted = self.repository.prune_raw(cutoff=command.cutoff)
        self.repository.append_audit(
            actor="worker",
            action="retention.prune",
            resource="raw_market_data",
            result=AuditResult.SUCCEEDED.value,
            correlation_id=command.correlation_id,
            occurred_at=self.clock.now(),
            detail={"cutoff": command.cutoff.isoformat(), "deleted": deleted},
        )
        return RetentionResult(deleted=deleted)
