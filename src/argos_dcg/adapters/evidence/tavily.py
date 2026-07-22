"""Bounded direct Tavily Search REST adapter."""

from __future__ import annotations

import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import httpx
from pydantic import SecretStr, ValidationError

from argos_dcg.domain.errors import ArgosError, ErrorCategory
from argos_dcg.domain.models import EvidenceCandidate, EvidenceSourceClass
from argos_dcg.ports.evidence import EvidenceQuery


class TavilyEvidenceAdapter:
    def __init__(
        self,
        api_key: SecretStr,
        *,
        client: httpx.AsyncClient | None = None,
        base_url: str = "https://api.tavily.com",
        timeout_seconds: float = 20.0,
    ) -> None:
        if base_url != "https://api.tavily.com":
            raise ValueError("Tavily endpoint must match the approved HTTPS host")
        if not 0 < timeout_seconds <= 60:
            raise ValueError("Tavily timeout is out of bounds")
        self.api_key = api_key
        self.base_url = base_url
        self.timeout_seconds = timeout_seconds
        self._client = client or httpx.AsyncClient(
            timeout=httpx.Timeout(timeout_seconds),
            follow_redirects=False,
            headers={"Accept": "application/json", "User-Agent": "argos-dcg/0.1"},
        )
        self._owns_client = client is None

    @property
    def name(self) -> str:
        return "tavily"

    async def aclose(self) -> None:
        if self._owns_client:
            await self._client.aclose()

    async def search(self, query: EvidenceQuery) -> Sequence[EvidenceCandidate]:
        terms = " ".join(query.terms)[:1000]
        search_text = f"{query.market} {query.exchange.value} {terms}".strip()
        try:
            response = await self._client.post(
                f"{self.base_url}/search",
                headers={"Authorization": f"Bearer {self.api_key.get_secret_value()}"},
                json={
                    "query": search_text,
                    "search_depth": "basic",
                    "max_results": query.maximum_results,
                    "topic": "finance",
                    "start_date": query.start.date().isoformat(),
                    "end_date": query.end.date().isoformat(),
                    "include_answer": False,
                    "include_raw_content": False,
                    "include_images": False,
                    "include_favicon": False,
                    "auto_parameters": False,
                },
                timeout=self.timeout_seconds,
            )
        except httpx.TimeoutException as error:
            raise ArgosError(
                ErrorCategory.TIMEOUT, "evidence search timed out", retryable=True
            ) from error
        except httpx.TransportError as error:
            raise ArgosError(
                ErrorCategory.TRANSIENT_PROVIDER,
                "evidence search transport failed",
                retryable=True,
            ) from error
        if len(response.content) > 2_000_000:
            raise ArgosError(ErrorCategory.INVALID_RESPONSE, "evidence response is too large")
        if response.status_code == 429:
            raise ArgosError(
                ErrorCategory.RATE_LIMITED,
                "evidence search rate limit reached",
                retryable=True,
            )
        if response.status_code in {401, 403, 432, 433}:
            raise ArgosError(ErrorCategory.AUTHENTICATION, "evidence search is not authorized")
        if 500 <= response.status_code < 600:
            raise ArgosError(
                ErrorCategory.TRANSIENT_PROVIDER,
                "evidence search is unavailable",
                retryable=True,
            )
        if response.status_code >= 400:
            raise ArgosError(ErrorCategory.PERMANENT_PROVIDER, "evidence search was rejected")
        try:
            decoded = response.json()
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise ArgosError(
                ErrorCategory.INVALID_RESPONSE, "evidence search returned invalid JSON"
            ) from error
        if not isinstance(decoded, dict) or not isinstance(decoded.get("results"), list):
            raise ArgosError(ErrorCategory.INVALID_RESPONSE, "evidence result schema is invalid")
        if len(decoded["results"]) > 20:
            raise ArgosError(ErrorCategory.INVALID_RESPONSE, "evidence result list is too large")

        retrieved_at = datetime.now(UTC)
        candidates: list[EvidenceCandidate] = []
        for raw in decoded["results"][: query.maximum_results]:
            if not isinstance(raw, dict):
                continue
            title = raw.get("title")
            url = raw.get("url")
            content = raw.get("content")
            if (
                not isinstance(title, str)
                or not title.strip()
                or not isinstance(url, str)
                or not url.strip()
                or not isinstance(content, str)
                or not content.strip()
            ):
                continue
            published_at = self._optional_time(raw.get("published_date"))
            try:
                candidates.append(
                    EvidenceCandidate(
                        source_class=EvidenceSourceClass.MEDIA,
                        source_name="Tavily Search",
                        title=title[:500],
                        canonical_url=url,
                        published_at=published_at,
                        retrieved_at=retrieved_at,
                        excerpt=content[:4000],
                    )
                )
            except ValidationError:
                continue
        return tuple(candidates)

    @staticmethod
    def _optional_time(value: Any) -> datetime | None:
        if not isinstance(value, str) or not value or len(value) > 50:
            return None
        try:
            result = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
        if result.tzinfo is None:
            result = result.replace(tzinfo=UTC)
        return result.astimezone(UTC)
