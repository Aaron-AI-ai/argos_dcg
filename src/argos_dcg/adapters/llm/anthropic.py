"""Anthropic Messages adapter."""

from __future__ import annotations

import httpx

from argos_dcg.adapters.llm.base import (
    SYSTEM_POLICY,
    BaseLLMAdapter,
    _dict,
    _list,
    _text,
    parse_judgement_text,
    request_text,
)
from argos_dcg.domain.errors import ArgosError, ErrorCategory
from argos_dcg.domain.models import Judgement, ProviderId
from argos_dcg.ports.llm import JudgementRequest
from argos_dcg.settings import LLMProviderSettings


class AnthropicAdapter(BaseLLMAdapter):
    def __init__(
        self, settings: LLMProviderSettings, *, client: httpx.AsyncClient | None = None
    ) -> None:
        if settings.provider is not ProviderId.ANTHROPIC:
            raise ValueError("AnthropicAdapter requires anthropic provider settings")
        super().__init__(settings, client=client)

    async def judge(self, request: JudgementRequest, *, attempt_index: int) -> Judgement:
        response = await self._post_json(
            "/messages",
            headers={"x-api-key": self._secret(), "anthropic-version": "2023-06-01"},
            payload={
                "model": self.model,
                "max_tokens": 2000,
                "system": SYSTEM_POLICY,
                "messages": [{"role": "user", "content": request_text(request)}],
            },
        )
        for raw in _list(response.get("content"), field="content", maximum=20):
            item = _dict(raw, field="content item")
            if item.get("type") == "text":
                return parse_judgement_text(
                    _text(item.get("text"), field="content text"),
                    request=request,
                    provider=self.provider,
                    model=self.model,
                    attempt_index=attempt_index,
                )
        raise ArgosError(ErrorCategory.INVALID_RESPONSE, "Anthropic response has no text")
