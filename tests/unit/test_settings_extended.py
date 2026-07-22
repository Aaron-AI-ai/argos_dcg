from __future__ import annotations

import base64
import json
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import SecretStr, ValidationError

from argos_dcg.domain.models import ProviderId
from argos_dcg.settings import (
    DEFAULT_PROVIDER_URLS,
    AppSettings,
    CollectionSettings,
    DetectionSettings,
    LLMProviderDescriptor,
    LLMProviderSettings,
    _bool_env,
    _provider_catalog,
    _provider_settings,
    load_settings,
    validate_provider_url,
)

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config" / "default.toml"


def test_provider_url_and_model_validation_boundaries() -> None:
    assert (
        validate_provider_url(ProviderId.OPENAI, "https://api.openai.com/v1/")
        == "https://api.openai.com/v1"
    )
    with pytest.raises(ValueError, match="credentials"):
        validate_provider_url(ProviderId.OPENAI, "https://user:pass@example.com/v1")
    with pytest.raises(ValueError, match="HTTPS"):
        validate_provider_url(ProviderId.OPENAI, "http://api.openai.com/v1")
    with pytest.raises(ValueError, match="HTTP or HTTPS"):
        validate_provider_url(ProviderId.OLLAMA, "ftp://localhost:11434")
    with pytest.raises(ValueError, match="host"):
        validate_provider_url(ProviderId.OPENAI, "https://")
    with pytest.raises(ValidationError, match="bounded alphanumeric"):
        CollectionSettings(stablecoins=("bad-token",))
    with pytest.raises(ValidationError, match="cannot be below"):
        DetectionSettings(candidate_threshold=Decimal("0.8"), high_threshold=Decimal("0.7"))
    with pytest.raises(ValidationError, match="requires an API key"):
        LLMProviderSettings(
            provider=ProviderId.OPENAI,
            model="model",
            base_url=DEFAULT_PROVIDER_URLS[ProviderId.OPENAI],
        )


def test_provider_pairs_are_unique_in_private_and_public_settings() -> None:
    private = LLMProviderSettings(
        provider=ProviderId.OPENAI,
        model="model",
        base_url=DEFAULT_PROVIDER_URLS[ProviderId.OPENAI],
        api_key=SecretStr("key"),
    )
    with pytest.raises(ValidationError, match="unique"):
        AppSettings(llm_providers=(private, private))
    descriptor = LLMProviderDescriptor(
        provider=ProviderId.OLLAMA,
        model="model",
        base_url=DEFAULT_PROVIDER_URLS[ProviderId.OLLAMA],
    )
    with pytest.raises(ValidationError, match="unique"):
        AppSettings(provider_catalog=(descriptor, descriptor))
    settings = AppSettings(llm_providers=(private,))
    assert settings.provider_choices() == ((ProviderId.OPENAI, "model"),)
    assert settings.safe_provider_status()[0]["configured"] is True


def test_boolean_and_private_provider_environment_parsing() -> None:
    for value in ("1", "true", "YES", " on "):
        assert _bool_env(value)
    for value in ("0", "false", "NO", " off "):
        assert not _bool_env(value)
    with pytest.raises(ValueError, match="boolean"):
        _bool_env("sometimes")

    with pytest.raises(ValueError, match="must be a list"):
        _provider_settings({"ARGOS_LLM_PROVIDERS_JSON": "{}"})
    with pytest.raises(ValueError, match="object"):
        _provider_settings({"ARGOS_LLM_PROVIDERS_JSON": "[1]"})
    with pytest.raises(ValueError, match="JSON boolean"):
        _provider_settings(
            {
                "ARGOS_LLM_PROVIDERS_JSON": json.dumps(
                    [{"provider": "ollama", "model": "local", "enabled": "yes"}]
                )
            }
        )
    configured = _provider_settings(
        {
            "ARGOS_LLM_PROVIDERS_JSON": json.dumps(
                [
                    {
                        "provider": "openai",
                        "model": "private-model",
                        "api_key_env": "SAFE_OPENAI_KEY",
                    }
                ]
            ),
            "SAFE_OPENAI_KEY": "secret",
        }
    )
    assert configured[0].api_key is not None
    fallback = _provider_settings(
        {
            "OLLAMA_MODEL": "local-model",
            "OLLAMA_BASE_URL": "http://localhost:11434",
        }
    )
    assert fallback[0].provider is ProviderId.OLLAMA


def test_public_catalog_parsing_is_bounded_and_typed() -> None:
    with pytest.raises(ValueError, match="at most 14"):
        _provider_catalog(
            {"ARGOS_LLM_CATALOG_JSON": json.dumps([{}] * 15)},
            (),
        )
    with pytest.raises(ValueError, match="object"):
        _provider_catalog({"ARGOS_LLM_CATALOG_JSON": "[1]"}, ())
    with pytest.raises(ValueError, match="JSON boolean"):
        _provider_catalog(
            {
                "ARGOS_LLM_CATALOG_JSON": json.dumps(
                    [{"provider": "ollama", "model": "local", "enabled": 1}]
                )
            },
            (),
        )
    catalog = _provider_catalog(
        {
            "ARGOS_LLM_CATALOG_JSON": json.dumps(
                [{"provider": "ollama", "model": "local", "enabled": False}]
            )
        },
        (),
    )
    assert catalog[0].base_url == DEFAULT_PROVIDER_URLS[ProviderId.OLLAMA]
    assert not catalog[0].enabled


def test_load_settings_applies_bounded_environment_overrides(tmp_path: Path) -> None:
    key = base64.b64encode(bytes(range(32))).decode()
    environment = {
        "ARGOS_ENVIRONMENT": "test",
        "ARGOS_DATABASE_PATH": str(tmp_path / "settings.db"),
        "ARGOS_ALLOW_DEVELOPMENT_AUTH": "false",
        "ARGOS_TRUSTED_PROXY": "true",
        "ARGOS_OIDC_ENABLED": "true",
        "ARGOS_ENCRYPTION_KEY_ID": "test-key",
        "ARGOS_ALLOWED_OIDC_SUBJECTS": "subject-a, subject-b",
        "ARGOS_ALLOWED_ADMIN_GROUPS": "admin-a,admin-b",
        "ARGOS_POLL_INTERVAL_SECONDS": "30",
        "ARGOS_PROVIDER_TIMEOUT_SECONDS": "12.5",
        "ARGOS_ENCRYPTION_KEY": key,
        "TAVILY_API_KEY": "tavily-secret",
        "ARGOS_OIDC_SECRETS_PATH": str(tmp_path / "secrets.toml"),
        "OLLAMA_MODEL": "local-model",
    }
    settings = load_settings(CONFIG, environ=environment)
    assert settings.runtime.environment == "test"
    assert settings.storage.database_path == tmp_path / "settings.db"
    assert settings.security.allowed_oidc_subjects == ("subject-a", "subject-b")
    assert settings.security.admin_groups == ("admin-a", "admin-b")
    assert settings.collection.poll_interval_seconds == 30
    assert settings.providers.attempt_timeout_seconds == 12.5
    assert settings.tavily_api_key is not None
    assert settings.oidc_secrets_path == tmp_path / "secrets.toml"
    assert settings.provider_catalog[0].provider is ProviderId.OLLAMA

    with pytest.raises(ValueError, match="exactly 32 bytes"):
        load_settings(CONFIG, environ={"ARGOS_ENCRYPTION_KEY": base64.b64encode(b"short").decode()})
