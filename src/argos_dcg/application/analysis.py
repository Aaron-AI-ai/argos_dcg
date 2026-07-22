"""Deterministic detection, AI judgement, evidence and report orchestration."""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta
from decimal import Decimal

from pydantic import Field

from argos_dcg.application.contracts import AnalyzeCommand, Clock, ScanCommand, SystemClock
from argos_dcg.application.evidence import EvidenceService
from argos_dcg.application.provider_router import ProviderRouter, RoutingResult
from argos_dcg.domain.analytics import AnomalyDetector, DetectionPolicy, FeatureEngine
from argos_dcg.domain.errors import DataIntegrityError, ErrorCategory
from argos_dcg.domain.models import (
    AnalysisStatus,
    AuditResult,
    Evidence,
    ExchangeId,
    FactStatement,
    FeatureVector,
    ProviderAttempt,
    ProviderId,
    ProviderOutcome,
    StrictFrozenModel,
)
from argos_dcg.domain.reporting import AnalysisBundle, ReportPolicy, ReportRenderer
from argos_dcg.domain.validation import Decimal01, Identifier
from argos_dcg.ports.evidence import EvidenceQuery
from argos_dcg.ports.llm import JudgementRequest
from argos_dcg.ports.repositories import Repository
from argos_dcg.settings import DetectionSettings


class ScanResult(StrictFrozenModel):
    feature_vector_id: Identifier
    score: Decimal01 | None
    event_id: Identifier | None = None
    candidate: bool


class AnalysisResult(StrictFrozenModel):
    event_id: Identifier
    status: AnalysisStatus
    report_version_id: Identifier
    provider: ProviderId | None = None
    degraded: bool
    attempt_categories: tuple[str, ...] = Field(default_factory=tuple, max_length=14)


