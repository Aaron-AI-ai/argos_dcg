"""Validated public configuration and environment-only secret loading."""

from __future__ import annotations

import base64
import json
import os
import tomllib
from collections.abc import Mapping
from decimal import Decimal
from pathlib import Path
from typing import Any, Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator

from argos_dcg.domain.models import ProviderId, StrictFrozenModel
from argos_dcg.domain.validation import Decimal01

DEFAULT_PROVIDER_URLS: dict[ProviderId, str] = {
    ProviderId.OPENAI: "https://api.openai.com/v1",
    ProviderId.OPENROUTER: "https://openrouter.ai/api/v1",
    ProviderId.OLLAMA: "http://127.0.0.1:11434",
    ProviderId.VLLM: "http://127.0.0.1:8000/v1",
    ProviderId.ANTHROPIC: "https://api.anthropic.com/v1",
    ProviderId.XAI: "https://api.x.ai/v1",
    ProviderId.GEMINI: "https://generativelanguage.googleapis.com/v1beta",
}

PROVIDER_ENV_NAMES: dict[ProviderId, tuple[str, str]] = {
    ProviderId.OPENAI: ("OPENAI_API_KEY", "OPENAI_MODEL"),
    ProviderId.OPENROUTER: ("OPENROUTER_API_KEY", "OPENROUTER_MODEL"),
    ProviderId.OLLAMA: ("", "OLLAMA_MODEL"),
    ProviderId.VLLM: ("VLLM_API_KEY", "VLLM_MODEL"),
    ProviderId.ANTHROPIC: ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"),
    ProviderId.XAI: ("XAI_API_KEY", "XAI_MODEL"),
    ProviderId.GEMINI: ("GEMINI_API_KEY", "GEMINI_MODEL"),
}


def _is_loopback(hostname: str | None) -> bool:
    return hostname in {"127.0.0.1", "localhost", "::1"}


def validate_provider_url(provider: ProviderId, value: str) -> str:
    parsed = urlsplit(value)
    if parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise ValueError("provider URL cannot contain credentials, query or fragment")
    if provider in {ProviderId.OLLAMA, ProviderId.VLLM} and _is_loopback(parsed.hostname):
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("local provider URL must use HTTP or HTTPS")
    elif parsed.scheme != "https":
        raise ValueError("remote provider URL must use HTTPS")
    if not parsed.hostname:
        raise ValueError("provider URL requires a host")
    return value.rstrip("/")


class RuntimeSettings(StrictFrozenModel):
    environment: Literal["development", "test", "production"] = "development"
    timezone: str = Field(default="Asia/Seoul", min_length=1, max_length=64)


class StorageSettings(StrictFrozenModel):
    database_path: Path = Path(".data/argos.db")
    raw_retention_days: int = Field(default=90, ge=1, le=3650)
    capacity_warning_percent: int = Field(default=80, ge=50, le=95)


class SecuritySettings(StrictFrozenModel):
    allow_development_auth: bool = True
    trusted_proxy: bool = False
    oidc_enabled: bool = False
    allowed_oidc_subjects: tuple[str, ...] = Field(default_factory=tuple, max_length=100)
    admin_groups: tuple[str, ...] = Field(default=("argos-admin",), max_length=20)
    operator_groups: tuple[str, ...] = Field(default=("argos-operator",), max_length=20)
    viewer_groups: tuple[str, ...] = Field(default=("argos-viewer",), max_length=20)
    encryption_key_id: str = Field(default="local-v1", min_length=1, max_length=64)


class CollectionSettings(StrictFrozenModel):
    poll_interval_seconds: int = Field(default=60, ge=10, le=86400)
    maximum_markets: int = Field(default=20, ge=1, le=20)
    stablecoins: tuple[str, ...] = Field(default=("USDT", "USDC"), min_length=1, max_length=10)

    @field_validator("stablecoins")
    @classmethod
    def stablecoin_tokens(cls, values: tuple[str, ...]) -> tuple[str, ...]:
        normalized = tuple(value.strip().upper() for value in values)
        if any(not value.isalnum() or not 2 <= len(value) <= 12 for value in normalized):
            raise ValueError("stablecoin identifiers must be bounded alphanumeric tokens")
        return tuple(dict.fromkeys(normalized))


class DetectionSettings(StrictFrozenModel):
    current_window_minutes: int = Field(default=5, ge=1, le=60)
    baseline_window_minutes: int = Field(default=60, ge=5, le=1440)
    minimum_baseline_observations: int = Field(default=30, ge=2, le=100000)
    minimum_available_weight: Decimal01 = Field(default=Decimal("0.60"))
    candidate_threshold: Decimal01 = Field(default=Decimal("0.65"))
    high_threshold: Decimal01 = Field(default=Decimal("0.80"))

    @model_validator(mode="after")
    def thresholds_and_windows(self) -> Self:
        if self.high_threshold < self.candidate_threshold:
            raise ValueError("high threshold cannot be below candidate threshold")
        return self


