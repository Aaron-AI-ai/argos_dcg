"""Safe liveness and readiness aggregation."""

from __future__ import annotations

from datetime import timedelta

from argos_dcg.application.contracts import (
    Clock,
    HealthSnapshot,
    ProviderStatusView,
    SystemClock,
)
from argos_dcg.domain.models import ProviderAttempt, ProviderOutcome
from argos_dcg.ports.repositories import Repository
from argos_dcg.security.startup import StartupValidator
from argos_dcg.settings import AppSettings


class HealthService:
    def __init__(
        self,
        settings: AppSettings,
        repository: Repository,
        *,
        clock: Clock | None = None,
        worker_stale_seconds: int = 90,
    ) -> None:
        self.settings = settings
        self.repository = repository
        self.clock = clock or SystemClock()
        self.worker_stale_seconds = worker_stale_seconds

    def snapshot(self) -> HealthSnapshot:
        startup = StartupValidator().validate(self.settings)
        reasons = list(startup.reasons)
        heartbeat = None
        attempts: tuple[ProviderAttempt, ...] = ()
        try:
            database = self.repository.health_probe()
            if database.get("ready"):
                heartbeat = self.repository.get_worker_heartbeat()
                attempts = self.repository.list_provider_attempts(limit=200)
        except Exception:
            database = {"ready": False, "schema_version": 0}
            reasons.append("database_probe_failed")
        if heartbeat is None:
            reasons.append("worker_heartbeat_missing")
            heartbeat_at = None
        else:
            heartbeat_at = heartbeat[1]
            if self.clock.now() - heartbeat_at > timedelta(seconds=self.worker_stale_seconds):
                reasons.append("worker_heartbeat_stale")
        providers: list[ProviderStatusView] = []
        for item in self.settings.safe_provider_status():
            provider = str(item["provider"])
            model = str(item["model"])
            matching = tuple(
                attempt
                for attempt in attempts
                if attempt.provider == provider and attempt.model == model
            )
            latest = matching[0] if matching else None
            last_success = next(
                (
                    attempt.finished_at
                    for attempt in matching
                    if attempt.outcome is ProviderOutcome.SUCCESS
                ),
                None,
            )
            configured = item["configured"] is True
            if not configured:
                state = "disabled"
            elif latest is None:
                state = "configured"
            elif latest.outcome is ProviderOutcome.SUCCESS:
                state = "healthy"
            elif latest.outcome in {
                ProviderOutcome.PROVIDER_ERROR,
                ProviderOutcome.INVALID_RESPONSE,
            }:
                state = "unavailable"
            else:
                state = "degraded"
            providers.append(
                ProviderStatusView(
                    provider=provider,
                    model=model,
                    base_url=str(item["base_url"]),
                    configured=configured,
                    state=state,
                    last_success_at=last_success,
                    error_category=(
                        latest.redacted_detail
                        if latest is not None and latest.outcome is not ProviderOutcome.SUCCESS
                        else None
                    ),
                )
            )
        return HealthSnapshot(
            live=True,
            ready=startup.ready and bool(database.get("ready")),
            schema_version=int(database.get("schema_version", 0)),
            environment=self.settings.runtime.environment,
            worker_heartbeat_at=heartbeat_at,
            provider_states=tuple(providers),
            reasons=tuple(dict.fromkeys(reasons)),
        )
