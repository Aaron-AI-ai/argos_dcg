"""Fail-closed startup assessment without exposing secret values."""

from __future__ import annotations

import base64

from pydantic import Field

from argos_dcg.domain.models import StrictFrozenModel
from argos_dcg.settings import AppSettings


class StartupAssessment(StrictFrozenModel):
    ready: bool
    reasons: tuple[str, ...] = Field(default_factory=tuple, max_length=20)


class StartupValidator:
    def validate(self, settings: AppSettings) -> StartupAssessment:
        reasons: list[str] = []
        if settings.encryption_key is None:
            reasons.append("encryption_key_missing")
        else:
            try:
                decoded = base64.b64decode(
                    settings.encryption_key.get_secret_value(), validate=True
                )
            except (ValueError, TypeError):
                decoded = b""
            if len(decoded) != 32:
                reasons.append("encryption_key_invalid")
        if settings.runtime.environment == "production":
            if settings.security.allow_development_auth:
                reasons.append("development_auth_enabled")
            if not settings.security.oidc_enabled:
                reasons.append("oidc_missing")
            if settings.oidc_secrets_path is None or not settings.oidc_secrets_path.is_file():
                reasons.append("oidc_secrets_missing")
            elif settings.oidc_secrets_path.stat().st_mode & 0o007:
                reasons.append("oidc_secrets_permissions")
            if not settings.security.trusted_proxy:
                reasons.append("trusted_proxy_missing")
        return StartupAssessment(ready=not reasons, reasons=tuple(reasons))