class ProviderOptions(StrictFrozenModel):
    attempt_timeout_seconds: float = Field(default=30, gt=0, le=60)
    maximum_attempts: int = Field(default=3, ge=1, le=3)
    evidence_results: int = Field(default=5, ge=1, le=10)
    llm_order: tuple[str, ...] = Field(default_factory=tuple, max_length=14)


class LLMProviderSettings(StrictFrozenModel):
    provider: ProviderId
    model: str = Field(min_length=1, max_length=200)
    base_url: str = Field(min_length=8, max_length=500)
    api_key: SecretStr | None = None
    enabled: bool = True

    @model_validator(mode="after")
    def endpoint_and_secret(self) -> Self:
        validate_provider_url(self.provider, self.base_url)
        requires_key = self.provider not in {ProviderId.OLLAMA, ProviderId.VLLM}
        if self.enabled and requires_key and self.api_key is None:
            raise ValueError(f"{self.provider.value} requires an API key")
        return self


class LLMProviderDescriptor(StrictFrozenModel):
    provider: ProviderId
    model: str = Field(min_length=1, max_length=200)
    base_url: str = Field(min_length=8, max_length=500)
    enabled: bool = True

    @model_validator(mode="after")
    def endpoint(self) -> Self:
        validate_provider_url(self.provider, self.base_url)
        return self


class AppSettings(StrictFrozenModel):
    runtime: RuntimeSettings = RuntimeSettings()
    storage: StorageSettings = StorageSettings()
    security: SecuritySettings = SecuritySettings()
    collection: CollectionSettings = CollectionSettings()
    detection: DetectionSettings = DetectionSettings()
    providers: ProviderOptions = ProviderOptions()
    llm_providers: tuple[LLMProviderSettings, ...] = Field(default_factory=tuple, max_length=14)
    provider_catalog: tuple[LLMProviderDescriptor, ...] = Field(
        default_factory=tuple, max_length=14
    )
    encryption_key: SecretStr | None = None
    tavily_api_key: SecretStr | None = None
    oidc_secrets_path: Path | None = None

    @model_validator(mode="after")
    def unique_provider_models(self) -> Self:
        pairs = [(item.provider, item.model) for item in self.llm_providers if item.enabled]
        if len(pairs) != len(set(pairs)):
            raise ValueError("enabled provider-model pairs must be unique")
        catalog_pairs = [
            (item.provider, item.model) for item in self.provider_catalog if item.enabled
        ]
        if len(catalog_pairs) != len(set(catalog_pairs)):
            raise ValueError("provider catalog pairs must be unique")
        return self

    def safe_provider_status(self) -> tuple[dict[str, str | bool], ...]:
        source: tuple[LLMProviderDescriptor, ...] = self.provider_catalog or tuple(
            LLMProviderDescriptor(
                provider=item.provider,
                model=item.model,
                base_url=item.base_url,
                enabled=item.enabled,
            )
            for item in self.llm_providers
        )
        return tuple(
            {
                "provider": item.provider.value,
                "model": item.model,
                "base_url": item.base_url,
                "configured": item.enabled,
            }
            for item in source
        )

    def provider_choices(self) -> tuple[tuple[ProviderId, str], ...]:
        return tuple(
            (ProviderId(str(item["provider"])), str(item["model"]))
            for item in self.safe_provider_status()
            if item["configured"] is True
        )


