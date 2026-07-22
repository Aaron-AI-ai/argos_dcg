"""Framework-independent validation helpers for domain values."""

from __future__ import annotations

import math
import re
from datetime import UTC, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import AfterValidator, Field

from argos_dcg.domain.errors import DomainValidationError

MARKET_PATTERN = re.compile(r"^[A-Z0-9]{2,12}-[A-Z0-9]{2,12}$")
IDENTIFIER_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}$"


def aware_utc(value: datetime) -> datetime:
    """Require an aware datetime and normalize it to UTC."""
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware")
    return value.astimezone(UTC)


def finite_decimal(value: Decimal) -> Decimal:
    if not value.is_finite():
        raise ValueError("decimal must be finite")
    return value


def normalize_market_symbol(value: str) -> str:
    normalized = value.strip().upper()
    if not MARKET_PATTERN.fullmatch(normalized):
        raise ValueError("market must match QUOTE-BASE using 2-12 alphanumeric tokens")
    return normalized


def require_bounded_text(value: str, *, name: str, maximum: int) -> str:
    normalized = value.strip()
    if not normalized:
        raise DomainValidationError(f"{name} must not be empty")
    if len(normalized) > maximum:
        raise DomainValidationError(f"{name} exceeds {maximum} characters")
    return normalized


def require_finite_float(value: float, *, name: str) -> float:
    if not math.isfinite(value):
        raise DomainValidationError(f"{name} must be finite")
    return value


AwareDateTime = Annotated[datetime, AfterValidator(aware_utc)]
FiniteDecimal = Annotated[Decimal, AfterValidator(finite_decimal)]
Decimal01 = Annotated[FiniteDecimal, Field(ge=Decimal("0"), le=Decimal("1"))]
PositiveDecimal = Annotated[FiniteDecimal, Field(gt=Decimal("0"))]
NonNegativeDecimal = Annotated[FiniteDecimal, Field(ge=Decimal("0"))]
Identifier = Annotated[str, Field(min_length=1, max_length=128, pattern=IDENTIFIER_PATTERN)]
MarketSymbol = Annotated[str, AfterValidator(normalize_market_symbol)]
