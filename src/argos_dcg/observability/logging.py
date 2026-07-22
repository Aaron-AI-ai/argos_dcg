"""Safe JSON logging configuration."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from argos_dcg.observability.correlation import current_correlation_id
from argos_dcg.security.redaction import redact


class JsonFormatter(logging.Formatter):
    def __init__(self, *, service: str) -> None:
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname.lower(),
            "message": record.getMessage(),
            "service": self.service,
            "correlation_id": current_correlation_id(),
        }
        safe_extra = getattr(record, "safe_context", None)
        if isinstance(safe_extra, dict):
            payload["context"] = redact(safe_extra)
        if record.exc_info:
            payload["error_category"] = "unhandled_error"
        return json.dumps(redact(payload), ensure_ascii=False, separators=(",", ":"))


def configure_logging(*, service: str, level: str = "INFO") -> None:
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter(service=service))
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level.upper())