def _bool_env(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    raise ValueError("boolean environment value is invalid")


def _provider_settings(environ: Mapping[str, str]) -> tuple[LLMProviderSettings, ...]:
    configured: list[LLMProviderSettings] = []
    raw_json = environ.get("ARGOS_LLM_PROVIDERS_JSON", "").strip()
    if raw_json:
        raw_items = json.loads(raw_json)
        if not isinstance(raw_items, list) or len(raw_items) > 14:
            raise ValueError("ARGOS_LLM_PROVIDERS_JSON must be a list with at most 14 items")
        for raw in raw_items:
            if not isinstance(raw, dict):
                raise ValueError("provider configuration item must be an object")
            provider = ProviderId(str(raw.get("provider", "")))
            key_env = str(raw.get("api_key_env", ""))
            enabled = raw.get("enabled", True)
            if not isinstance(enabled, bool):
                raise ValueError("provider enabled flag must be a JSON boolean")
            configured.append(
                LLMProviderSettings(
                    provider=provider,
                    model=str(raw.get("model", "")),
                    base_url=str(raw.get("base_url", DEFAULT_PROVIDER_URLS[provider])),
                    api_key=(
                        SecretStr(environ[key_env]) if key_env and environ.get(key_env) else None
                    ),
                    enabled=enabled,
                )
            )
        return tuple(configured)

    for provider, (key_name, model_name) in PROVIDER_ENV_NAMES.items():
        model = environ.get(model_name, "").strip()
        if not model:
            continue
        api_key = environ.get(key_name, "").strip() if key_name else ""
        base_url = environ.get(
            f"{provider.value.upper()}_BASE_URL", DEFAULT_PROVIDER_URLS[provider]
        )
        configured.append(
            LLMProviderSettings(
                provider=provider,
                model=model,
                base_url=base_url,
                api_key=SecretStr(api_key) if api_key else None,
            )
        )
    return tuple(configured)


def _provider_catalog(
    environ: Mapping[str, str],
    private_settings: tuple[LLMProviderSettings, ...],
) -> tuple[LLMProviderDescriptor, ...]:
    raw_json = environ.get("ARGOS_LLM_CATALOG_JSON", "").strip()
    if not raw_json:
        return tuple(
            LLMProviderDescriptor(
                provider=item.provider,
                model=item.model,
                base_url=item.base_url,
                enabled=item.enabled,
            )
            for item in private_settings
        )
    raw_items = json.loads(raw_json)
    if not isinstance(raw_items, list) or len(raw_items) > 14:
        raise ValueError("ARGOS_LLM_CATALOG_JSON must be a list with at most 14 items")
    catalog: list[LLMProviderDescriptor] = []
    for raw in raw_items:
        if not isinstance(raw, dict):
            raise ValueError("provider catalog item must be an object")
        enabled = raw.get("enabled", True)
        if not isinstance(enabled, bool):
            raise ValueError("provider catalog enabled flag must be a JSON boolean")
        catalog.append(
            LLMProviderDescriptor(
                provider=ProviderId(str(raw.get("provider", ""))),
                model=str(raw.get("model", "")),
                base_url=str(
                    raw.get(
                        "base_url",
                        DEFAULT_PROVIDER_URLS[ProviderId(str(raw.get("provider", "")))],
                    )
                ),
                enabled=enabled,
            )
        )
    return tuple(catalog)


def load_settings(
    config_path: Path | None = None,
    *,
    environ: Mapping[str, str] | None = None,
) -> AppSettings:
    """Load public TOML, then an explicit bounded environment override set."""
    source = os.environ if environ is None else environ
    resolved_config = config_path or Path(source.get("ARGOS_CONFIG_PATH", "config/default.toml"))
    with resolved_config.open("rb") as stream:
        data: dict[str, Any] = tomllib.load(stream)

    runtime = dict(data.get("runtime", {}))
    storage = dict(data.get("storage", {}))
    security = dict(data.get("security", {}))
    collection = dict(data.get("collection", {}))
    providers = dict(data.get("providers", {}))

    if value := source.get("ARGOS_ENVIRONMENT"):
        runtime["environment"] = value
    if value := source.get("ARGOS_DATABASE_PATH"):
        storage["database_path"] = value
    if value := source.get("ARGOS_ALLOW_DEVELOPMENT_AUTH"):
        security["allow_development_auth"] = _bool_env(value)
    if value := source.get("ARGOS_TRUSTED_PROXY"):
        security["trusted_proxy"] = _bool_env(value)
    if value := source.get("ARGOS_OIDC_ENABLED"):
        security["oidc_enabled"] = _bool_env(value)
    if value := source.get("ARGOS_ENCRYPTION_KEY_ID"):
        security["encryption_key_id"] = value
    if value := source.get("ARGOS_ALLOWED_OIDC_SUBJECTS"):
        security["allowed_oidc_subjects"] = tuple(
            item.strip() for item in value.split(",") if item.strip()
        )
    if value := source.get("ARGOS_ALLOWED_ADMIN_GROUPS"):
        security["admin_groups"] = tuple(item.strip() for item in value.split(",") if item.strip())
    if value := source.get("ARGOS_POLL_INTERVAL_SECONDS"):
        collection["poll_interval_seconds"] = int(value)
    if value := source.get("ARGOS_PROVIDER_TIMEOUT_SECONDS"):
        providers["attempt_timeout_seconds"] = float(value)

    encryption_key = source.get("ARGOS_ENCRYPTION_KEY", "").strip()
    tavily_key = source.get("TAVILY_API_KEY", "").strip()
    oidc_secrets_path = source.get("ARGOS_OIDC_SECRETS_PATH", "").strip()
    llm_providers = _provider_settings(source)
    settings = AppSettings(
        runtime=runtime,
        storage=storage,
        security=security,
        collection=collection,
        detection=data.get("detection", {}),
        providers=providers,
        llm_providers=llm_providers,
        provider_catalog=_provider_catalog(source, llm_providers),
        encryption_key=SecretStr(encryption_key) if encryption_key else None,
        tavily_api_key=SecretStr(tavily_key) if tavily_key else None,
        oidc_secrets_path=Path(oidc_secrets_path) if oidc_secrets_path else None,
    )
    if settings.encryption_key is not None:
        decoded = base64.b64decode(settings.encryption_key.get_secret_value(), validate=True)
        if len(decoded) != 32:
            raise ValueError("ARGOS_ENCRYPTION_KEY must be base64 for exactly 32 bytes")
    return settings
