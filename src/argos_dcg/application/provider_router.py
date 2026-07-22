"""Finite, observable LLM fallback orchestration."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from functools import partial

from pydantic import Field

from argos_dcg.application.resilience import (
    CircuitBreaker,
    ProviderBulkhead,
    RetryPolicy,
    retry_async,
)
from argos_dcg.domain.errors import ArgosError, ErrorCategory
from argos_dcg.domain.models import Judgement, ProviderId, StrictFrozenModel
from argos_dcg.domain.validation import AwareDateTime
from argos_dcg.ports.llm import JudgementRequest, LLMGateway


class RouterAttempt(StrictFrozenModel):
    provider: ProviderId
    model: str
    success: bool
    error_category: ErrorCategory | None = None
    retry_after_seconds: float | None = None
    started_at: AwareDateTime = Field(default_factory=lambda: datetime.now(UTC))
    finished_at: AwareDateTime = Field(default_factory=lambda: datetime.now(UTC))


class RoutingResult(StrictFrozenModel):
    judgement: Judgement | None
    attempts: tuple[RouterAttempt, ...] = Field(max_length=14)


class ProviderRouter:
    def __init__(
        self,
        gateways: Sequence[LLMGateway],
        *,
        retry_policy: RetryPolicy | None = None,
        timeout_seconds: float = 60.0,
        monotonic: Callable[[], float] = time.monotonic,
        wall_clock: Callable[[], datetime] | None = None,
    ) -> None:
        pairs = [(item.provider, item.model) for item in gateways]
        if len(pairs) != len(set(pairs)) or len(pairs) > 14:
            raise ValueError("provider fallback pairs must be unique and bounded")
        if not 0 < timeout_seconds <= 180:
            raise ValueError("router timeout is out of bounds")
        self.gateways = tuple(gateways)
        self.retry_policy = retry_policy or RetryPolicy()
        self.timeout_seconds = timeout_seconds
        self.monotonic = monotonic
        self.wall_clock = wall_clock or (lambda: datetime.now(UTC))
        self.breakers = {pair: CircuitBreaker() for pair in pairs}
        self.bulkheads = {pair: ProviderBulkhead[Judgement](1) for pair in pairs}

    async def route(
        self,
        request: JudgementRequest,
        *,
        preferred: tuple[ProviderId, str] | None = None,
        provider_order: tuple[tuple[ProviderId, str], ...] = (),
    ) -> RoutingResult:
        ordered = list(self.gateways)
        ranks = {pair: index for index, pair in enumerate(provider_order)}
        ordered.sort(key=lambda item: ranks.get((item.provider, item.model), len(ranks)))
        if preferred is not None:
            ordered.sort(key=lambda item: (item.provider, item.model) != preferred)
        attempts: list[RouterAttempt] = []
        for attempt_index, gateway in enumerate(ordered, start=1):
            pair = (gateway.provider, gateway.model)
            breaker = self.breakers[pair]
            now = self.monotonic()
            started_at = self.wall_clock()
            if not breaker.allow(now):
                attempts.append(
                    RouterAttempt(
                        provider=gateway.provider,
                        model=gateway.model,
                        success=False,
                        error_category=ErrorCategory.TRANSIENT_PROVIDER,
                        started_at=started_at,
                        finished_at=self.wall_clock(),
                    )
                )
                continue

            invoke = partial(gateway.judge, request, attempt_index=attempt_index)
            retry_operation = partial(retry_async, invoke, policy=self.retry_policy)

            try:
                judgement = await asyncio.wait_for(
                    self.bulkheads[pair].run(retry_operation),
                    timeout=self.timeout_seconds,
                )
            except TimeoutError:
                breaker.record_failure(self.monotonic())
                attempts.append(
                    RouterAttempt(
                        provider=gateway.provider,
                        model=gateway.model,
                        success=False,
                        error_category=ErrorCategory.TIMEOUT,
                        started_at=started_at,
                        finished_at=self.wall_clock(),
                    )
                )
            except ArgosError as error:
                breaker.record_failure(self.monotonic())
                attempts.append(
                    RouterAttempt(
                        provider=gateway.provider,
                        model=gateway.model,
                        success=False,
                        error_category=error.category,
                        retry_after_seconds=error.retry_after_seconds,
                        started_at=started_at,
                        finished_at=self.wall_clock(),
                    )
                )
            else:
                breaker.record_success()
                attempts.append(
                    RouterAttempt(
                        provider=gateway.provider,
                        model=gateway.model,
                        success=True,
                        started_at=started_at,
                        finished_at=self.wall_clock(),
                    )
                )
                return RoutingResult(judgement=judgement, attempts=tuple(attempts))
        return RoutingResult(judgement=None, attempts=tuple(attempts))
