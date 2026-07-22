"""Official exchange-notice evidence adapter."""

from __future__ import annotations

from collections.abc import Sequence

from argos_dcg.domain.models import EvidenceCandidate
from argos_dcg.ports.evidence import EvidenceQuery
from argos_dcg.ports.exchanges import ExchangeGateway, NoticeQuery


class OfficialNoticeAdapter:
    def __init__(self, gateway: ExchangeGateway) -> None:
        self.gateway = gateway

    @property
    def name(self) -> str:
        return f"{self.gateway.exchange.value}-official-notices"

    async def search(self, query: EvidenceQuery) -> Sequence[EvidenceCandidate]:
        if query.exchange is not self.gateway.exchange:
            return ()
        return await self.gateway.search_notices(
            NoticeQuery(
                market=query.market,
                start=query.start,
                end=query.end,
                terms=query.terms,
            )
        )
