"""Bounded evidence-search contracts."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol

from pydantic import Field, model_validator

from argos_dcg.domain.models import EvidenceCandidate, ExchangeId, StrictFrozenModel
from argos_dcg.domain.validation import AwareDateTime, MarketSymbol


class EvidenceQuery(StrictFrozenModel):
    exchange: ExchangeId
    market: MarketSymbol
    start: AwareDateTime
    end: AwareDateTime
    terms: tuple[str, ...] = Field(default_factory=tuple, max_length=10)
    maximum_results: int = Field(default=5, ge=1, le=10)

    @model_validator(mode="after")
    def ordered(self) -> EvidenceQuery:
        if self.start >= self.end:
            raise ValueError("evidence interval must be ordered")
        return self


class EvidenceSearchGateway(Protocol):
    @property
    def name(self) -> str: ...

    async def search(self, query: EvidenceQuery) -> Sequence[EvidenceCandidate]: ...
