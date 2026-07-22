from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from hypothesis import settings
from hypothesis import strategies as st
from hypothesis.stateful import RuleBasedStateMachine, invariant, precondition, rule

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.domain.errors import DataIntegrityError
from argos_dcg.domain.models import JobKind, JobStatus
from argos_dcg.security.crypto import AesGcmCipher


@settings(max_examples=25, stateful_step_count=15, deadline=None)
class RepositoryStateMachine(RuleBasedStateMachine):
    def __init__(self) -> None:
        super().__init__()
        self.directory = TemporaryDirectory()
        self.repository = SQLiteRepository(
            Path(self.directory.name) / "stateful.db",
            AesGcmCipher(bytes(range(32)), key_id="stateful-key"),
        )
        self.repository.initialize()
        self.now = datetime(2026, 1, 1, tzinfo=UTC)
        self.configuration_version = 0
        self.configuration_value: int | None = None
        self.job_id: str | None = None
        self.job_status: JobStatus | None = None
        self.job_attempt = 0
        self.lease_until: datetime | None = None
        self.transition = 0

    @rule(value=st.integers(min_value=1, max_value=3650))
    def apply_current_configuration_version(self, value: int) -> None:
        snapshot = self.repository.save_configuration(
            expected_version=self.configuration_version,
            values={"raw_retention_days": value},
            actor="state-machine",
            correlation_id=f"corr:configuration:{self.transition}",
            now=self.now,
        )
        self.transition += 1
        self.configuration_version += 1
        self.configuration_value = value
        assert snapshot.version == self.configuration_version

    @precondition(lambda self: self.configuration_version > 0)
    @rule(value=st.integers(min_value=1, max_value=3650))
    def reject_stale_configuration_version(self, value: int) -> None:
        with pytest.raises(DataIntegrityError, match="version conflict"):
            self.repository.save_configuration(
                expected_version=self.configuration_version - 1,
                values={"raw_retention_days": value},
                actor="state-machine",
                correlation_id=f"corr:stale:{self.transition}",
                now=self.now,
            )

    @rule()
    def enqueue_idempotently(self) -> None:
        job = self.repository.enqueue_job(
            kind=JobKind.COLLECTION,
            command={"exchange": "upbit", "market": "KRW-USDT"},
            idempotency_key="stateful:collection:one",
            correlation_id="corr:stateful-job",
            maximum_attempts=3,
            now=self.now,
        )
        if self.job_id is None:
            self.job_id = job.job_id
            self.job_status = JobStatus.PENDING
        assert job.job_id == self.job_id
        assert job.status is self.job_status
        assert job.attempt == self.job_attempt

    @precondition(lambda self: self.job_status is JobStatus.PENDING)
    @rule()
    def claim_pending_job(self) -> None:
        self.lease_until = self.now + timedelta(seconds=30)
        job = self.repository.claim_job(
            worker_id="worker:stateful",
            now=self.now,
            lease_until=self.lease_until,
        )
        assert job is not None and job.job_id == self.job_id
        self.job_status = JobStatus.RUNNING
        self.job_attempt += 1
        assert job.status is self.job_status and job.attempt == self.job_attempt

    @precondition(lambda self: self.job_status is JobStatus.RUNNING)
    @rule()
    def heartbeat_running_job(self) -> None:
        assert self.job_id is not None
        self.lease_until = self.now + timedelta(seconds=45)
        self.repository.heartbeat_job(
            job_id=self.job_id,
            worker_id="worker:stateful",
            now=self.now,
            lease_until=self.lease_until,
        )

    @precondition(lambda self: self.job_status is JobStatus.RUNNING)
    @rule()
    def recover_expired_lease(self) -> None:
        assert self.lease_until is not None
        self.now = self.lease_until + timedelta(seconds=1)
        assert self.repository.recover_expired_jobs(now=self.now) == 1
        self.job_status = JobStatus.PENDING
        self.lease_until = None

    @precondition(lambda self: self.job_status is JobStatus.RUNNING)
    @rule()
    def finish_running_job(self) -> None:
        assert self.job_id is not None
        self.repository.finish_job(
            job_id=self.job_id,
            worker_id="worker:stateful",
            status=JobStatus.SUCCEEDED,
            result={"accepted": 1},
            now=self.now,
        )
        self.job_status = JobStatus.SUCCEEDED
        self.lease_until = None

    @invariant()
    def observable_state_matches_model(self) -> None:
        snapshot = self.repository.get_configuration()
        if self.configuration_version == 0:
            assert snapshot is None
        else:
            assert snapshot is not None
            assert snapshot.version == self.configuration_version
            assert snapshot.public_values["raw_retention_days"] == self.configuration_value
        if self.job_id is not None:
            job = self.repository.enqueue_job(
                kind=JobKind.COLLECTION,
                command={"exchange": "upbit", "market": "KRW-USDT"},
                idempotency_key="stateful:collection:one",
                correlation_id="corr:stateful-job",
                maximum_attempts=3,
                now=self.now,
            )
            assert job.job_id == self.job_id
            assert job.status is self.job_status
            assert job.attempt == self.job_attempt
        assert self.repository.verify_audit() == (True, None)

    def teardown(self) -> None:
        self.directory.cleanup()


TestRepositoryStateMachine = RepositoryStateMachine.TestCase
