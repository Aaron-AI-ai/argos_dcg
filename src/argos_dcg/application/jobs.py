"""Durable job enqueue, lease, retry and execution coordination."""

from __future__ import annotations

import asyncio
from collections.abc import Callable, Coroutine, Mapping
from datetime import timedelta
from typing import Any

from pydantic import Field

from argos_dcg.application.contracts import (
    Clock,
    JobHandle,
    ReanalysisCommand,
    SystemClock,
)
from argos_dcg.domain.errors import ArgosError
from argos_dcg.domain.models import (
    Action,
    AuditResult,
    Job,
    JobKind,
    JobStatus,
    StrictFrozenModel,
    UserIdentity,
)
from argos_dcg.ports.repositories import Repository
from argos_dcg.security.authorization import AuthorizationPolicy

JobHandler = Callable[[dict[str, Any], str, str], Coroutine[Any, Any, dict[str, Any]]]


class JobExecution(StrictFrozenModel):
    job_id: str
    kind: JobKind
    status: JobStatus
    result: dict[str, Any] = Field(default_factory=dict, max_length=100)


class JobCoordinator:
    def __init__(
        self,
        repository: Repository,
        authorization: AuthorizationPolicy,
        handlers: Mapping[JobKind, JobHandler],
        *,
        clock: Clock | None = None,
        lease_seconds: int = 45,
        heartbeat_interval_seconds: float | None = None,
    ) -> None:
        if not 10 <= lease_seconds <= 300:
            raise ValueError("job lease duration is out of bounds")
        self.repository = repository
        self.authorization = authorization
        self.handlers = dict(handlers)
        self.clock = clock or SystemClock()
        self.lease_seconds = lease_seconds
        default_interval = min(30.0, max(1.0, lease_seconds / 3))
        interval = heartbeat_interval_seconds or default_interval
        if not 0.05 <= interval <= lease_seconds / 2:
            raise ValueError("job heartbeat interval is out of bounds")
        self.heartbeat_interval_seconds = interval

    def request_reanalysis(self, command: ReanalysisCommand, actor: UserIdentity) -> JobHandle:
        self.authorization.require(actor, Action.REQUEST_REANALYSIS)
        configuration = self.repository.get_configuration()
        configuration_version = configuration.version if configuration else 0
        configuration_hash = configuration.content_hash if configuration else "0" * 64
        job = self.repository.enqueue_job(
            kind=JobKind.REANALYSIS,
            command={
                "event_id": command.event_id,
                "provider": command.provider.value if command.provider else None,
                "model": command.model,
                "reason": command.reason,
                "actor": actor.subject,
                "configuration_version": configuration_version,
                "configuration_hash": configuration_hash,
            },
            idempotency_key=command.idempotency_key,
            correlation_id=command.correlation_id,
            maximum_attempts=3,
            now=self.clock.now(),
        )
        self.repository.append_audit(
            actor=actor.subject,
            action="analysis.reanalysis.request",
            resource=command.event_id,
            result=AuditResult.SUCCEEDED.value,
            correlation_id=command.correlation_id,
            occurred_at=self.clock.now(),
            detail={
                "job_id": job.job_id,
                "provider": command.provider.value if command.provider else None,
                "configuration_version": configuration_version,
                "configuration_hash": configuration_hash,
            },
        )
        return JobHandle(
            job_id=job.job_id,
            kind=job.kind,
            status=job.status,
            idempotency_key=job.idempotency_key,
        )

    async def run_once(self, worker_id: str) -> JobExecution | None:
        now = self.clock.now()
        self.repository.recover_expired_jobs(now=now)
        self.repository.set_worker_heartbeat(worker_id, now)
        job = self.repository.claim_job(
            worker_id=worker_id,
            now=now,
            lease_until=now + timedelta(seconds=self.lease_seconds),
        )
        if job is None:
            return None
        return await self._execute_claimed(job, worker_id)

    async def _execute_claimed(self, job: Job, worker_id: str) -> JobExecution:
        handler = self.handlers.get(job.kind)
        if handler is None:
            result = {"error_category": "handler_missing"}
            status = JobStatus.FAILED
        else:
            try:
                result = await self._run_handler_with_heartbeat(handler, job, worker_id)
                status = JobStatus.DEGRADED if result.get("degraded") else JobStatus.SUCCEEDED
            except ArgosError as error:
                result = {"error_category": error.category.value}
                if error.retryable and job.attempt < job.maximum_attempts:
                    status = JobStatus.RETRY_WAIT
                else:
                    status = JobStatus.FAILED
            except Exception:
                result = {"error_category": "internal_error"}
                status = JobStatus.FAILED

        now = self.clock.now()
        next_attempt = None
        if status is JobStatus.RETRY_WAIT:
            delay = min(60, 2 ** max(1, job.attempt))
            next_attempt = now + timedelta(seconds=delay)
        self.repository.finish_job(
            job_id=job.job_id,
            worker_id=worker_id,
            status=status,
            result=result,
            now=now,
            next_attempt_at=next_attempt,
        )
        self.repository.append_audit(
            actor=worker_id,
            action="job.execute",
            resource=job.job_id,
            result=(
                AuditResult.SUCCEEDED.value
                if status in {JobStatus.SUCCEEDED, JobStatus.DEGRADED}
                else AuditResult.FAILED.value
            ),
            correlation_id=job.correlation_id,
            occurred_at=now,
            detail={"kind": job.kind.value, "status": status.value},
        )
        return JobExecution(job_id=job.job_id, kind=job.kind, status=status, result=result)

    async def _run_handler_with_heartbeat(
        self, handler: JobHandler, job: Job, worker_id: str
    ) -> dict[str, Any]:
        task: asyncio.Task[dict[str, Any]] = asyncio.create_task(
            handler(job.command, job.correlation_id, job.job_id)
        )
        try:
            while True:
                done, _ = await asyncio.wait({task}, timeout=self.heartbeat_interval_seconds)
                if task in done:
                    return await task
                now = self.clock.now()
                self.repository.heartbeat_job(
                    job_id=job.job_id,
                    worker_id=worker_id,
                    now=now,
                    lease_until=now + timedelta(seconds=self.lease_seconds),
                )
                self.repository.set_worker_heartbeat(worker_id, now)
        finally:
            if not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)
