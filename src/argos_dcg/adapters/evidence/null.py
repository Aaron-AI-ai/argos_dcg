"""Explicit no-search degraded adapter."""

from __future__ import annotations

from collections.abc import Sequence

from argos_dcg.domain.models import EvidenceCandidate
from argos_dcg.ports.evidence import EvidenceQuery


class NullEvidenceAdapter:
    @property
    def name(self) -> str:
        return "null-evidence"

    async def search(self, query: EvidenceQuery) -> Sequence[EvidenceCandidate]:
        return ()
