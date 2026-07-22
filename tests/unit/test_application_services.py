from __future__ import annotations

import base64
from datetime import datetime, timedelta

import pytest
from pydantic import SecretStr

from argos_dcg.application.configuration import ConfigurationService
from argos_dcg.application.contracts import ConfigurationUpdate, ReanalysisCommand
from argos_dcg.application.health import HealthService
from argos_dcg.application.jobs import JobCoordinator
from argos_dcg.domain.errors import DataIntegrityError, DomainValidationError
from argos_dcg.domain.models import JobKind, UserIdentity
from argos_dcg.security.authorization import AuthorizationPolicy
from argos_dcg.settings import AppSettings


class FixedClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


def _admin(now: datetime) -> UserIdentity:
    return UserIdentity(
        subject="admin:test",
        groups=frozenset({"argos-admin"}),
        authenticated_at=now,
        provider="test",
    )


def _settings() -> AppSettings:
    key = base64.b64encode(bytes(range(32))).decode()
    return AppSettings(encryption_key=SecretStr(key))


def test_configuration_update_is_optimistic_and_secret_free(
    repository: object, fixed_now: datetime
) -> None:
    service = ConfigurationService(
        repository,
        AuthorizationPolicy(),
        _settings(),
        clock=FixedClock(fixed_now),
    )
    actor = _admin(fixed_now)
    first = service.apply_update(
        actor,
        ConfigurationUpdate(
            expected_version=0,
            public_values={"raw_retention_days": 30},
            correlation_id="corr:config-first",
        ),
    )
    assert first.version == 1
    with pytest.raises(DataIntegrityError, match="version conflict"):
        service.apply_update(
            actor,
            ConfigurationUpdate(
                expected_version=0,
                public_values={"raw_retention_days": 31},
                correlation_id="corr:config-stale",
            ),
        )
    with pytest.raises(DomainValidationError, match="secret-bearing"):
        service.apply_update(
            actor,
            ConfigurationUpdate(
                expected_version=1,
                public_values={"api_key": "must-not-be-stored"},
                correlation_id="corr:config-secret",
            ),
        )
    assert repository.verify_audit() == (True, None)
    assert b"must-not-be-stored" not in repository.path.read_bytes()


def test_reanalysis_request_is_authorized_and_idempotent(
    repository: object, fixed_now: datetime
) -> None:
    coordinator = JobCoordinator(
        repository,
        AuthorizationPolicy(),
        {},
        clock=FixedClock(fixed_now),
    )
    command = ReanalysisCommand(
        event_id="event:existing",
        reason="new market context",
        idempotency_key="reanalysis:event-existing:001",
        correlation_id="corr:reanalysis",
    )
    first = coordinator.request_reanalysis(command, _admin(fixed_now))
    second = coordinator.request_reanalysis(command, _admin(fixed_now))
    assert first == second
    assert first.kind is JobKind.REANALYSIS
    claimed = repository.claim_job(
        worker_id="worker:reanalysis-test",
        now=fixed_now,
        lease_until=fixed_now + timedelta(seconds=30),
    )
    assert claimed is not None
    assert claimed.command["configuration_version"] == 0
    assert claimed.command["configuration_hash"] == "0" * 64


def test_health_projection_is_ready_and_contains_no_secret(
    repository: object, fixed_now: datetime
) -> None:
    settings = _settings()
    repository.set_worker_heartbeat("worker:test", fixed_now)
    snapshot = HealthService(
        settings,
        repository,
        clock=FixedClock(fixed_now),
    ).snapshot()
    assert snapshot.live and snapshot.ready
    assert snapshot.worker_heartbeat_at == fixed_now
    assert settings.encryption_key.get_secret_value() not in snapshot.model_dump_json()
