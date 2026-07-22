"""Independent durable scheduler and worker entry point."""

from __future__ import annotations

import argparse
import asyncio
import logging
import signal
import socket
import time
from contextlib import suppress
from datetime import UTC, datetime, timedelta
from typing import Any

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.application.analysis import AnalysisService
from argos_dcg.application.configuration import PublicConfiguration, WatchItem
from argos_dcg.application.contracts import (
    AnalyzeCommand,
    CollectionCommand,
    RetentionCommand,
    ScanCommand,
)
from argos_dcg.application.ingestion import IngestionService
from argos_dcg.application.jobs import JobHandler
from argos_dcg.bootstrap.container import WorkerContainer, build_worker_container
from argos_dcg.domain.errors import ArgosError
from argos_dcg.domain.models import DataType, ExchangeId, JobKind, ProviderId
from argos_dcg.observability.correlation import new_correlation_id
from argos_dcg.observability.logging import configure_logging
from argos_dcg.settings import load_settings

logger = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(UTC)


def _job_handlers(
    repository: SQLiteRepository,
    ingestion: IngestionService,
    analysis: AnalysisService,
) -> dict[JobKind, JobHandler]:
    async def discovery(
        command: dict[str, Any], correlation_id: str, job_id: str
    ) -> dict[str, Any]:
        result = await ingestion.discover(
            ExchangeId(command["exchange"]), correlation_id=correlation_id
        )
        snapshot = repository.get_configuration()
        config = PublicConfiguration.model_validate(snapshot.public_values if snapshot else {})
        if config.auto_discover_stablecoins:
            watch = {(item.exchange, item.market): item for item in config.watchlist}
            for market in result.stablecoin_markets:
                watch[(result.exchange, market)] = WatchItem(
                    exchange=result.exchange,
                    market=market,
                    poll_interval_seconds=60,
                )
            updated = config.model_copy(update={"watchlist": tuple(watch.values())[:20]}, deep=True)
            if updated != config:
                repository.save_configuration(
                    expected_version=snapshot.version if snapshot else 0,
                    values=updated.model_dump(mode="json"),
                    actor="worker",
                    correlation_id=correlation_id,
                    now=_now(),
                )
        return result.model_dump(mode="json")

    async def collection(
        command: dict[str, Any], correlation_id: str, job_id: str
    ) -> dict[str, Any]:
        result = await ingestion.collect_once(
            CollectionCommand(
                exchange=command["exchange"],
                market=command["market"],
                data_types=frozenset(command.get("data_types", tuple(DataType))),
                correlation_id=correlation_id,
            )
        )
        attempted_at = _now()
        interval_seconds = int(command.get("poll_interval_seconds", 60))
        repository.record_collection_result(
            exchange=result.exchange,
            market=result.market,
            succeeded=result.complete,
            error_category=(";".join(result.quality_messages) or None),
            attempted_at=attempted_at,
            next_run_at=attempted_at + timedelta(seconds=interval_seconds),
        )
        evaluation_at = _now().replace(microsecond=0)
        slot = int(evaluation_at.timestamp()) // 60
        repository.enqueue_job(
            kind=JobKind.SCAN,
            command={
                "exchange": command["exchange"],
                "market": command["market"],
                "evaluation_at": evaluation_at.isoformat(),
            },
            idempotency_key=f"scan:{command['exchange']}:{command['market']}:{slot}",
            correlation_id=correlation_id,
            maximum_attempts=3,
            now=_now(),
        )
        return {**result.model_dump(mode="json"), "degraded": not result.complete}

    async def scan(command: dict[str, Any], correlation_id: str, job_id: str) -> dict[str, Any]:
        result = await analysis.scan(
            ScanCommand(
                exchange=command["exchange"],
                market=command["market"],
                evaluation_at=command["evaluation_at"],
                correlation_id=correlation_id,
            )
        )
        if result.event_id:
            repository.enqueue_job(
                kind=JobKind.ANALYSIS,
                command={"event_id": result.event_id, "actor": "worker"},
                idempotency_key=f"analysis:{result.event_id}",
                correlation_id=correlation_id,
                maximum_attempts=3,
                now=_now(),
            )
        return result.model_dump(mode="json")

    async def analyze(command: dict[str, Any], correlation_id: str, job_id: str) -> dict[str, Any]:
        provider = command.get("provider")
        model = command.get("model")
        preferred = (ProviderId(provider), str(model)) if provider and model else None
        snapshot = repository.get_configuration()
        public_config = PublicConfiguration.model_validate(
            snapshot.public_values if snapshot else {}
        )
        provider_order = tuple((item.provider, item.model) for item in public_config.provider_order)
        result = await analysis.analyze(
            AnalyzeCommand(
                event_id=command["event_id"],
                correlation_id=correlation_id,
                actor=str(command.get("actor") or "worker"),
                job_id=job_id,
            ),
            preferred=preferred,
            provider_order=provider_order,
        )
        return result.model_dump(mode="json")

    async def retention(
        command: dict[str, Any], correlation_id: str, job_id: str
    ) -> dict[str, Any]:
        result = ingestion.prune(
            RetentionCommand(cutoff=command["cutoff"], correlation_id=correlation_id)
        )
        return result.model_dump(mode="json")

    return {
        JobKind.DISCOVERY: discovery,
        JobKind.COLLECTION: collection,
        JobKind.SCAN: scan,
        JobKind.ANALYSIS: analyze,
        JobKind.REANALYSIS: analyze,
        JobKind.RETENTION: retention,
    }


