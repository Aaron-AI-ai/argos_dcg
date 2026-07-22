from __future__ import annotations

from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest

from argos_dcg.domain.errors import DomainValidationError
from argos_dcg.domain.models import (
    AnalysisStatus,
    AnomalyEvent,
    CandidateSeverity,
    Evidence,
    EvidenceSourceClass,
    EvidenceSupport,
    ExchangeId,
    FactStatement,
    FeatureName,
    FeatureValue,
    FeatureVector,
    Judgement,
    ProviderId,
    TimeInterval,
)
from argos_dcg.domain.reporting import (
    AnalysisBundle,
    ReportPolicy,
    ReportRenderer,
    canonicalize_url,
)


def _bundle() -> AnalysisBundle:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    current = TimeInterval(start=now - timedelta(minutes=5), end=now)
    baseline = TimeInterval(start=now - timedelta(minutes=65), end=current.start)
    features = tuple(
        FeatureValue(
            name=name,
            raw_value=Decimal("0.8"),
            severity=Decimal("0.8"),
            available=True,
            contribution=Decimal("0.1"),
        )
        for name in FeatureName
    )
    vector = FeatureVector(
        feature_vector_id="fv:test",
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        evaluation_at=now,
        current=current,
        baseline=baseline,
        features=features,
        available_weight=Decimal("1"),
        score=Decimal("0.8"),
        algorithm_version="v1",
        policy_hash="a" * 64,
    )
    event = AnomalyEvent(
        event_id="event:test",
        feature_vector_id=vector.feature_vector_id,
        exchange=vector.exchange,
        market=vector.market,
        evaluation_at=now,
        score=Decimal("0.8"),
        threshold=Decimal("0.65"),
        candidate_severity=CandidateSeverity.HIGH,
        created_at=now,
    )
    evidence = Evidence(
        evidence_id="evidence:test",
        event_id=event.event_id,
        source_class=EvidenceSourceClass.EXCHANGE,
        source_name="Exchange",
        title="Notice",
        canonical_url="https://example.com/notice",
        retrieved_at=now,
        excerpt="[UNTRUSTED] Notice text",
        content_hash="b" * 64,
        supports=EvidenceSupport.CONTEXT,
    )
    judgement = Judgement(
        judgement_id="judgement:test",
        event_id=event.event_id,
        proposed_status=AnalysisStatus.SUSPICIOUS,
        confidence=Decimal("0.8"),
        rationale="coincident signals",
        hypotheses=("possible notice effect",),
        provider=ProviderId.OPENAI,
        model="test",
        attempt_index=1,
        created_at=now,
    )
    return AnalysisBundle(
        event=event,
        features=vector,
        judgement=judgement,
        evidence=(evidence,),
        facts=(
            FactStatement(text="notice exists", evidence_ids=frozenset({evidence.evidence_id})),
        ),
        limitations=("public data only",),
    )


def test_report_markdown_and_json_share_one_draft() -> None:
    draft = ReportPolicy().compose(_bundle())
    renderer = ReportRenderer()
    markdown = renderer.render_markdown(draft)
    encoded = renderer.render_json(draft)
    assert draft.status is AnalysisStatus.SUSPICIOUS
    assert "[evidence:test]" in markdown
    assert type(draft).model_validate_json(encoded) == draft


def test_missing_citation_rejects_report() -> None:
    bundle = _bundle()
    invalid = AnalysisBundle(
        event=bundle.event,
        features=bundle.features,
        judgement=bundle.judgement,
        evidence=bundle.evidence,
        facts=(FactStatement(text="bad", evidence_ids=frozenset({"evidence:missing"})),),
    )
    with pytest.raises(DomainValidationError, match="missing evidence"):
        ReportPolicy().compose(invalid)


def test_url_canonicalization_is_idempotent() -> None:
    once = canonicalize_url("https://EXAMPLE.com:443/a?b=2&a=1#fragment")
    assert canonicalize_url(once) == once == "https://example.com/a?a=1&b=2"
