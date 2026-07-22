"""Upbit Korea public quotation adapter."""

from __future__ import annotations

from collections.abc import Sequence

import httpx

from argos_dcg.adapters.exchanges.base import QuotationV1Adapter
from argos_dcg.domain.models import EvidenceCandidate, ExchangeId
from argos_dcg.ports.exchanges import NoticeQuery


class UpbitAdapter(QuotationV1Adapter):
    def __init__(
        self,
        *,
        client: httpx.AsyncClient | None = None,
        base_url: str = "https://api.upbit.com",
        timeout_seconds: float = 10.0,
    ) -> None:
        super().__init__(
            exchange=ExchangeId.UPBIT,
            base_url=base_url,
            client=client,
            timeout_seconds=timeout_seconds,
        )

    async def search_notices(self, query: NoticeQuery) -> Sequence[EvidenceCandidate]:
        # Upbit's public Quotation API currently exposes no supported notice endpoint.
        return ()
