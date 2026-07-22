"""Structural secret redaction for logs, audit and safe diagnostics."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

REDACTED = "[REDACTED]"
SECRET_KEY_PATTERN = re.compile(
    r"(?:authorization|api[_-]?key|token|secret|password|cookie|encryption[_-]?key)",
    re.IGNORECASE,
)
BEARER_PATTERN = re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]{8,}")
KEY_VALUE_PATTERN = re.compile(r"(?i)(api[_-]?key|token|secret|password)\s*[=:]\s*[^\s,;]{6,}")


def redact_text(value: str, *, secret_values: Sequence[str] = ()) -> str:
    result = BEARER_PATTERN.sub(REDACTED, value)
    result = KEY_VALUE_PATTERN.sub(REDACTED, result)
    for secret in secret_values:
        if secret:
            result = result.replace(secret, REDACTED)
    return result[:4000]


def redact(value: Any, *, secret_values: Sequence[str] = ()) -> Any:
    if isinstance(value, Mapping):
        return {
            str(key): (
                REDACTED
                if SECRET_KEY_PATTERN.search(str(key))
                else redact(item, secret_values=secret_values)
            )
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple, set, frozenset)):
        return [redact(item, secret_values=secret_values) for item in value]
    if isinstance(value, str):
        return redact_text(value, secret_values=secret_values)
    if isinstance(value, bytes):
        return "[BINARY REDACTED]"
    return value
