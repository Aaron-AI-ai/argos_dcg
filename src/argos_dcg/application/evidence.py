"""Evidence research, canonicalization and untrusted-content boundary."""

from __future__ import annotations

import hashlib
from collections.abc import Sequence

from pydantic import Field

from argos_dcg.domain.errors import ArgosError, DomainValidationError
from argos_dcg.domain.models import (
    Evidence,
    EvidenceCandidate,
    EvidenceSupport,
    StrictFrozenModel,
)
from argos_dcg.domain.reporting import canonicalize_url, normalized_content_hash
from argos_dcg.ports.evidence import EvidenceQuery, EvidenceSearchGateway

UNTRUSTED_PREFIX = "[UNTRUSTED SOURCE CONTENT] "


class EvidenceResearchResult(StrictFrozenModel):
    evidence: tuple[Evidence, ...]
    degraded: bool
    source_failures: tuple[str, ...] = Field(default_factory=tuple, max_length=20)


class EvidenceService:
    def __init__(self, sources: Sequence[EvidenceSearchGateway]) -> None:
        if len(sources) > 10:
            raise ValueError("evidence source count is out of bounds")
        self.sources = tuple(sources)

    async def research(self, event_id: str, query: EvidenceQuery) -> EvidenceResearchResult:
        collected: list[EvidenceCandidate] = []
        failures: list[str] = []
        for source in self.sources:
            try:
                collected.extend(await source.search(query))
            except ArgosError as error:
                failures.append(f"{source.name}:{error.category.value}")

        evidence: list[Evidence] = []
        seen: set[tuple[str, str]] = set()
        for candidate in collected:
            try:
                url = canonicalize_url(str(candidate.canonical_url))
            except DomainValidationError:
                continue
            excerpt = " ".join(candidate.excerpt.split())[:3900]
            content_hash = normalized_content_hash(excerpt)
            key = (url, content_hash)
            if key in seen:
                continue
            seen.add(key)
            identity = hashlib.sha256(f"{event_id}|{url}|{content_hash}".encode()).hexdigest()[:32]
            evidence.append(
                Evidence(
                    evidence_id=f"evidence:{identity}",
                    event_id=event_id,
                    source_class=candidate.source_class,
                    source_name=candidate.source_name,
                    title=candidate.title,
                    canonical_url=url,
                    published_at=candidate.published_at,
                    retrieved_at=candidate.retrieved_at,
                    excerpt=f"{UNTRUSTED_PREFIX}{excerpt}",
                    content_hash=content_hash,
                    supports=EvidenceSupport.CONTEXT,
                )
            )
            if len(evidence) >= query.maximum_results:
                break
        return EvidenceResearchResult(
            evidence=tuple(evidence),
            degraded=bool(failures) or not evidence,
            source_failures=tuple(failures),
        )
