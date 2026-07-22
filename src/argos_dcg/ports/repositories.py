"""Persistence contracts owned by the application."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from argos_dcg.domain.models import (
    AnalysisReport,
    AnomalyEvent,
    AuditEvent,
    Candle,
    CollectionStatus,
    ConfigurationSnapshot,
    DataQualityEvent,
    Evidence,
    ExchangeId,
    FeatureVector,
    Job,
    JobKind,
    JobStatus,
    Judgement,
    Market,
    MarketWindow,
    OrderBookSnapshot,
    ProviderAttempt,
    TickerSnapshot,
    Trade,
    WriteSummary,
)


class Repository(Protocol):
    def initialize(self) -> None: ...

    def schema_version(self) -> int: ...

    def upsert_markets(self, markets: Sequence[Market]) -> WriteSummary: ...

    def list_markets(self, *, active_only: bool = True) -> tuple[Market, ...]: ...

    def add_trades(self, trades: Sequence[Trade]) -> WriteSummary: ...

    def add_orderbooks(self, snapshots: Sequence[OrderBookSnapshot]) -> WriteSummary: ...

    def add_tickers(self, snapshots: Sequence[TickerSnapshot]) -> WriteSummary: ...

    def upsert_candles(self, candles: Sequence[Candle]) -> WriteSummary: ...

    def add_quality_events(self, events: Sequence[DataQualityEvent]) -> WriteSummary: ...

    def load_window(
        self,
        exchange: ExchangeId,
        market: str,
        baseline_start: datetime,
        current_end: datetime,
        *,
        current_window_minutes: int = 5,
    ) -> MarketWindow: ...

    def save_feature_vector(self, vector: FeatureVector) -> None: ...

    def get_feature_vector(self, feature_vector_id: str) -> FeatureVector | None: ...

    def save_event(self, event: AnomalyEvent) -> None: ...

    def update_event_status(self, event_id: str, status: str) -> None: ...

    def get_event(self, event_id: str) -> AnomalyEvent | None: ...

    def list_events(self, *, limit: int = 100) -> tuple[AnomalyEvent, ...]: ...

    def add_judgement(self, judgement: Judgement) -> None: ...

    def list_judgements(self, event_id: str) -> tuple[Judgement, ...]: ...

    def add_evidence(self, evidence: Sequence[Evidence]) -> WriteSummary: ...

    def list_evidence(self, event_id: str) -> tuple[Evidence, ...]: ...

    def add_report(self, report: AnalysisReport) -> None: ...

    def next_report_version(self, event_id: str) -> int: ...

    def get_report(self, version_id: str) -> AnalysisReport | None: ...

    def list_reports(
        self, *, event_id: str | None = None, limit: int = 100
    ) -> tuple[AnalysisReport, ...]: ...

    def dashboard_tickers(
        self,
        *,
        exchanges: Sequence[ExchangeId],
        markets: Sequence[str],
        start: datetime,
        end: datetime,
        limit: int,
    ) -> tuple[TickerSnapshot, ...]: ...

    def dashboard_orderbooks(
        self,
        *,
        exchanges: Sequence[ExchangeId],
        markets: Sequence[str],
        start: datetime,
        end: datetime,
        limit: int,
    ) -> tuple[OrderBookSnapshot, ...]: ...

    def list_quality_events(
        self,
        *,
        exchange: ExchangeId,
        market: str,
        start: datetime,
        end: datetime,
        limit: int = 100,
    ) -> tuple[DataQualityEvent, ...]: ...

    def enqueue_job(
        self,
        *,
        kind: JobKind,
        command: dict[str, Any],
        idempotency_key: str,
        correlation_id: str,
        maximum_attempts: int,
        now: datetime,
    ) -> Job: ...

    def claim_job(self, *, worker_id: str, now: datetime, lease_until: datetime) -> Job | None: ...

    def heartbeat_job(
        self, *, job_id: str, worker_id: str, now: datetime, lease_until: datetime
    ) -> None: ...

    def finish_job(
        self,
        *,
        job_id: str,
        worker_id: str,
        status: JobStatus,
        result: dict[str, Any],
        now: datetime,
        next_attempt_at: datetime | None = None,
    ) -> None: ...

    def recover_expired_jobs(self, *, now: datetime) -> int: ...

    def save_provider_attempt(self, attempt: ProviderAttempt) -> None: ...

    def list_provider_attempts(self, *, limit: int = 200) -> tuple[ProviderAttempt, ...]: ...

    def record_collection_result(
        self,
        *,
        exchange: ExchangeId,
        market: str,
        succeeded: bool,
        error_category: str | None,
        attempted_at: datetime,
        next_run_at: datetime,
    ) -> CollectionStatus: ...

    def list_collection_statuses(self, *, limit: int = 100) -> tuple[CollectionStatus, ...]: ...

    def set_worker_heartbeat(self, worker_id: str, now: datetime) -> None: ...

    def get_worker_heartbeat(self) -> tuple[str, datetime] | None: ...

    def append_audit(
        self,
        *,
        actor: str,
        action: str,
        resource: str,
        result: str,
        correlation_id: str,
        occurred_at: datetime,
        before_hash: str | None = None,
        after_hash: str | None = None,
        detail: dict[str, Any] | None = None,
    ) -> AuditEvent: ...

    def verify_audit(self) -> tuple[bool, str | None]: ...

    def get_configuration(self) -> ConfigurationSnapshot | None: ...

    def save_configuration(
        self,
        *,
        expected_version: int,
        values: dict[str, Any],
        actor: str,
        correlation_id: str,
        now: datetime,
    ) -> ConfigurationSnapshot: ...

    def prune_raw(self, *, cutoff: datetime) -> dict[str, int]: ...

    def backup(self, target: Path) -> Path: ...

    def health_probe(self) -> dict[str, Any]: ...
