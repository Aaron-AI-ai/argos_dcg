"""Authorized, secret-free, optimistic configuration updates."""

from __future__ import annotations

from collections.abc import Mapping
from decimal import Decimal
from typing import Any, Self

from pydantic import Field, model_validator

from argos_dcg.application.contracts import (
    Clock,
    ConfigurationUpdate,
    ProviderChoice,
    SystemClock,
)
from argos_dcg.domain.errors import DomainValidationError
from argos_dcg.domain.models import (
    Action,
    ConfigurationSnapshot,
    DataType,
    ExchangeId,
    FeatureName,
    StrictFrozenModel,
    UserIdentity,
)
from argos_dcg.domain.validation import Decimal01, MarketSymbol
from argos_dcg.ports.repositories import Repository
from argos_dcg.security.authorization import AuthorizationPolicy
from argos_dcg.security.redaction import SECRET_KEY_PATTERN
from argos_dcg.settings import AppSettings


class WatchItem(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    data_types: frozenset[DataType] = Field(default_factory=lambda: frozenset(DataType))
    poll_interval_seconds: int = Field(default=60, ge=10, le=86400)


class DetectionConfiguration(StrictFrozenModel):
    minimum_available_weight: Decimal01 = Decimal("0.60")
    candidate_threshold: Decimal01 = Decimal("0.65")
    high_threshold: Decimal01 = Decimal("0.80")
    weights: dict[FeatureName, Decimal] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_weights_and_thresholds(self) -> Self:
        if self.high_threshold < self.candidate_threshold:
            raise ValueError("high threshold cannot be below candidate threshold")
        if self.weights:
            if set(self.weights) != set(FeatureName):
                raise ValueError("detection weights must cover every feature")
            if any(not value.is_finite() or value < 0 for value in self.weights.values()):
                raise ValueError("detection weights must be finite and non-negative")
            if sum(self.weights.values(), Decimal("0")) != Decimal("1"):
                raise ValueError("detection weights must total one")
        return self


class PublicConfiguration(StrictFrozenModel):
    auto_discover_stablecoins: bool = True
    watchlist: tuple[WatchItem, ...] = Field(default_factory=tuple, max_length=20)
    raw_retention_days: int = Field(default=90, ge=1, le=3650)
    detection: DetectionConfiguration = DetectionConfiguration()
    provider_order: tuple[ProviderChoice, ...] = Field(default_factory=tuple, max_length=14)

    @model_validator(mode="after")
    def unique_items(self) -> Self:
        watch_pairs = [(item.exchange, item.market) for item in self.watchlist]
        provider_pairs = [(item.provider, item.model) for item in self.provider_order]
        if len(watch_pairs) != len(set(watch_pairs)):
            raise ValueError("watchlist exchange-market pairs must be unique")
        if len(provider_pairs) != len(set(provider_pairs)):
            raise ValueError("provider-model pairs must be unique")
        return self


class ConfigurationStatus(StrictFrozenModel):
    version: int = Field(ge=0)
    public_values: PublicConfiguration
    providers: tuple[dict[str, str | bool], ...]
    encryption_configured: bool
    tavily_configured: bool


def _contains_secret_key(value: Any) -> bool:
    if isinstance(value, Mapping):
        return any(
            SECRET_KEY_PATTERN.search(str(key)) or _contains_secret_key(item)
            for key, item in value.items()
        )
    if isinstance(value, (list, tuple)):
        return any(_contains_secret_key(item) for item in value)
    return False


class ConfigurationService:
    def __init__(
        self,
        repository: Repository,
        authorization: AuthorizationPolicy,
        settings: AppSettings,
        *,
        clock: Clock | None = None,
    ) -> None:
        self.repository = repository
        self.authorization = authorization
        self.settings = settings
        self.clock = clock or SystemClock()

    def get_safe_status(self, actor: UserIdentity) -> ConfigurationStatus:
        self.authorization.require(actor, Action.MANAGE_SETTINGS)
        snapshot = self.repository.get_configuration()
        values = PublicConfiguration.model_validate(snapshot.public_values if snapshot else {})
        return ConfigurationStatus(
            version=snapshot.version if snapshot else 0,
            public_values=values,
            providers=self.settings.safe_provider_status(),
            encryption_configured=self.settings.encryption_key is not None,
            tavily_configured=self.settings.tavily_api_key is not None,
        )

    def apply_update(
        self, actor: UserIdentity, command: ConfigurationUpdate
    ) -> ConfigurationSnapshot:
        self.authorization.require(actor, Action.MANAGE_SETTINGS)
        if _contains_secret_key(command.public_values):
            raise DomainValidationError(
                "secret-bearing fields are forbidden in public configuration"
            )
        current = self.repository.get_configuration()
        merged = dict(current.public_values if current else {})
        merged.update(command.public_values)
        validated = PublicConfiguration.model_validate(merged)
        allowed_providers = set(self.settings.provider_choices())
        requested_providers = {(item.provider, item.model) for item in validated.provider_order}
        if not requested_providers <= allowed_providers:
            raise DomainValidationError(
                "provider order contains a provider-model outside the configured catalog"
            )
        return self.repository.save_configuration(
            expected_version=command.expected_version,
            values=validated.model_dump(mode="json"),
            actor=actor.subject,
            correlation_id=command.correlation_id,
            now=self.clock.now(),
        )
