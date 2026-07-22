from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from argos_dcg.application.analysis import AnalysisService
from argos_dcg.application.contracts import AnalyzeCommand
from argos_dcg.application.evidence import EvidenceService
from argos_dcg.application.provider_router import RouterAttempt, RoutingResult
from argos_dcg.domain.models import (
    AnalysisStatus,
    AnomalyEvent,
    CandidateSeverity,
    EvidenceCandidate,
    EvidenceSourceClass,
    ExchangeId,
    FeatureName,
    FeatureValue,
    FeatureVector,
    JobKind,
    Judgement,
    ProviderId,
    TimeInterval,
)
from argos_dcg.ports.evidence import EvidenceQuery


class FixedClock:
    def __init__(self, now: datetime) -> None:
        self.value = now

    def now(self) -> datetime:
        return self.value


class SuccessfulRouter:
    def __init__(self, now: datetime) -> None:
        self.now = now

    async def route(
        self,
        request: object,
        *,
        preferred: object = None,
        provider_order: object = (),
    ) -> RoutingResult:
        event_id = request.event_id
        judgement = Judgement(
            judgement_id="judgement:pipeline",
            event_id=event_id,
            proposed_status=AnalysisStatus.SUSPICIOUS,
            confidence=Decimal("0.9"),
            rationale="multiple deterministic signals",
            hypotheses=("notice-driven flow",),
            evidence_queries=("USDT notice",),
            provider=ProviderId.OPENAI,
            model="test-model",
            attempt_index=1,
            created_at=self.now,
        )
        return RoutingResult(
            judgement=judgement,
            attempts=(RouterAttempt(provider=ProviderId.OPENAI, model="test-model", success=True),),
        )


class FailingRouter:
    async def route(
        self,
        request: object,
        *,
        preferred: object = None,
        provider_order: object = (),
    ) -> RoutingResult:
        return RoutingResult(
            judgement=None,
            attempts=(
                RouterAttempt(
                    provider=ProviderId.OPENAI,
                    model="test-model",
                    success=False,
                    error_category="timeout",
                ),
            ),
        )


class FakeEvidence:
    @property
    def name(self) -> str:
        return "fake-evidence"

    async def search(self, query: EvidenceQuery) -> tuple[EvidenceCandidate, ...]:
        return (
            EvidenceCandidate(
                source_class=EvidenceSourceClass.EXCHANGE,
                source_name="Official Exchange",
                title="USDT notice",
                canonical_url="https://example.com/notices/usdt",
                published_at=query.start + timedelta(hours=1),
                retrieved_at=query.end,
                excerpt="official notice content",
            ),
        )


def _seed_candidate(repository: object, now: datetime) -> AnomalyEvent:
    current = TimeInterval(start=now - timedelta(minutes=5), end=now)
    baseline = TimeInterval(start=now - timedelta(minutes=65), end=current.start)
    features = tuple(
        FeatureValue(
            name=name,
            raw_value=Decimal("0.9"),
            severity=Decimal("0.9"),
            available=True,
            contribution=Decimal("0.1"),
        )
        for name in FeatureName
    )
    vector = FeatureVector(
        feature_vector_id="fv:pipeline",
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        evaluation_at=now,
        current=current,
        baseline=baseline,
        features=features,
        available_weight=Decimal("1"),
        score=Decimal("0.9"),
        algorithm_version="v1",
        policy_hash="c" * 64,
    )
    event = AnomalyEvent(
        event_id="event:pipeline",
        feature_vector_id=vector.feature_vector_id,
        exchange=vector.exchange,
        market=vector.market,
        evaluation_at=now,
        score=Decimal("0.9"),
        threshold=Decimal("0.65"),
        candidate_severity=CandidateSeverity.HIGH,
        created_at=now,
    )
    repository.save_feature_vector(vector)
    repository.save_event(event)
    return event


@pytest.mark.asyncio
@pytest.mark.integration
async def test_normal_analysis_pipeline_persists_lineage(
    repository: object, fixed_now: datetime
) -> None:
    event = _seed_candidate(repository, fixed_now)
    service = AnalysisService(
        repository,
        SuccessfulRouter(fixed_now),
        EvidenceService((FakeEvidence(),)),
        clock=FixedClock(fixed_now),
    )
    job = repository.enqueue_job(
        kind=JobKind.ANALYSIS,
        command={"event_id": event.event_id},
        idempotency_key="analysis:pipeline-provider-attempt",
        correlation_id="corr:pipeline",
        maximum_attempts=3,
        now=fixed_now,
    )
    result = await service.analyze(
        AnalyzeCommand(
            event_id=event.event_id,
            correlation_id="corr:pipeline",
            job_id=job.job_id,
        )
    )
    report = repository.get_report(result.report_version_id)
    assert result.status is AnalysisStatus.SUSPICIOUS
    assert report is not None and report.draft.status is AnalysisStatus.SUSPICIOUS
    assert len(repository.list_judgements(event.event_id)) == 1
    assert len(repository.list_evidence(event.event_id)) == 1
    attempts = repository.list_provider_attempts()
    assert len(attempts) == 1 and attempts[0].job_id == job.job_id
    assert repository.get_event(event.event_id).status is AnalysisStatus.SUSPICIOUS
    assert "# Argos DCG 분석 보고서" in report.markdown


@pytest.mark.asyncio
@pytest.mark.integration
async def test_degraded_pipeline_still_creates_report(
    repository: object, fixed_now: datetime
) -> None:
    event = _seed_candidate(repository, fixed_now)
    service = AnalysisService(
        repository,
        FailingRouter(),
        EvidenceService(()),
        clock=FixedClock(fixed_now),
    )
    result = await service.analyze(
        AnalyzeCommand(event_id=event.event_id, correlation_id="corr:degraded")
    )
    report = repository.get_report(result.report_version_id)
    assert result.degraded
    assert report is not None and report.draft.status is AnalysisStatus.ANALYSIS_FAILED
