"""Ollama native chat adapter."""

from __future__ import annotations

import httpx

from argos_dcg.adapters.llm.base import (
    JUDGEMENT_SCHEMA,
    SYSTEM_POLICY,
    BaseLLMAdapter,
    _dict,
    _text,
    parse_judgement_text,
    request_text,
)
from argos_dcg.domain.models import Judgement, ProviderId
from argos_dcg.ports.llm import JudgementRequest
from argos_dcg.settings import LLMProviderSettings


class OllamaAdapter(BaseLLMAdapter):
    def __init__(
        self, settings: LLMProviderSettings, *, client: httpx.AsyncClient | None = None
    ) -> None:
        if settings.provider is not ProviderId.OLLAMA:
            raise ValueError("OllamaAdapter requires ollama provider settings")
        super().__init__(settings, client=client)

    async def judge(self, request: JudgementRequest, *, attempt_index: int) -> Judgement:
        response = await self._post_json(
            "/api/chat",
            payload={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM_POLICY},
                    {"role": "user", "content": request_text(request)},
                ],
                "stream": False,
                "format": JUDGEMENT_SCHEMA,
                "options": {"num_predict": 2000},
            },
        )
        message = _dict(response.get("message"), field="message")
        return parse_judgement_text(
            _text(message.get("content"), field="message content"),
            request=request,
            provider=self.provider,
            model=self.model,
            attempt_index=attempt_index,
        )
