"""Evidence research adapters."""

from argos_dcg.adapters.evidence.null import NullEvidenceAdapter
from argos_dcg.adapters.evidence.official import OfficialNoticeAdapter
from argos_dcg.adapters.evidence.tavily import TavilyEvidenceAdapter

__all__ = ["NullEvidenceAdapter", "OfficialNoticeAdapter", "TavilyEvidenceAdapter"]
