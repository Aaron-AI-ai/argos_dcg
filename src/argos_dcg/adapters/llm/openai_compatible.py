"""OpenAI Responses and OpenAI-compatible Chat Completions adapters."""

from __future__ import annotations

from typing import Any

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


class ResponsesAdapter(BaseLLMAdapter):
    async def judge(self, request: JudgementRequest, *, attempt_index: int) -> Judgement:
        response = await self._post_json(
            "/responses",
            headers={"Authorization": f"Bearer {self._secret()}"},
            payload={
                "model": self.model,
                "input": [
                    {"role": "system", "content": SYSTEM_POLICY},
                    {"role": "user", "content": request_text(request)},
                ],
                "text": {
                    "format": {
                        "type": "json_schema",
                        "name": "argos_judgement",
                        "strict": True,
                        "schema": JUDGEMENT_SCHEMA,
                    }
                },
                "max_output_tokens": 2000,
                "store": False,
            },
        )
        content = self._extract_response_text(response)
        return parse_judgement_text(
            content,
            request=request,
            provider=self.provider,
            model=self.model,
            attempt_index=attempt_index,
        )

    @staticmethod
    def _extract_response_text(response: dict[str, Any]) -> str:
        if isinstance(response.get("output_text"), str):
            return _text(response["output_text"], field="output_text")
        for output in _list(response.get("output"), field="output"):
            message = _dict(output, field="output item")
            for content in _list(message.get("content"), field="output content"):
                item = _dict(content, field="content item")
                if item.get("type") == "output_text":
                    return _text(item.get("text"), field="output text")
        raise ArgosError(ErrorCategory.INVALID_RESPONSE, "LLM response has no output text")


class ChatCompletionsAdapter(BaseLLMAdapter):
    async def judge(self, request: JudgementRequest, *, attempt_index: int) -> Judgement:
        headers = {"Authorization": f"Bearer {self._secret()}"} if self._secret() else {}
        response = await self._post_json(
            "/chat/completions",
            headers=headers,
            payload={
                "model": self.model,
                "messages": [
                    {"role": "system", "content": SYSTEM_POLICY},
                    {"role": "user", "content": request_text(request)},
                ],
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "argos_judgement",
                        "strict": True,
                        "schema": JUDGEMENT_SCHEMA,
                    },
                },
                "max_tokens": 2000,
                "stream": False,
            },
        )
        choices = _list(response.get("choices"), field="choices", maximum=10)
        if not choices:
            raise ArgosError(ErrorCategory.INVALID_RESPONSE, "LLM response has no choices")
        message = _dict(_dict(choices[0], field="choice").get("message"), field="message")
        content = _text(message.get("content"), field="message content")
        return parse_judgement_text(
            content,
            request=request,
            provider=self.provider,
            model=self.model,
            attempt_index=attempt_index,
        )


class OpenAIAdapter(ResponsesAdapter):
    def __init__(
        self, settings: LLMProviderSettings, *, client: httpx.AsyncClient | None = None
    ) -> None:
        if settings.provider is not ProviderId.OPENAI:
            raise ValueError("OpenAIAdapter requires openai provider settings")
        super().__init__(settings, client=client)


class OpenRouterAdapter(ChatCompletionsAdapter):
    def __init__(
        self, settings: LLMProviderSettings, *, client: httpx.AsyncClient | None = None
    ) -> None:
        if settings.provider is not ProviderId.OPENROUTER:
            raise ValueError("OpenRouterAdapter requires openrouter provider settings")
        super().__init__(settings, client=client)


class VLLMAdapter(ChatCompletionsAdapter):
    def __init__(
        self, settings: LLMProviderSettings, *, client: httpx.AsyncClient | None = None
    ) -> None:
        if settings.provider is not ProviderId.VLLM:
            raise ValueError("VLLMAdapter requires vllm provider settings")
        super().__init__(settings, client=client)


class XAIAdapter(ResponsesAdapter):
    def __init__(
        self, settings: LLMProviderSettings, *, client: httpx.AsyncClient | None = None
    ) -> None:
        if settings.provider is not ProviderId.XAI:
            raise ValueError("XAIAdapter requires xai provider settings")
        super().__init__(settings, client=client)
