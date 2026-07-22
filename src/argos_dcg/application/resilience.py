"""Bounded retry, circuit breaker and bulkhead mechanisms."""

from __future__ import annotations

import asyncio
import random
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from enum import StrEnum

from argos_dcg.domain.errors import ArgosError, ErrorCategory


@dataclass(frozen=True, slots=True)
class RetryPolicy:
    maximum_attempts: int = 3
    base_delay_seconds: float = 0.25
    maximum_delay_seconds: float = 10.0

    def __post_init__(self) -> None:
        if not 1 <= self.maximum_attempts <= 3:
            raise ValueError("maximum attempts must be from one through three")
        if self.base_delay_seconds < 0 or self.maximum_delay_seconds <= 0:
            raise ValueError("retry delays must be bounded and non-negative")
        if self.base_delay_seconds > self.maximum_delay_seconds:
            raise ValueError("base delay cannot exceed maximum delay")


RETRYABLE_CATEGORIES = frozenset(
    {
        ErrorCategory.TIMEOUT,
        ErrorCategory.RATE_LIMITED,
        ErrorCategory.TRANSIENT_PROVIDER,
        ErrorCategory.STORAGE,
    }
)


async def retry_async[T](
    operation: Callable[[], Awaitable[T]],
    *,
    policy: RetryPolicy,
    sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
    uniform: Callable[[float, float], float] = random.uniform,
) -> T:
    """Run an operation with cancellation-aware exponential full-jitter retry."""
    for attempt in range(1, policy.maximum_attempts + 1):
        try:
            return await operation()
        except asyncio.CancelledError:
            raise
        except ArgosError as error:
            retryable = error.retryable and error.category in RETRYABLE_CATEGORIES
            if not retryable or attempt >= policy.maximum_attempts:
                raise
            cap = min(
                policy.maximum_delay_seconds,
                policy.base_delay_seconds * (2 ** (attempt - 1)),
            )
            if error.retry_after_seconds is not None:
                delay = min(policy.maximum_delay_seconds, error.retry_after_seconds)
            else:
                delay = uniform(0.0, cap)
            await sleep(delay)
    raise AssertionError("retry loop must return or raise")


class BreakerState(StrEnum):
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    def __init__(self, *, failure_threshold: int = 5, cooldown_seconds: float = 30.0) -> None:
        if failure_threshold < 1 or cooldown_seconds <= 0:
            raise ValueError("breaker bounds must be positive")
        self.failure_threshold = failure_threshold
        self.cooldown_seconds = cooldown_seconds
        self.state = BreakerState.CLOSED
        self.failures = 0
        self.opened_at: float | None = None
        self._probe_in_flight = False

    def allow(self, now: float) -> bool:
        if self.state is BreakerState.CLOSED:
            return True
        if self.state is BreakerState.OPEN:
            assert self.opened_at is not None
            if now - self.opened_at < self.cooldown_seconds:
                return False
            self.state = BreakerState.HALF_OPEN
        if self._probe_in_flight:
            return False
        self._probe_in_flight = True
        return True

    def record_success(self) -> None:
        self.state = BreakerState.CLOSED
        self.failures = 0
        self.opened_at = None
        self._probe_in_flight = False

    def record_failure(self, now: float) -> None:
        self._probe_in_flight = False
        self.failures += 1
        if self.state is BreakerState.HALF_OPEN or self.failures >= self.failure_threshold:
            self.state = BreakerState.OPEN
            self.opened_at = now


class ProviderBulkhead[T]:
    def __init__(self, limit: int) -> None:
        if limit < 1:
            raise ValueError("bulkhead limit must be positive")
        self._semaphore = asyncio.Semaphore(limit)

    async def run(self, operation: Callable[[], Awaitable[T]]) -> T:
        async with self._semaphore:
            return await operation()
