from __future__ import annotations

import asyncio
import sys
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any, cast

import pytest

from argos_dcg.application.analysis import AnalysisResult, AnalysisService, ScanResult
from argos_dcg.application.configuration import PublicConfiguration
from argos_dcg.application.ingestion import (
    CollectionResult,
    DiscoveryResult,
    IngestionService,
    RetentionResult,
)
from argos_dcg.application.jobs import JobCoordinator, JobHandler
from argos_dcg.bootstrap.container import WorkerContainer
from argos_dcg.domain.models import (
    AnalysisStatus,
    ExchangeId,
    JobKind,
    JobStatus,
    ProviderId,
    WriteSummary,
)
from argos_dcg.security.authorization import AuthorizationPolicy
from argos_dcg.worker import main as worker_main
from argos_dcg.worker.main import _job_handlers, schedule_due_jobs


class MutableClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


@pytest.mark.asyncio
@pytest.mark.integration
async def test_worker_recovers_expired_lease_and_completes_job(
    repository: object, fixed_now: datetime
) -> None:
    calls: list[tuple[dict[str, Any], str]] = []

    async def handler(command: dict[str, Any], correlation_id: str, job_id: str) -> dict[str, Any]:
        calls.append((command, correlation_id))
        return {"accepted": 1}

    repository.enqueue_job(
        kind=JobKind.COLLECTION,
        command={"exchange": "upbit", "market": "KRW-USDT"},
        idempotency_key="collection:worker-recovery:001",
        correlation_id="corr:worker-recovery",
        maximum_attempts=3,
        now=fixed_now,
    )
    crashed = repository.claim_job(
        worker_id="worker:crashed",
        now=fixed_now,
        lease_until=fixed_now + timedelta(seconds=10),
    )
    assert crashed is not None and crashed.status is JobStatus.RUNNING

    clock = MutableClock(fixed_now + timedelta(seconds=11))
    coordinator = JobCoordinator(
        repository,
        AuthorizationPolicy(),
        {JobKind.COLLECTION: cast(JobHandler, handler)},
        clock=clock,
    )
    execution = await coordinator.run_once("worker:replacement")
    assert execution is not None and execution.status is JobStatus.SUCCEEDED
    assert calls == [({"exchange": "upbit", "market": "KRW-USDT"}, "corr:worker-recovery")]
    assert repository.get_worker_heartbeat() == ("worker:replacement", clock.value)


@pytest.mark.asyncio
@pytest.mark.integration
async def test_long_job_renews_worker_heartbeat(repository: object, fixed_now: datetime) -> None:
    clock = MutableClock(fixed_now)

    async def handler(command: dict[str, Any], correlation_id: str, job_id: str) -> dict[str, Any]:
        await asyncio.sleep(1.1)
        return {"accepted": 1}

    repository.enqueue_job(
        kind=JobKind.ANALYSIS,
        command={"event_id": "event:heartbeat"},
        idempotency_key="analysis:heartbeat-renewal:001",
        correlation_id="corr:heartbeat-renewal",
        maximum_attempts=3,
        now=fixed_now,
    )
    coordinator = JobCoordinator(
        repository,
        AuthorizationPolicy(),
        {JobKind.ANALYSIS: cast(JobHandler, handler)},
        clock=clock,
        lease_seconds=10,
        heartbeat_interval_seconds=0.2,
    )

    async def advance_clock() -> None:
        await asyncio.sleep(0.1)
        clock.value = fixed_now + timedelta(seconds=2)

    execution, _ = await asyncio.gather(
        coordinator.run_once("worker:heartbeat"),
        advance_clock(),
    )
    assert execution is not None and execution.status is JobStatus.SUCCEEDED
    assert repository.get_worker_heartbeat() == ("worker:heartbeat", clock.value)


@pytest.mark.integration
def test_scheduler_is_idempotent_within_a_time_slot(
    repository: object, fixed_now: datetime
) -> None:
    container = cast(WorkerContainer, SimpleNamespace(repository=repository))
    schedule_due_jobs(container, fixed_now)
    schedule_due_jobs(container, fixed_now)
    kinds: list[JobKind] = []
    while True:
        job = repository.claim_job(
            worker_id="worker:scheduler-test",
            now=fixed_now,
            lease_until=fixed_now + timedelta(seconds=30),
        )
        if job is None:
            break
        kinds.append(job.kind)
        repository.finish_job(
            job_id=job.job_id,
            worker_id="worker:scheduler-test",
            status=JobStatus.SUCCEEDED,
            result={},
            now=fixed_now + timedelta(seconds=1),
        )
    assert kinds.count(JobKind.DISCOVERY) == 2
    assert kinds.count(JobKind.RETENTION) == 1
    assert len(kinds) == 3


class FakeIngestion:
    def __init__(self, now: datetime) -> None:
        self.now = now

    async def discover(self, exchange: ExchangeId, *, correlation_id: str) -> DiscoveryResult:
        return DiscoveryResult(
            exchange=exchange,
            discovered=1,
            stablecoin_markets=("KRW-USDT",),
            writes=WriteSummary(accepted=1, duplicates=0, rejected=0),
        )

    async def collect_once(self, command: object) -> CollectionResult:
        return CollectionResult(
            exchange=command.exchange,
            market=command.market,
            writes={"trade": WriteSummary(accepted=1, duplicates=0, rejected=0)},
            complete=True,
        )

    def prune(self, command: object) -> RetentionResult:
        return RetentionResult(deleted={"trades": 1})


