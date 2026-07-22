"""Google Gemini generateContent adapter."""

from __future__ import annotations

from urllib.parse import quote

import httpx

from argos_dcg.adapters.llm.base import (
    JUDGEMENT_SCHEMA,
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


class GeminiAdapter(BaseLLMAdapter):
    def __init__(
        self, settings: LLMProviderSettings, *, client: httpx.AsyncClient | None = None
    ) -> None:
        if settings.provider is not ProviderId.GEMINI:
            raise ValueError("GeminiAdapter requires gemini provider settings")
        super().__init__(settings, client=client)

    async def judge(self, request: JudgementRequest, *, attempt_index: int) -> Judgement:
        model = quote(self.model, safe="-._")
        response = await self._post_json(
            f"/models/{model}:generateContent",
            headers={"x-goog-api-key": self._secret()},
            payload={
                "systemInstruction": {"parts": [{"text": SYSTEM_POLICY}]},
                "contents": [{"role": "user", "parts": [{"text": request_text(request)}]}],
                "generationConfig": {
                    "responseMimeType": "application/json",
                    "responseJsonSchema": JUDGEMENT_SCHEMA,
                    "maxOutputTokens": 2000,
                },
            },
        )
        candidates = _list(response.get("candidates"), field="candidates", maximum=10)
        if not candidates:
            raise ArgosError(ErrorCategory.INVALID_RESPONSE, "Gemini response has no candidate")
        content = _dict(_dict(candidates[0], field="candidate").get("content"), field="content")
        parts = _list(content.get("parts"), field="parts", maximum=20)
        if not parts:
            raise ArgosError(ErrorCategory.INVALID_RESPONSE, "Gemini response has no content")
        text = _text(_dict(parts[0], field="part").get("text"), field="part text")
        return parse_judgement_text(
            text,
            request=request,
            provider=self.provider,
            model=self.model,
            attempt_index=attempt_index,
        )
