from __future__ import annotations

import base64
from datetime import datetime, timedelta
from decimal import Decimal
from typing import Any, cast

import pytest
from pydantic import SecretStr

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.application.contracts import DashboardQuery
from argos_dcg.application.health import HealthService
from argos_dcg.application.queries import QueryService
from argos_dcg.application.reporting import ReportFormat, ReportService
from argos_dcg.domain.errors import DataIntegrityError
from argos_dcg.domain.models import (
    AnalysisReport,
    AnalysisStatus,
    ExchangeId,
    OrderBookLevel,
    OrderBookSnapshot,
    ProviderAttempt,
    ProviderId,
    ProviderOutcome,
    TickerSnapshot,
    UserIdentity,
)
from argos_dcg.domain.reporting import ReportPolicy, ReportRenderer
from argos_dcg.security.authorization import AuthorizationPolicy
from argos_dcg.settings import AppSettings, LLMProviderDescriptor
from tests.integration.test_analysis_pipeline import _seed_candidate
from tests.unit.test_reporting import _bundle


class FixedClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


def _admin(now: datetime) -> UserIdentity:
    return UserIdentity(
        subject="admin:reads",
        groups=frozenset({"argos-admin"}),
        authenticated_at=now,
        provider="test",
    )


def test_query_dashboard_event_detail_and_operations(
    repository: SQLiteRepository, fixed_now: datetime
) -> None:
    actor = _admin(fixed_now)
    service = QueryService(
        repository,
        AuthorizationPolicy(),
        clock=FixedClock(fixed_now),
        freshness_seconds=180,
    )
    query = DashboardQuery(
        exchanges=(ExchangeId.UPBIT,),
        markets=("KRW-USDT",),
        start=fixed_now - timedelta(hours=1),
        end=fixed_now + timedelta(seconds=1),
    )
    assert service.dashboard(query, actor).freshness == "no_data"
    repository.add_tickers(
        (
            TickerSnapshot(
                exchange=ExchangeId.UPBIT,
                market="KRW-USDT",
                captured_at=fixed_now - timedelta(minutes=1),
                last_price=Decimal("1400"),
                accumulated_volume=Decimal("25"),
                change_rate=Decimal("0.02"),
            ),
        )
    )
    repository.add_orderbooks(
        (
            OrderBookSnapshot(
                exchange=ExchangeId.UPBIT,
                market="KRW-USDT",
                captured_at=fixed_now - timedelta(seconds=30),
                levels=(
                    OrderBookLevel(
                        ask_price=Decimal("1401"),
                        ask_quantity=Decimal("2"),
                        bid_price=Decimal("1399"),
                        bid_quantity=Decimal("6"),
                    ),
                ),
            ),
        )
    )
    dashboard = service.dashboard(query, actor)
    assert dashboard.freshness == "fresh"
    assert dashboard.orderbook_rows[0]["spread_bps"] > 0
    assert dashboard.orderbook_rows[0]["orderbook_imbalance"] == Decimal("0.5")

    event = _seed_candidate(repository, fixed_now)
    summaries = service.events(actor)
    assert summaries[0].event_id == event.event_id
    detail = service.event_detail(event.event_id, actor)
    assert detail.features.feature_vector_id == event.feature_vector_id
    with pytest.raises(DataIntegrityError, match="does not exist"):
        service.event_detail("event:missing", actor)

    missing = service.operations(actor)
    assert missing.worker_state == "missing" and missing.audit_verified
    repository.set_worker_heartbeat("worker:read", fixed_now)
    assert service.operations(actor).worker_state == "healthy"


class ReportRepository:
    def __init__(self, reports: tuple[AnalysisReport, ...]) -> None:
        self.reports = reports

    def get_report(self, version_id: str) -> AnalysisReport | None:
        return next((item for item in self.reports if item.version_id == version_id), None)

    def list_reports(
        self, *, event_id: str | None = None, limit: int = 100
    ) -> tuple[AnalysisReport, ...]:
        values = tuple(
            item for item in self.reports if event_id is None or item.draft.event_id == event_id
        )
        return values[:limit]


def _report_versions(now: datetime) -> tuple[AnalysisReport, AnalysisReport, AnalysisReport]:
    renderer = ReportRenderer()
    draft = ReportPolicy().compose(_bundle())
    first = renderer.make_report(
        draft,
        report_id="report:shared",
        version_id="report-version:one",
        version=1,
        created_at=now,
        actor="worker",
    )
    changed_attribution = draft.attribution.model_copy(
        update={"algorithm_version": "v2", "policy_hash": "f" * 64, "llm_model": "next"}
    )
    changed = draft.model_copy(
        update={
            "status": AnalysisStatus.INCONCLUSIVE,
            "score": Decimal("0.7"),
            "confidence": Decimal("0.6"),
            "attribution": changed_attribution,
            "evidence": (),
            "limitations": ("changed",),
        }
    )
    second = renderer.make_report(
        changed,
        report_id="report:shared",
        version_id="report-version:two",
        version=2,
        created_at=now + timedelta(minutes=1),
        actor="worker",
    )
    other = renderer.make_report(
        draft,
        report_id="report:other",
        version_id="report-version:other",
        version=1,
        created_at=now,
        actor="worker",
    )
    return first, second, other


