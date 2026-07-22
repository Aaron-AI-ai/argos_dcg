from __future__ import annotations

import base64
from datetime import datetime
from pathlib import Path

import pytest
from pydantic import SecretStr

from argos_dcg.domain.errors import AuthorizationError, DataIntegrityError
from argos_dcg.domain.models import Action, UserIdentity
from argos_dcg.security.authorization import AuthorizationPolicy
from argos_dcg.security.crypto import AesGcmCipher
from argos_dcg.security.redaction import REDACTED, redact
from argos_dcg.security.startup import StartupValidator
from argos_dcg.settings import AppSettings, RuntimeSettings, SecuritySettings


def test_cipher_rejects_context_substitution(cipher: AesGcmCipher) -> None:
    envelope = cipher.encrypt(b"protected", "v1:report:r1:body")
    with pytest.raises(DataIntegrityError, match="authentication failed"):
        cipher.decrypt(envelope, "v1:report:r2:body")


def test_redaction_removes_structural_and_inline_secrets() -> None:
    value = redact(
        {
            "api_key": "canary-secret",
            "nested": {"message": "Authorization: Bearer abcdefghijklmnop"},
        },
        secret_values=("canary-secret",),
    )
    assert value["api_key"] == REDACTED
    assert "abcdefghijklmnop" not in value["nested"]["message"]
    assert "canary-secret" not in str(value)


def test_authorization_is_deny_by_default(fixed_now: datetime) -> None:
    identity = UserIdentity(
        subject="unknown",
        groups=frozenset(),
        authenticated_at=fixed_now,
        provider="test",
    )
    with pytest.raises(AuthorizationError):
        AuthorizationPolicy().require(identity, Action.VIEW_DASHBOARD)


def test_admin_group_has_all_actions(fixed_now: datetime) -> None:
    identity = UserIdentity(
        subject="admin",
        groups=frozenset({"argos-admin"}),
        authenticated_at=fixed_now,
        provider="test",
    )
    assert AuthorizationPolicy().actions_for(identity) == frozenset(Action)


def test_production_startup_fails_closed_without_security_boundary() -> None:
    settings = AppSettings(
        runtime=RuntimeSettings(environment="production"),
        security=SecuritySettings(
            allow_development_auth=True,
            trusted_proxy=False,
            oidc_enabled=False,
        ),
    )
    assessment = StartupValidator().validate(settings)
    assert not assessment.ready
    assert set(assessment.reasons) >= {
        "encryption_key_missing",
        "development_auth_enabled",
        "oidc_missing",
        "oidc_secrets_missing",
        "trusted_proxy_missing",
    }


def test_production_startup_accepts_restricted_oidc_secret_file(
    tmp_path: Path,
) -> None:
    oidc = tmp_path / "oidc.toml"
    oidc.write_text("[auth]\nclient_id='placeholder'\n")
    oidc.chmod(0o640)
    key = base64.b64encode(bytes(range(32))).decode()
    settings = AppSettings(
        runtime=RuntimeSettings(environment="production"),
        security=SecuritySettings(
            allow_development_auth=False,
            trusted_proxy=True,
            oidc_enabled=True,
        ),
        encryption_key=SecretStr(key),
        oidc_secrets_path=oidc,
    )
    assert StartupValidator().validate(settings).ready
