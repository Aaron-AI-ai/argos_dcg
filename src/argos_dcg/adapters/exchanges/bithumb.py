"""Bithumb public market-data and notice adapter."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Any

import httpx

from argos_dcg.adapters.exchanges.base import (
    QuotationV1Adapter,
    _array,
    _object,
    _utc_text,
    typed_provider_response,
)
from argos_dcg.domain.models import EvidenceCandidate, EvidenceSourceClass, ExchangeId
from argos_dcg.ports.exchanges import NoticeQuery


class BithumbAdapter(QuotationV1Adapter):
    def __init__(
        self,
        *,
        client: httpx.AsyncClient | None = None,
        base_url: str = "https://api.bithumb.com",
        timeout_seconds: float = 10.0,
    ) -> None:
        super().__init__(
            exchange=ExchangeId.BITHUMB,
            base_url=base_url,
            client=client,
            timeout_seconds=timeout_seconds,
        )

    def _market_parameters(self) -> dict[str, Any]:
        return {"isDetails": "false"}

    @typed_provider_response
    async def search_notices(self, query: NoticeQuery) -> Sequence[EvidenceCandidate]:
        payload = _array(await self._get_json("/v1/notices", {"count": 20}), maximum=20)
        results: list[EvidenceCandidate] = []
        terms = tuple(term.casefold() for term in (*query.terms, query.market.split("-")[1]))
        for raw in payload:
            item = _object(raw)
            title = str(item.get("title", "")).strip()
            url = str(item.get("url") or item.get("notice_url") or "").strip()
            published_raw = item.get("published_at") or item.get("created_at")
            if not title or not url.startswith("https://") or not published_raw:
                continue
            published = _utc_text(published_raw)
            if not query.start <= published <= query.end:
                continue
            if terms and not any(term in title.casefold() for term in terms):
                continue
            excerpt = str(item.get("summary") or item.get("content") or title)[:4000]
            results.append(
                EvidenceCandidate(
                    source_class=EvidenceSourceClass.EXCHANGE,
                    source_name="Bithumb",
                    title=title[:500],
                    canonical_url=url,
                    published_at=published,
                    retrieved_at=datetime.now(UTC),
                    excerpt=excerpt,
                )
            )
        return tuple(results)