class AnalysisService:
    def __init__(
        self,
        repository: Repository,
        router: ProviderRouter,
        evidence_service: EvidenceService,
        *,
        detection: DetectionSettings | None = None,
        evidence_results: int = 5,
        clock: Clock | None = None,
        feature_engine: FeatureEngine | None = None,
        detector: AnomalyDetector | None = None,
        report_policy: ReportPolicy | None = None,
        report_renderer: ReportRenderer | None = None,
    ) -> None:
        if not 1 <= evidence_results <= 10:
            raise ValueError("evidence result bound is invalid")
        self.repository = repository
        self.router = router
        self.evidence_service = evidence_service
        self.detection = detection or DetectionSettings()
        self.evidence_results = evidence_results
        self.clock = clock or SystemClock()
        self.feature_engine = feature_engine or FeatureEngine()
        self.detector = detector or AnomalyDetector()
        self.report_policy = report_policy or ReportPolicy()
        self.report_renderer = report_renderer or ReportRenderer()

    def _policy(self) -> DetectionPolicy:
        return DetectionPolicy(
            minimum_baseline_observations=self.detection.minimum_baseline_observations,
            minimum_available_weight=self.detection.minimum_available_weight,
            candidate_threshold=self.detection.candidate_threshold,
            high_threshold=self.detection.high_threshold,
        )

    async def scan(self, command: ScanCommand) -> ScanResult:
        baseline_start = command.evaluation_at - timedelta(
            minutes=(self.detection.baseline_window_minutes + self.detection.current_window_minutes)
        )
        window = self.repository.load_window(
            command.exchange,
            command.market,
            baseline_start,
            command.evaluation_at,
            current_window_minutes=self.detection.current_window_minutes,
        )
        reference_rows = self.repository.dashboard_tickers(
            exchanges=tuple(ExchangeId),
            markets=(command.market,),
            start=window.current.start,
            end=command.evaluation_at + timedelta(microseconds=1),
            limit=100,
        )
        latest: dict[str, tuple[datetime, Decimal]] = {}
        for ticker in reference_rows:
            previous = latest.get(ticker.exchange.value)
            if previous is None or ticker.captured_at > previous[0]:
                latest[ticker.exchange.value] = (ticker.captured_at, ticker.last_price)
        vector = self.feature_engine.calculate(
            window,
            self._policy(),
            reference_prices=tuple(value[1] for value in latest.values()),
        )
        self.repository.save_feature_vector(vector)
        event = self.detector.detect(vector, self._policy())
        if event is not None:
            self.repository.save_event(event)
        self.repository.append_audit(
            actor="worker",
            action="analysis.scan",
            resource=f"{command.exchange.value}:{command.market}",
            result=AuditResult.SUCCEEDED.value,
            correlation_id=command.correlation_id,
            occurred_at=self.clock.now(),
            detail={
                "feature_vector_id": vector.feature_vector_id,
                "candidate": event is not None,
                "event_id": event.event_id if event else None,
            },
        )
        return ScanResult(
            feature_vector_id=vector.feature_vector_id,
            score=vector.score,
            event_id=event.event_id if event else None,
            candidate=event is not None,
        )

    async def analyze(
        self,
        command: AnalyzeCommand,
        *,
        preferred: tuple[ProviderId, str] | None = None,
        provider_order: tuple[tuple[ProviderId, str], ...] = (),
    ) -> AnalysisResult:
        event = self.repository.get_event(command.event_id)
        if event is None:
            raise DataIntegrityError("analysis event does not exist")
        vector = self.repository.get_feature_vector(event.feature_vector_id)
        if vector is None:
            raise DataIntegrityError("analysis feature vector does not exist")

        request = self._judgement_request(event.event_id, vector)
        routing = await self.router.route(
            request,
            preferred=preferred,
            provider_order=provider_order,
        )
        self._persist_provider_attempts(command.job_id, routing)
        if routing.judgement is not None:
            self.repository.add_judgement(routing.judgement)

        terms = routing.judgement.evidence_queries if routing.judgement else (event.market,)
        evidence_result = await self.evidence_service.research(
            event.event_id,
            EvidenceQuery(
                exchange=event.exchange,
                market=event.market,
                start=event.evaluation_at - timedelta(hours=6),
                end=event.evaluation_at + timedelta(hours=2),
                terms=terms,
                maximum_results=self.evidence_results,
            ),
        )
        if evidence_result.evidence:
            self.repository.add_evidence(evidence_result.evidence)
        facts = self._source_facts(evidence_result.evidence)
        limitations = self._limitations(routing, evidence_result.source_failures)
        draft = self.report_policy.compose(
            AnalysisBundle(
                event=event,
                features=vector,
                judgement=routing.judgement,
                evidence=evidence_result.evidence,
                facts=facts,
                limitations=limitations,
                required_input_quality_available=(
                    vector.available_weight >= self.detection.minimum_available_weight
                ),
            )
        )
        version = self.repository.next_report_version(event.event_id)
        report_id_hash = hashlib.sha256(event.event_id.encode()).hexdigest()[:32]
        report = self.report_renderer.make_report(
            draft,
            report_id=f"report:{report_id_hash}",
            version_id=f"report-version:{uuid.uuid4().hex}",
            version=version,
            created_at=self.clock.now(),
            actor=command.actor,
        )
        self.repository.add_report(report)
        self.repository.append_audit(
            actor=command.actor,
            action="analysis.report.create",
            resource=report.version_id,
            result=AuditResult.SUCCEEDED.value,
            correlation_id=command.correlation_id,
            occurred_at=self.clock.now(),
            detail={
                "event_id": event.event_id,
                "version": version,
                "status": draft.status.value,
                "provider": routing.judgement.provider.value
                if routing.judgement is not None
                else None,
            },
        )
        categories = tuple(
            item.error_category.value
            for item in routing.attempts
            if item.error_category is not None
        )
        return AnalysisResult(
            event_id=event.event_id,
            status=draft.status,
            report_version_id=report.version_id,
            provider=routing.judgement.provider if routing.judgement else None,
            degraded=evidence_result.degraded or routing.judgement is None,
            attempt_categories=categories,
        )

    def _persist_provider_attempts(self, job_id: str | None, routing: RoutingResult) -> None:
        if job_id is None:
            return
        outcomes = {
            ErrorCategory.TIMEOUT: ProviderOutcome.TIMEOUT,
            ErrorCategory.RATE_LIMITED: ProviderOutcome.RATE_LIMITED,
            ErrorCategory.INVALID_RESPONSE: ProviderOutcome.INVALID_RESPONSE,
        }
        for attempt in routing.attempts:
            if attempt.success:
                outcome = ProviderOutcome.SUCCESS
            elif attempt.error_category is not None:
                outcome = outcomes.get(
                    attempt.error_category,
                    ProviderOutcome.PROVIDER_ERROR,
                )
            else:
                outcome = ProviderOutcome.PROVIDER_ERROR
            self.repository.save_provider_attempt(
                ProviderAttempt(
                    attempt_id=f"provider-attempt:{uuid.uuid4().hex}",
                    job_id=job_id,
                    provider=attempt.provider.value,
                    model=attempt.model,
                    started_at=attempt.started_at,
                    finished_at=attempt.finished_at,
                    outcome=outcome,
                    retry_after_seconds=attempt.retry_after_seconds,
                    redacted_detail=(
                        attempt.error_category.value if attempt.error_category is not None else ""
                    ),
                )
            )

    @staticmethod
    def _judgement_request(event_id: str, vector: FeatureVector) -> JudgementRequest:
        return JudgementRequest(
            event_id=event_id,
            market=vector.market,
            deterministic_context={
                "score": str(vector.score),
                "available_weight": str(vector.available_weight),
                "algorithm_version": vector.algorithm_version,
                "policy_hash": vector.policy_hash,
                "current": vector.current.model_dump(mode="json"),
                "baseline": vector.baseline.model_dump(mode="json"),
                "features": [item.model_dump(mode="json") for item in vector.features],
            },
            quality_flags=tuple(
                sorted(
                    {flag.value for feature in vector.features for flag in feature.quality_flags}
                )
            ),
        )

    @staticmethod
    def _source_facts(evidence: tuple[Evidence, ...]) -> tuple[FactStatement, ...]:
        return tuple(
            FactStatement(
                text=f"{item.source_name} 출처에 '{item.title}' 자료가 게시되어 있습니다.",
                evidence_ids=frozenset({item.evidence_id}),
            )
            for item in evidence
        )

    @staticmethod
    def _limitations(routing: RoutingResult, evidence_failures: tuple[str, ...]) -> tuple[str, ...]:
        values = ["공개 시장 데이터만 사용하므로 거래 주체의 의도를 확인할 수 없습니다."]
        failed = [item for item in routing.attempts if not item.success]
        if failed:
            values.append("일부 AI 공급자 시도가 실패하여 fallback 결과를 사용했습니다.")
        if routing.judgement is None:
            values.append("유효한 AI 판정을 얻지 못해 결정적 분석만 보존했습니다.")
        if evidence_failures:
            values.append("일부 근거 검색 공급자가 실패했습니다.")
        return tuple(values)