class FakeAnalysis:
    async def scan(self, command: object) -> ScanResult:
        return ScanResult(
            feature_vector_id="fv:worker-handler",
            score="0.9",
            event_id="event:worker-handler",
            candidate=True,
        )

    async def analyze(
        self,
        command: object,
        *,
        preferred: object = None,
        provider_order: object = (),
    ) -> AnalysisResult:
        return AnalysisResult(
            event_id=command.event_id,
            status=AnalysisStatus.SUSPICIOUS,
            report_version_id="report-version:worker-handler",
            provider=ProviderId.OPENAI,
            degraded=False,
        )


@pytest.mark.asyncio
@pytest.mark.integration
async def test_worker_handlers_cover_discovery_collection_scan_analysis_and_retention(
    repository: object,
    fixed_now: datetime,
) -> None:
    handlers = _job_handlers(
        repository,
        cast(IngestionService, FakeIngestion(fixed_now)),
        cast(AnalysisService, FakeAnalysis()),
    )
    discovered = await handlers[JobKind.DISCOVERY](
        {"exchange": "upbit"}, "corr:discovery", "job:discovery"
    )
    assert discovered["stablecoin_markets"] == ["KRW-USDT"]
    configuration = PublicConfiguration.model_validate(repository.get_configuration().public_values)
    assert configuration.watchlist[0].market == "KRW-USDT"

    collected = await handlers[JobKind.COLLECTION](
        {"exchange": "upbit", "market": "KRW-USDT", "poll_interval_seconds": 60},
        "corr:collection",
        "job:collection",
    )
    assert collected["degraded"] is False
    status = repository.list_collection_statuses()[0]
    assert status.exchange is ExchangeId.UPBIT and status.consecutive_failures == 0

    scanned = await handlers[JobKind.SCAN](
        {
            "exchange": "upbit",
            "market": "KRW-USDT",
            "evaluation_at": fixed_now.isoformat(),
        },
        "corr:scan",
        "job:scan",
    )
    assert scanned["candidate"] is True
    analyzed = await handlers[JobKind.ANALYSIS](
        {
            "event_id": "event:worker-handler",
            "provider": "openai",
            "model": "test-model",
        },
        "corr:analysis",
        "job:analysis",
    )
    assert analyzed["status"] == "suspicious"
    retained = await handlers[JobKind.RETENTION](
        {"cutoff": fixed_now.isoformat()}, "corr:retention", "job:retention"
    )
    assert retained["deleted"] == {"trades": 1}

    container = cast(WorkerContainer, SimpleNamespace(repository=repository))
    schedule_due_jobs(container, fixed_now)
    scheduled_collection = False
    while job := repository.claim_job(
        worker_id="worker:watchlist",
        now=fixed_now,
        lease_until=fixed_now + timedelta(seconds=30),
    ):
        scheduled_collection |= job.kind is JobKind.COLLECTION
        repository.finish_job(
            job_id=job.job_id,
            worker_id="worker:watchlist",
            status=JobStatus.SUCCEEDED,
            result={},
            now=fixed_now,
        )
    assert scheduled_collection


@pytest.mark.asyncio
@pytest.mark.integration
async def test_run_worker_once_closes_container(
    monkeypatch: pytest.MonkeyPatch,
    repository: object,
) -> None:
    closed = False

    class Jobs:
        async def run_once(self, worker_id: str) -> None:
            return None

    class Container:
        def __init__(self) -> None:
            self.repository = repository
            self.jobs = Jobs()

        async def aclose(self) -> None:
            nonlocal closed
            closed = True

    container = Container()
    monkeypatch.setattr(worker_main, "load_settings", lambda: object())
    monkeypatch.setattr(worker_main, "build_worker_container", lambda *_args: container)
    await worker_main.run_worker(once=True, idle_seconds=0.1, worker_id="worker:once")
    assert closed


def test_worker_cli_parser_and_main(monkeypatch: pytest.MonkeyPatch) -> None:
    args = worker_main.build_parser().parse_args(
        ["--once", "--idle-seconds", "1", "--worker-id", "worker:cli"]
    )
    assert args.once and args.worker_id == "worker:cli"
    called: dict[str, Any] = {}

    async def fake_run_worker(**kwargs: Any) -> None:
        called.update(kwargs)

    monkeypatch.setattr(worker_main, "run_worker", fake_run_worker)
    monkeypatch.setattr(
        sys,
        "argv",
        ["argos-worker", "--once", "--idle-seconds", "1", "--worker-id", "worker:main"],
    )
    worker_main.main()
    assert called["worker_id"] == "worker:main"
    monkeypatch.setattr(sys, "argv", ["argos-worker", "--idle-seconds", "0"])
    with pytest.raises(SystemExit, match="idle-seconds"):
        worker_main.main()
