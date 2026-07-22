"""Typed, safe errors used across Argos DCG boundaries."""

from __future__ import annotations

from enum import StrEnum
from typing import Any


class ErrorCategory(StrEnum):
    """Stable failure categories safe to expose in health and audit projections."""

    TIMEOUT = "timeout"
    RATE_LIMITED = "rate_limited"
    TRANSIENT_PROVIDER = "transient_provider"
    PERMANENT_PROVIDER = "permanent_provider"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    INVALID_RESPONSE = "invalid_response"
    INVALID_INPUT = "invalid_input"
    DATA_INTEGRITY = "data_integrity"
    STORAGE = "storage"
    CONFIGURATION = "configuration"
    CANCELLED = "cancelled"
    CAPACITY = "capacity"


class ArgosError(Exception):
    """Base exception carrying only a bounded safe message across layers."""

    def __init__(
        self,
        category: ErrorCategory,
        safe_message: str,
        *,
        retryable: bool = False,
        retry_after_seconds: float | None = None,
        context: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(safe_message)
        self.category = category
        self.safe_message = safe_message[:500]
        self.retryable = retryable
        self.retry_after_seconds = retry_after_seconds
        self.context = context or {}


class DomainValidationError(ArgosError):
    def __init__(self, safe_message: str) -> None:
        super().__init__(ErrorCategory.INVALID_INPUT, safe_message)


class AuthorizationError(ArgosError):
    def __init__(self, safe_message: str = "요청한 작업을 수행할 권한이 없습니다.") -> None:
        super().__init__(ErrorCategory.AUTHORIZATION, safe_message)


class DataIntegrityError(ArgosError):
    def __init__(self, safe_message: str) -> None:
        super().__init__(ErrorCategory.DATA_INTEGRITY, safe_message)


class ConfigurationError(ArgosError):
    def __init__(self, safe_message: str) -> None:
        super().__init__(ErrorCategory.CONFIGURATION, safe_message)


class StorageError(ArgosError):
    def __init__(self, safe_message: str, *, retryable: bool = False) -> None:
        super().__init__(ErrorCategory.STORAGE, safe_message, retryable=retryable)
