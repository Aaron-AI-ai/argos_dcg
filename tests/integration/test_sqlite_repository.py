from __future__ import annotations

import sqlite3
from contextlib import closing
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.domain.errors import DataIntegrityError
from argos_dcg.domain.models import ExchangeId, JobKind, JobStatus, Market, Side, Trade


def _market(now: datetime) -> Market:
    return Market(
        exchange=ExchangeId.UPBIT,
        symbol="KRW-USDT",
        quote_asset="KRW",
        base_asset="USDT",
        discovered_at=now,
    )


def _trade(now: datetime) -> Trade:
    return Trade(
        trade_key="trade:protected-canary",
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        provider_trade_id="provider-1",
        occurred_at=now,
        price=Decimal("12345.6789012345"),
        quantity=Decimal("9.876543210987"),
        side=Side.BUY,
    )


@pytest.mark.integration
def test_market_data_is_idempotent_and_protected(
    repository: SQLiteRepository, fixed_now: datetime
) -> None:
    repository.upsert_markets((_market(fixed_now),))
    first = repository.add_trades((_trade(fixed_now),))
    second = repository.add_trades((_trade(fixed_now),))
    assert (first.accepted, second.duplicates) == (1, 1)
    database_bytes = repository.path.read_bytes()
    assert b"12345.6789012345" not in database_bytes
    window = repository.load_window(
        ExchangeId.UPBIT,
        "KRW-USDT",
        fixed_now - timedelta(minutes=65),
        fixed_now + timedelta(seconds=1),
    )
    assert window.trades == (_trade(fixed_now),)


@pytest.mark.integration
def test_job_idempotency_lease_and_terminal_guard(
    repository: SQLiteRepository, fixed_now: datetime
) -> None:
    first = repository.enqueue_job(
        kind=JobKind.COLLECTION,
        command={"exchange": "upbit", "market": "KRW-USDT"},
        idempotency_key="collection:upbit:krw-usdt:001",
        correlation_id="corr:job-test",
        maximum_attempts=3,
        now=fixed_now,
    )
    duplicate = repository.enqueue_job(
        kind=JobKind.COLLECTION,
        command={"ignored": True},
        idempotency_key="collection:upbit:krw-usdt:001",
        correlation_id="corr:different",
        maximum_attempts=3,
        now=fixed_now,
    )
    assert duplicate == first
    claimed = repository.claim_job(
        worker_id="worker:test",
        now=fixed_now,
        lease_until=fixed_now + timedelta(seconds=30),
    )
    assert claimed is not None and claimed.status is JobStatus.RUNNING
    repository.heartbeat_job(
        job_id=claimed.job_id,
        worker_id="worker:test",
        now=fixed_now + timedelta(seconds=10),
        lease_until=fixed_now + timedelta(seconds=40),
    )
    repository.finish_job(
        job_id=claimed.job_id,
        worker_id="worker:test",
        status=JobStatus.SUCCEEDED,
        result={"accepted": 1},
        now=fixed_now + timedelta(seconds=20),
    )
    with pytest.raises(DataIntegrityError, match="valid lease"):
        repository.finish_job(
            job_id=claimed.job_id,
            worker_id="worker:test",
            status=JobStatus.FAILED,
            result={},
            now=fixed_now + timedelta(seconds=21),
        )


@pytest.mark.integration
def test_configuration_optimistic_versioning(
    repository: SQLiteRepository, fixed_now: datetime
) -> None:
    saved = repository.save_configuration(
        expected_version=0,
        values={"poll_interval_seconds": 60},
        actor="admin",
        correlation_id="corr:config-1",
        now=fixed_now,
    )
    assert saved.version == 1
    with pytest.raises(DataIntegrityError, match="version conflict"):
        repository.save_configuration(
            expected_version=0,
            values={"poll_interval_seconds": 10},
            actor="admin",
            correlation_id="corr:config-2",
            now=fixed_now,
        )


@pytest.mark.integration
def test_audit_mutation_is_detected(repository: SQLiteRepository, fixed_now: datetime) -> None:
    event = repository.append_audit(
        actor="admin",
        action="settings.update",
        resource="configuration",
        result="succeeded",
        correlation_id="corr:audit-test",
        occurred_at=fixed_now,
        detail={"api_key": "canary-secret", "interval": 60},
    )
    assert repository.verify_audit() == (True, None)
    assert b"canary-secret" not in repository.path.read_bytes()
    with closing(sqlite3.connect(repository.path)) as connection:
        connection.execute(
            "UPDATE audit_events SET actor = ? WHERE audit_id = ?", ("attacker", event.audit_id)
        )
        connection.commit()
    assert repository.verify_audit() == (False, event.audit_id)


@pytest.mark.integration
def test_backup_is_new_and_integrity_checked(repository: SQLiteRepository, tmp_path: Path) -> None:
    target = repository.backup(tmp_path / "backups" / "argos.backup")
    assert target.exists()
    with pytest.raises(ValueError, match="new file"):
        repository.backup(target)


@pytest.mark.integration
def test_collection_status_tracks_failure_and_recovery(
    repository: SQLiteRepository, fixed_now: datetime
) -> None:
    failed = repository.record_collection_result(
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        succeeded=False,
        error_category="ticker:rate_limited",
        attempted_at=fixed_now,
        next_run_at=fixed_now + timedelta(minutes=1),
    )
    assert failed.state == "degraded" and failed.consecutive_failures == 1
    recovered = repository.record_collection_result(
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        succeeded=True,
        error_category=None,
        attempted_at=fixed_now + timedelta(minutes=1),
        next_run_at=fixed_now + timedelta(minutes=2),
    )
    assert recovered.state == "healthy" and recovered.consecutive_failures == 0
    assert repository.list_collection_statuses() == (recovered,)