def test_report_read_filter_export_and_compare(fixed_now: datetime) -> None:
    reports = _report_versions(fixed_now)
    repository = cast(Any, ReportRepository(reports))
    service = ReportService(repository, AuthorizationPolicy())
    actor = _admin(fixed_now)
    assert service.get(reports[0].version_id, actor) == reports[0]
    with pytest.raises(DataIntegrityError, match="does not exist"):
        service.get("report-version:missing", actor)
    with pytest.raises(ValueError, match="limit"):
        service.list(actor, limit=0)
    with pytest.raises(ValueError, match="interval"):
        service.list(actor, created_from=fixed_now, created_to=fixed_now)
    filtered = service.list(
        actor,
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        status=AnalysisStatus.SUSPICIOUS,
        provider=ProviderId.OPENAI,
        created_from=fixed_now - timedelta(seconds=1),
        created_to=fixed_now + timedelta(seconds=1),
    )
    assert filtered == (reports[0], reports[2])
    markdown = service.export(reports[0].version_id, ReportFormat.MARKDOWN, actor)
    canonical = service.export(reports[0].version_id, ReportFormat.JSON, actor)
    assert markdown.filename.endswith(".md") and canonical.filename.endswith(".json")
    assert markdown.content.startswith(b"# Argos")
    diff = service.compare(reports[0].version_id, reports[1].version_id, actor)
    assert diff.status_changed and diff.score_changed and diff.algorithm_changed
    assert diff.policy_changed and diff.provider_changed and diff.confidence_changed
    assert diff.evidence_removed == ("evidence:test",) and diff.limitation_changed
    with pytest.raises(DataIntegrityError, match="one report"):
        service.compare(reports[0].version_id, reports[2].version_id, actor)


class HealthRepository:
    def __init__(
        self,
        now: datetime,
        attempts: tuple[ProviderAttempt, ...],
        *,
        fail: bool = False,
    ) -> None:
        self.now = now
        self.attempts = attempts
        self.fail = fail

    def health_probe(self) -> dict[str, Any]:
        if self.fail:
            raise OSError("database unavailable")
        return {"ready": True, "schema_version": 1}

    def get_worker_heartbeat(self) -> tuple[str, datetime] | None:
        return ("worker:health", self.now - timedelta(minutes=5))

    def list_provider_attempts(self, *, limit: int = 200) -> tuple[ProviderAttempt, ...]:
        if self.fail:
            raise OSError("database unavailable")
        return self.attempts[:limit]


def _attempt(
    now: datetime, provider: ProviderId, model: str, outcome: ProviderOutcome
) -> ProviderAttempt:
    return ProviderAttempt(
        attempt_id=f"attempt:{provider.value}",
        job_id=f"job:{provider.value}",
        provider=provider.value,
        model=model,
        started_at=now - timedelta(seconds=1),
        finished_at=now,
        outcome=outcome,
        redacted_detail="safe-category",
    )


def test_health_projects_provider_states_and_database_failure(fixed_now: datetime) -> None:
    key = base64.b64encode(bytes(range(32))).decode()
    descriptors = (
        LLMProviderDescriptor(
            provider=ProviderId.OPENAI,
            model="healthy",
            base_url="https://api.openai.com/v1",
        ),
        LLMProviderDescriptor(
            provider=ProviderId.ANTHROPIC,
            model="unavailable",
            base_url="https://api.anthropic.com",
        ),
        LLMProviderDescriptor(
            provider=ProviderId.GEMINI,
            model="degraded",
            base_url="https://generativelanguage.googleapis.com",
        ),
        LLMProviderDescriptor(
            provider=ProviderId.OLLAMA,
            model="configured",
            base_url="http://localhost:11434",
        ),
        LLMProviderDescriptor(
            provider=ProviderId.VLLM,
            model="disabled",
            base_url="http://127.0.0.1:8000/v1",
            enabled=False,
        ),
    )
    settings = AppSettings(
        encryption_key=SecretStr(key),
        provider_catalog=descriptors,
    )
    attempts = (
        _attempt(fixed_now, ProviderId.OPENAI, "healthy", ProviderOutcome.SUCCESS),
        _attempt(
            fixed_now,
            ProviderId.ANTHROPIC,
            "unavailable",
            ProviderOutcome.PROVIDER_ERROR,
        ),
        _attempt(fixed_now, ProviderId.GEMINI, "degraded", ProviderOutcome.TIMEOUT),
    )
    snapshot = HealthService(
        settings,
        cast(Any, HealthRepository(fixed_now, attempts)),
        clock=FixedClock(fixed_now),
    ).snapshot()
    assert "worker_heartbeat_stale" in snapshot.reasons
    assert [item.state for item in snapshot.provider_states] == [
        "healthy",
        "unavailable",
        "degraded",
        "configured",
        "disabled",
    ]
    failed = HealthService(
        settings,
        cast(Any, HealthRepository(fixed_now, (), fail=True)),
        clock=FixedClock(fixed_now),
    ).snapshot()
    assert not failed.ready
    assert "database_probe_failed" in failed.reasons
    assert "worker_heartbeat_missing" in failed.reasons
