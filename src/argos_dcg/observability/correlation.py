"""Explicit correlation context for web, worker and provider attempts."""

from __future__ import annotations

import re
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar

CORRELATION_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$")
_correlation_id: ContextVar[str] = ContextVar("argos_correlation_id", default="")


def new_correlation_id() -> str:
    return f"corr:{uuid.uuid4().hex}"


def current_correlation_id() -> str:
    return _correlation_id.get() or new_correlation_id()


@contextmanager
def correlation_context(value: str | None = None) -> Iterator[str]:
    correlation_id = (
        value if value and CORRELATION_PATTERN.fullmatch(value) else new_correlation_id()
    )
    token = _correlation_id.set(correlation_id)
    try:
        yield correlation_id
    finally:
        _correlation_id.reset(token)
