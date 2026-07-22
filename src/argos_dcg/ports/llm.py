"""Structured judgement contract for all supported LLM providers."""

from __future__ import annotations

from typing import Any, Protocol

from pydantic import Field

from argos_dcg.domain.models import Judgement, ProviderId, StrictFrozenModel
from argos_dcg.domain.validation import Identifier, MarketSymbol


class JudgementRequest(StrictFrozenModel):
    event_id: Identifier
    market: MarketSymbol
    language: str = Field(default="ko", pattern=r"^[a-z]{2}$")
    deterministic_context: dict[str, Any] = Field(max_length=50)
    quality_flags: tuple[str, ...] = Field(default_factory=tuple, max_length=20)
    maximum_rationale_characters: int = Field(default=4000, ge=200, le=8000)


class LLMGateway(Protocol):
    @property
    def provider(self) -> ProviderId: ...

    @property
    def model(self) -> str: ...

    async def judge(self, request: JudgementRequest, *, attempt_index: int) -> Judgement: ...