def schedule_due_jobs(container: WorkerContainer, now: datetime) -> int:
    repository = container.repository
    scheduled = 0
    hour_slot = int(now.timestamp()) // 3600
    for exchange in ExchangeId:
        before = repository.enqueue_job(
            kind=JobKind.DISCOVERY,
            command={"exchange": exchange.value},
            idempotency_key=f"discovery:{exchange.value}:{hour_slot}",
            correlation_id=new_correlation_id(),
            maximum_attempts=3,
            now=now,
        )
        scheduled += int(before.status.value == "pending")

    snapshot = repository.get_configuration()
    config = PublicConfiguration.model_validate(snapshot.public_values if snapshot else {})
    for item in config.watchlist:
        slot = int(now.timestamp()) // item.poll_interval_seconds
        repository.enqueue_job(
            kind=JobKind.COLLECTION,
            command={
                "exchange": item.exchange.value,
                "market": item.market,
                "data_types": [value.value for value in item.data_types],
                "poll_interval_seconds": item.poll_interval_seconds,
            },
            idempotency_key=f"collect:{item.exchange.value}:{item.market}:{slot}",
            correlation_id=new_correlation_id(),
            maximum_attempts=3,
            now=now,
        )
        scheduled += 1

    day_slot = now.date().isoformat()
    cutoff = now - timedelta(days=config.raw_retention_days)
    repository.enqueue_job(
        kind=JobKind.RETENTION,
        command={"cutoff": cutoff.isoformat()},
        idempotency_key=f"retention:{day_slot}",
        correlation_id=new_correlation_id(),
        maximum_attempts=3,
        now=now,
    )
    return scheduled + 1


async def run_worker(*, once: bool, idle_seconds: float, worker_id: str) -> None:
    settings = load_settings()
    container = build_worker_container(settings, _job_handlers)
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_name in (signal.SIGINT, signal.SIGTERM):
        with suppress(NotImplementedError):
            loop.add_signal_handler(signal_name, stop.set)
    try:
        while not stop.is_set():
            schedule_due_jobs(container, _now())
            execution = await container.jobs.run_once(worker_id)
            if execution is not None:
                logger.info(
                    "job completed",
                    extra={
                        "safe_context": {
                            "job_id": execution.job_id,
                            "kind": execution.kind.value,
                            "status": execution.status.value,
                        }
                    },
                )
            if once:
                return
            if execution is None:
                with suppress(TimeoutError):
                    await asyncio.wait_for(stop.wait(), timeout=idle_seconds)
    finally:
        await container.aclose()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Argos DCG durable worker")
    parser.add_argument("--once", action="store_true", help="execute at most one due job")
    parser.add_argument("--idle-seconds", type=float, default=2.0)
    parser.add_argument(
        "--worker-id", default=f"worker:{socket.gethostname()}:{time.monotonic_ns()}"
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    if not 0.1 <= args.idle_seconds <= 60:
        raise SystemExit("--idle-seconds must be from 0.1 through 60")
    configure_logging(service="worker")
    try:
        asyncio.run(
            run_worker(
                once=args.once,
                idle_seconds=args.idle_seconds,
                worker_id=args.worker_id,
            )
        )
    except ArgosError as error:
        logger.error(
            error.safe_message,
            extra={"safe_context": {"error_category": error.category.value}},
        )
        raise SystemExit(1) from None
    except Exception:
        logger.exception("worker terminated unexpectedly")
        raise SystemExit(1) from None


if __name__ == "__main__":
    main()
