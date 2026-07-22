"""Typed application commands, queries and immutable view models."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, Protocol

from pydantic import Field, model_validator

from argos_dcg.domain.models import (
    AnalysisStatus,
    DataType,
    ExchangeId,
    JobKind,
    JobStatus,
    ProviderId,
    StrictFrozenModel,
)
from argos_dcg.domain.validation import AwareDateTime, Decimal01, Identifier, MarketSymbol


class Clock(Protocol):
    def now(self) -> datetime: ...


class SystemClock:
    def now(self) -> datetime:
        return datetime.now(UTC)


class CollectionCommand(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    data_types: frozenset[DataType] = Field(
        default_factory=lambda: frozenset(DataType), min_length=1, max_length=4
    )
    correlation_id: Identifier


class ScanCommand(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    evaluation_at: AwareDateTime
    correlation_id: Identifier


class AnalyzeCommand(StrictFrozenModel):
    event_id: Identifier
    correlation_id: Identifier
    actor: str = Field(default="worker", min_length=1, max_length=200)
    job_id: Identifier | None = None


class ReanalysisCommand(StrictFrozenModel):
    event_id: Identifier
    provider: ProviderId | None = None
    model: str | None = Field(default=None, max_length=200)
    reason: str = Field(default="", max_length=500)
    idempotency_key: str = Field(min_length=8, max_length=200, pattern=r"^[A-Za-z0-9_.:-]+$")
    correlation_id: Identifier


class RetentionCommand(StrictFrozenModel):
    cutoff: AwareDateTime
    correlation_id: Identifier


class DashboardQuery(StrictFrozenModel):
    exchanges: tuple[ExchangeId, ...] = Field(min_length=1, max_length=2)
    markets: tuple[MarketSymbol, ...] = Field(min_length=1, max_length=20)
    start: AwareDateTime
    end: AwareDateTime
    limit: int = Field(default=5000, ge=1, le=10000)

    @model_validator(mode="after")
    def bounded_range(self) -> DashboardQuery:
        if self.start >= self.end:
            raise ValueError("dashboard interval must be ordered")
        if (self.end - self.start).days > 90:
            raise ValueError("dashboard interval cannot exceed 90 days")
        return self


class ConfigurationUpdate(StrictFrozenModel):
    expected_version: int = Field(ge=0)
    public_values: dict[str, Any] = Field(max_length=100)
    correlation_id: Identifier


class ProviderChoice(StrictFrozenModel):
    provider: ProviderId
    model: str = Field(min_length=1, max_length=200)


class ProviderStatusView(StrictFrozenModel):
    provider: str
    model: str
    base_url: str
    configured: bool
    state: str
    last_success_at: AwareDateTime | None = None
    error_category: str | None = None


class JobHandle(StrictFrozenModel):
    job_id: Identifier
    kind: JobKind
    status: JobStatus
    idempotency_key: str


class HealthSnapshot(StrictFrozenModel):
    live: bool
    ready: bool
    schema_version: int
    environment: str
    worker_heartbeat_at: AwareDateTime | None = None
    provider_states: tuple[ProviderStatusView, ...] = ()
    reasons: tuple[str, ...] = ()


class EventSummaryView(StrictFrozenModel):
    event_id: Identifier
    exchange: ExchangeId
    market: MarketSymbol
    evaluated_at: AwareDateTime
    score: Decimal01
    status: AnalysisStatus
    report_count: int = Field(ge=0)


class DashboardView(StrictFrozenModel):
    rows: tuple[dict[str, Any], ...]
    orderbook_rows: tuple[dict[str, Any], ...] = ()
    events: tuple[EventSummaryView, ...]
    freshness: str
    partial: bool
