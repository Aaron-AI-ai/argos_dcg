"""Immutable domain entities shared by all Argos DCG modules."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

from argos_dcg.domain.validation import (
    AwareDateTime,
    Decimal01,
    FiniteDecimal,
    Identifier,
    MarketSymbol,
    NonNegativeDecimal,
    PositiveDecimal,
)


class StrictFrozenModel(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        frozen=True,
        str_strip_whitespace=True,
        validate_default=True,
    )


class ExchangeId(StrEnum):
    UPBIT = "upbit"
    BITHUMB = "bithumb"


class ProviderId(StrEnum):
    OPENAI = "openai"
    OPENROUTER = "openrouter"
    OLLAMA = "ollama"
    VLLM = "vllm"
    ANTHROPIC = "anthropic"
    XAI = "xai"
    GEMINI = "gemini"


class Side(StrEnum):
    BUY = "buy"
    SELL = "sell"
    UNKNOWN = "unknown"


class DataType(StrEnum):
    TRADE = "trade"
    ORDERBOOK = "orderbook"
    TICKER = "ticker"
    CANDLE = "candle"


class QualityFlag(StrEnum):
    UNKNOWN_SIDE = "unknown_side"
    STALE = "stale"
    FUTURE_TIMESTAMP = "future_timestamp"
    CONSTANT_BASELINE = "constant_baseline"
    ZERO_BASELINE = "zero_baseline"
    INSUFFICIENT_OBSERVATIONS = "insufficient_observations"
    PARTIAL = "partial"
    CROSSED_ORDERBOOK = "crossed_orderbook"


class Market(StrictFrozenModel):
    exchange: ExchangeId
    symbol: MarketSymbol
    quote_asset: str = Field(pattern=r"^[A-Z0-9]{2,12}$")
    base_asset: str = Field(pattern=r"^[A-Z0-9]{2,12}$")
    active: bool = True
    discovered_at: AwareDateTime
    provider_metadata: dict[str, str] = Field(default_factory=dict, max_length=20)

    @model_validator(mode="after")
    def symbol_matches_assets(self) -> Self:
        if self.symbol != f"{self.quote_asset}-{self.base_asset}":
            raise ValueError("symbol must match quote and base assets")
        return self


class Trade(StrictFrozenModel):
    trade_key: Identifier
    exchange: ExchangeId
    market: MarketSymbol
    provider_trade_id: str | None = Field(default=None, max_length=128)
    occurred_at: AwareDateTime
    price: PositiveDecimal
    quantity: PositiveDecimal
    side: Side = Side.UNKNOWN
    source_precision: str = Field(default="millisecond", max_length=32)


class OrderBookLevel(StrictFrozenModel):
    ask_price: PositiveDecimal
    ask_quantity: NonNegativeDecimal
    bid_price: PositiveDecimal
    bid_quantity: NonNegativeDecimal


class OrderBookSnapshot(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    captured_at: AwareDateTime
    levels: tuple[OrderBookLevel, ...] = Field(min_length=1, max_length=30)
    total_ask: NonNegativeDecimal | None = None
    total_bid: NonNegativeDecimal | None = None
    quality_flags: frozenset[QualityFlag] = Field(default_factory=frozenset, max_length=20)

    @model_validator(mode="after")
    def coherent_book(self) -> Self:
        asks = [level.ask_price for level in self.levels]
        bids = [level.bid_price for level in self.levels]
        if asks != sorted(asks):
            raise ValueError("asks must be sorted ascending")
        if bids != sorted(bids, reverse=True):
            raise ValueError("bids must be sorted descending")
        if asks[0] < bids[0]:
            raise ValueError("crossed orderbook is invalid")
        return self


class TickerSnapshot(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    captured_at: AwareDateTime
    last_price: PositiveDecimal
    accumulated_volume: NonNegativeDecimal | None = None
    change_rate: FiniteDecimal | None = None
    quality_flags: frozenset[QualityFlag] = Field(default_factory=frozenset, max_length=20)


class Candle(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    interval_seconds: int = Field(ge=1, le=86400)
    opened_at: AwareDateTime
    open: PositiveDecimal
    high: PositiveDecimal
    low: PositiveDecimal
    close: PositiveDecimal
    volume: NonNegativeDecimal

    @model_validator(mode="after")
    def coherent_prices(self) -> Self:
        prices = (self.open, self.close)
        if self.high < max(prices) or self.low > min(prices) or self.high < self.low:
            raise ValueError("candle OHLC values are inconsistent")
        return self


class TimeInterval(StrictFrozenModel):
    start: AwareDateTime
    end: AwareDateTime

    @model_validator(mode="after")
    def ordered(self) -> Self:
        if self.start >= self.end:
            raise ValueError("interval start must precede end")
        return self


class MarketWindow(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    evaluation_at: AwareDateTime
    current: TimeInterval
    baseline: TimeInterval
    trades: tuple[Trade, ...] = Field(default_factory=tuple, max_length=10000)
    tickers: tuple[TickerSnapshot, ...] = Field(default_factory=tuple, max_length=10000)
    orderbooks: tuple[OrderBookSnapshot, ...] = Field(default_factory=tuple, max_length=2000)
    candles: tuple[Candle, ...] = Field(default_factory=tuple, max_length=2000)
    quality_flags: frozenset[QualityFlag] = Field(default_factory=frozenset, max_length=20)

    @model_validator(mode="after")
    def windows_and_scope_are_valid(self) -> Self:
        if self.baseline.end > self.current.start:
            raise ValueError("baseline and current intervals must not overlap")
        if self.current.end > self.evaluation_at:
            raise ValueError("current interval cannot end after evaluation time")
        observations: tuple[Any, ...] = (
            *self.trades,
            *self.tickers,
            *self.orderbooks,
            *self.candles,
        )
        if any(
            item.exchange != self.exchange or item.market != self.market for item in observations
        ):
            raise ValueError("all observations must match the market window")
        return self


class FeatureName(StrEnum):
    PRICE_RETURN_Z = "price_return_z"
    VOLUME_RATIO = "volume_ratio"
    SPREAD_Z = "spread_z"
    ORDERBOOK_IMBALANCE_Z = "orderbook_imbalance_z"
    TRADE_SIDE_IMBALANCE = "trade_side_imbalance"
    TRADE_INTENSITY_RATIO = "trade_intensity_ratio"
    CROSS_EXCHANGE_DEVIATION_BPS = "cross_exchange_deviation_bps"


class FeatureValue(StrictFrozenModel):
    name: FeatureName
    raw_value: FiniteDecimal | None = None
    severity: Decimal01 | None = None
    available: bool
    quality_flags: frozenset[QualityFlag] = Field(default_factory=frozenset, max_length=20)
    contribution: Decimal01 | None = None

    @model_validator(mode="after")
    def availability_matches_value(self) -> Self:
        if self.available and (self.raw_value is None or self.severity is None):
            raise ValueError("available feature requires raw value and severity")
        if not self.available and self.contribution is not None:
            raise ValueError("unavailable feature cannot contribute")
        return self


class FeatureVector(StrictFrozenModel):
    feature_vector_id: Identifier
    exchange: ExchangeId
    market: MarketSymbol
    evaluation_at: AwareDateTime
    current: TimeInterval
    baseline: TimeInterval
    features: tuple[FeatureValue, ...]
    available_weight: Decimal01
    score: Decimal01 | None = None
    algorithm_version: str = Field(min_length=1, max_length=64)
    policy_hash: str = Field(pattern=r"^[a-f0-9]{64}$")

    @model_validator(mode="after")
    def feature_set_is_complete(self) -> Self:
        names = [feature.name for feature in self.features]
        if len(names) != len(set(names)):
            raise ValueError("feature names must be unique")
        if set(names) != set(FeatureName):
            raise ValueError("feature vector must contain every configured feature")
        return self


class CandidateSeverity(StrEnum):
    CANDIDATE = "candidate"
    HIGH = "high"


class AnalysisStatus(StrEnum):
    PENDING_ANALYSIS = "pending_analysis"
    NORMAL = "normal"
    SUSPICIOUS = "suspicious"
    INCONCLUSIVE = "inconclusive"
    ANALYSIS_FAILED = "analysis_failed"


class AnomalyEvent(StrictFrozenModel):
    event_id: Identifier
    feature_vector_id: Identifier
    exchange: ExchangeId
    market: MarketSymbol
    evaluation_at: AwareDateTime
    score: Decimal01
    threshold: Decimal01
    candidate_severity: CandidateSeverity
    status: AnalysisStatus = AnalysisStatus.PENDING_ANALYSIS
    created_at: AwareDateTime


class Judgement(StrictFrozenModel):
    judgement_id: Identifier
    event_id: Identifier
    proposed_status: AnalysisStatus
    confidence: Decimal01
    rationale: str = Field(min_length=1, max_length=4000)
    hypotheses: tuple[str, ...] = Field(default_factory=tuple, max_length=10)
    counter_signals: tuple[str, ...] = Field(default_factory=tuple, max_length=10)
    evidence_queries: tuple[str, ...] = Field(default_factory=tuple, max_length=10)
    provider: ProviderId
    model: str = Field(min_length=1, max_length=200)
    attempt_index: int = Field(ge=1, le=10)
    created_at: AwareDateTime

    @field_validator("proposed_status")
    @classmethod
    def judgement_status(cls, value: AnalysisStatus) -> AnalysisStatus:
        allowed = {
            AnalysisStatus.NORMAL,
            AnalysisStatus.SUSPICIOUS,
            AnalysisStatus.INCONCLUSIVE,
        }
        if value not in allowed:
            raise ValueError("judgement status must be normal, suspicious or inconclusive")
        return value


class EvidenceSourceClass(StrEnum):
    EXCHANGE = "exchange"
    ISSUER = "issuer"
    REGULATOR = "regulator"
    PRIMARY = "primary"
    MEDIA = "media"
    OTHER = "other"


class EvidenceSupport(StrEnum):
    SUPPORT = "support"
    COUNTER = "counter"
    CONTEXT = "context"


class EvidenceCandidate(StrictFrozenModel):
    source_class: EvidenceSourceClass
    source_name: str = Field(min_length=1, max_length=200)
    title: str = Field(min_length=1, max_length=500)
    canonical_url: HttpUrl
    published_at: AwareDateTime | None = None
    retrieved_at: AwareDateTime
    excerpt: str = Field(min_length=1, max_length=4000)

    @field_validator("canonical_url")
    @classmethod
    def https_only(cls, value: HttpUrl) -> HttpUrl:
        if value.scheme != "https":
            raise ValueError("evidence URL must use HTTPS")
        return value


class Evidence(EvidenceCandidate):
    evidence_id: Identifier
    event_id: Identifier
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    supports: EvidenceSupport = EvidenceSupport.CONTEXT


class FactStatement(StrictFrozenModel):
    text: str = Field(min_length=1, max_length=2000)
    evidence_ids: frozenset[Identifier] = Field(min_length=1, max_length=20)


class ReportAttribution(StrictFrozenModel):
    algorithm_version: str = Field(min_length=1, max_length=64)
    policy_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    llm_provider: ProviderId | None = None
    llm_model: str | None = Field(default=None, max_length=200)
    attempt_count: int = Field(ge=0, le=10)


class ReportDraft(StrictFrozenModel):
    event_id: Identifier
    exchange: ExchangeId
    market: MarketSymbol
    evaluation_at: AwareDateTime
    current: TimeInterval
    baseline: TimeInterval
    status: AnalysisStatus
    score: Decimal01
    confidence: Decimal01 | None = None
    quality_flags: frozenset[QualityFlag] = Field(default_factory=frozenset, max_length=20)
    contributions: tuple[FeatureValue, ...] = Field(default_factory=tuple, max_length=20)
    facts: tuple[FactStatement, ...] = Field(default_factory=tuple, max_length=30)
    hypotheses: tuple[str, ...] = Field(default_factory=tuple, max_length=20)
    counter_evidence_ids: tuple[Identifier, ...] = Field(default_factory=tuple, max_length=20)
    evidence: tuple[Evidence, ...] = Field(default_factory=tuple, max_length=50)
    limitations: tuple[str, ...] = Field(min_length=1, max_length=20)
    rationale: str = Field(min_length=1, max_length=4000)
    attribution: ReportAttribution
    disclaimer: str = Field(min_length=1, max_length=1000)


class AnalysisReport(StrictFrozenModel):
    report_id: Identifier
    version_id: Identifier
    version: int = Field(ge=1)
    draft: ReportDraft
    markdown: str = Field(min_length=1, max_length=200000)
    canonical_json: str = Field(min_length=2, max_length=500000)
    created_at: AwareDateTime
    actor: str = Field(min_length=1, max_length=200)


class JobKind(StrEnum):
    DISCOVERY = "discovery"
    COLLECTION = "collection"
    SCAN = "scan"
    ANALYSIS = "analysis"
    REANALYSIS = "reanalysis"
    RETENTION = "retention"


class JobStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    RETRY_WAIT = "retry_wait"
    SUCCEEDED = "succeeded"
    DEGRADED = "degraded"
    FAILED = "failed"

    @property
    def terminal(self) -> bool:
        return self in {self.SUCCEEDED, self.DEGRADED, self.FAILED}


class CollectionStatus(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    state: str = Field(pattern=r"^(healthy|degraded|unavailable)$")
    last_attempt_at: AwareDateTime
    last_success_at: AwareDateTime | None = None
    consecutive_failures: int = Field(ge=0)
    last_error_category: str | None = Field(default=None, max_length=200)
    next_run_at: AwareDateTime


class Job(StrictFrozenModel):
    job_id: Identifier
    idempotency_key: str = Field(min_length=8, max_length=200, pattern=r"^[A-Za-z0-9_.:-]+$")
    kind: JobKind
    status: JobStatus
    attempt: int = Field(ge=0, le=20)
    maximum_attempts: int = Field(ge=1, le=20)
    next_attempt_at: AwareDateTime | None = None
    lease_owner: str | None = Field(default=None, max_length=128)
    lease_until: AwareDateTime | None = None
    command: dict[str, Any] = Field(default_factory=dict, max_length=50)
    result: dict[str, Any] | None = None
    correlation_id: Identifier
    created_at: AwareDateTime
    updated_at: AwareDateTime

    @model_validator(mode="after")
    def lease_matches_state(self) -> Self:
        has_lease = self.lease_owner is not None and self.lease_until is not None
        if (self.lease_owner is None) != (self.lease_until is None):
            raise ValueError("lease owner and expiry must appear together")
        if self.status is JobStatus.RUNNING and not has_lease:
            raise ValueError("running job requires a lease")
        if self.status is not JobStatus.RUNNING and has_lease:
            raise ValueError("only running job may hold a lease")
        return self


class ProviderOutcome(StrEnum):
    SUCCESS = "success"
    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    PROVIDER_ERROR = "provider_error"
    INVALID_RESPONSE = "invalid_response"
    DISABLED = "disabled"


class ProviderAttempt(StrictFrozenModel):
    attempt_id: Identifier
    job_id: Identifier
    provider: str = Field(min_length=1, max_length=64)
    model: str | None = Field(default=None, max_length=200)
    started_at: AwareDateTime
    finished_at: AwareDateTime
    outcome: ProviderOutcome
    retry_after_seconds: float | None = Field(default=None, ge=0, le=3600)
    redacted_detail: str = Field(default="", max_length=500)

    @model_validator(mode="after")
    def ordered_attempt(self) -> Self:
        if self.finished_at < self.started_at:
            raise ValueError("attempt finish cannot precede start")
        return self


class ConfigurationSnapshot(StrictFrozenModel):
    version: int = Field(ge=1)
    effective_at: AwareDateTime
    changed_by: str = Field(min_length=1, max_length=200)
    public_values: dict[str, Any] = Field(max_length=100)
    content_hash: str = Field(pattern=r"^[a-f0-9]{64}$")


class DataQualityEvent(StrictFrozenModel):
    quality_event_id: Identifier
    exchange: ExchangeId
    market: MarketSymbol
    data_type: DataType
    occurred_at: AwareDateTime
    reason: str = Field(min_length=1, max_length=200)
    record_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    correlation_id: Identifier


class AuditResult(StrEnum):
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AuditEvent(StrictFrozenModel):
    audit_id: Identifier
    actor: str = Field(min_length=1, max_length=200)
    action: str = Field(min_length=1, max_length=100)
    resource: str = Field(min_length=1, max_length=200)
    before_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    after_hash: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")
    result: AuditResult
    occurred_at: AwareDateTime
    correlation_id: Identifier
    previous_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    event_hash: str = Field(pattern=r"^[a-f0-9]{64}$")
    detail: dict[str, Any] = Field(default_factory=dict, max_length=50)


class Action(StrEnum):
    VIEW_DASHBOARD = "view_dashboard"
    VIEW_EVENTS = "view_events"
    VIEW_REPORTS = "view_reports"
    EXPORT_REPORT = "export_report"
    REQUEST_REANALYSIS = "request_reanalysis"
    VIEW_OPERATIONS = "view_operations"
    MANAGE_SETTINGS = "manage_settings"
    VERIFY_AUDIT = "verify_audit"


class UserIdentity(StrictFrozenModel):
    subject: str = Field(min_length=1, max_length=200)
    email: str | None = Field(default=None, max_length=320)
    groups: frozenset[str] = Field(default_factory=frozenset, max_length=50)
    authenticated_at: AwareDateTime
    provider: str = Field(min_length=1, max_length=100)


class WriteSummary(StrictFrozenModel):
    accepted: int = Field(ge=0)
    duplicates: int = Field(ge=0)
    rejected: int = Field(ge=0)


class ProviderBatch(StrictFrozenModel):
    items: tuple[Any, ...]
    complete: bool
    provider: str = Field(min_length=1, max_length=64)
    next_cursor: str | None = Field(default=None, max_length=500)
    quality_messages: tuple[str, ...] = Field(default_factory=tuple, max_length=50)


def utc_now() -> datetime:
    """Small default clock helper; application services receive injectable clocks."""
    from datetime import UTC

    return datetime.now(UTC)
