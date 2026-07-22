"""Authorized immutable report read, export and comparison services."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import Field

from argos_dcg.domain.errors import DataIntegrityError
from argos_dcg.domain.models import (
    Action,
    AnalysisReport,
    AnalysisStatus,
    ExchangeId,
    ProviderId,
    StrictFrozenModel,
    UserIdentity,
)
from argos_dcg.ports.repositories import Repository
from argos_dcg.security.authorization import AuthorizationPolicy


class ReportFormat(StrEnum):
    MARKDOWN = "markdown"
    JSON = "json"


class ExportedReport(StrictFrozenModel):
    report_id: str
    version_id: str
    media_type: str
    filename: str
    content: bytes = Field(max_length=500000)


class ReportDiff(StrictFrozenModel):
    left_version_id: str
    right_version_id: str
    status_changed: bool
    score_changed: bool
    algorithm_changed: bool
    policy_changed: bool
    provider_changed: bool
    confidence_changed: bool
    evidence_added: tuple[str, ...]
    evidence_removed: tuple[str, ...]
    limitation_changed: bool


class ReportService:
    def __init__(self, repository: Repository, authorization: AuthorizationPolicy) -> None:
        self.repository = repository
        self.authorization = authorization

    def get(self, version_id: str, actor: UserIdentity) -> AnalysisReport:
        self.authorization.require(actor, Action.VIEW_REPORTS)
        report = self.repository.get_report(version_id)
        if report is None:
            raise DataIntegrityError("report version does not exist")
        return report

    def list(
        self,
        actor: UserIdentity,
        *,
        event_id: str | None = None,
        exchange: ExchangeId | None = None,
        market: str | None = None,
        status: AnalysisStatus | None = None,
        provider: ProviderId | None = None,
        created_from: datetime | None = None,
        created_to: datetime | None = None,
        limit: int = 100,
    ) -> tuple[AnalysisReport, ...]:
        self.authorization.require(actor, Action.VIEW_REPORTS)
        if not 1 <= limit <= 1000:
            raise ValueError("report query limit is out of bounds")
        if created_from is not None and created_to is not None and created_from >= created_to:
            raise ValueError("report created interval must be ordered")
        candidates = self.repository.list_reports(
            event_id=event_id,
            limit=1000
            if any((exchange, market, status, provider, created_from, created_to))
            else limit,
        )
        filtered = (
            item
            for item in candidates
            if (exchange is None or item.draft.exchange is exchange)
            and (market is None or item.draft.market == market)
            and (status is None or item.draft.status is status)
            and (provider is None or item.draft.attribution.llm_provider is provider)
            and (created_from is None or item.created_at >= created_from)
            and (created_to is None or item.created_at < created_to)
        )
        return tuple(item for _, item in zip(range(limit), filtered, strict=False))

    def export(self, version_id: str, format: ReportFormat, actor: UserIdentity) -> ExportedReport:
        self.authorization.require(actor, Action.EXPORT_REPORT)
        report = self.repository.get_report(version_id)
        if report is None:
            raise DataIntegrityError("report version does not exist")
        if format is ReportFormat.MARKDOWN:
            content = report.markdown.encode()
            suffix = "md"
            media_type = "text/markdown; charset=utf-8"
        else:
            content = report.canonical_json.encode()
            suffix = "json"
            media_type = "application/json"
        return ExportedReport(
            report_id=report.report_id,
            version_id=report.version_id,
            media_type=media_type,
            filename=f"argos-{report.report_id.replace(':', '-')}-v{report.version}.{suffix}",
            content=content,
        )

    def compare(
        self, left_version_id: str, right_version_id: str, actor: UserIdentity
    ) -> ReportDiff:
        left = self.get(left_version_id, actor)
        right = self.get(right_version_id, actor)
        if left.report_id != right.report_id:
            raise DataIntegrityError("report comparison requires versions of one report")
        left_evidence = {item.evidence_id for item in left.draft.evidence}
        right_evidence = {item.evidence_id for item in right.draft.evidence}
        return ReportDiff(
            left_version_id=left.version_id,
            right_version_id=right.version_id,
            status_changed=left.draft.status is not right.draft.status,
            score_changed=left.draft.score != right.draft.score,
            algorithm_changed=(
                left.draft.attribution.algorithm_version
                != right.draft.attribution.algorithm_version
            ),
            policy_changed=(
                left.draft.attribution.policy_hash != right.draft.attribution.policy_hash
            ),
            provider_changed=(
                left.draft.attribution.llm_provider != right.draft.attribution.llm_provider
                or left.draft.attribution.llm_model != right.draft.attribution.llm_model
            ),
            confidence_changed=left.draft.confidence != right.draft.confidence,
            evidence_added=tuple(sorted(right_evidence - left_evidence)),
            evidence_removed=tuple(sorted(left_evidence - right_evidence)),
            limitation_changed=left.draft.limitations != right.draft.limitations,
        )
