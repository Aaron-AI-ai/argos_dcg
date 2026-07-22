from __future__ import annotations

import asyncio

import pytest

from argos_dcg.application.resilience import (
    BreakerState,
    CircuitBreaker,
    ProviderBulkhead,
    RetryPolicy,
    retry_async,
)
from argos_dcg.domain.errors import ArgosError, ErrorCategory


def test_resilience_configuration_bounds() -> None:
    with pytest.raises(ValueError, match="one through three"):
        RetryPolicy(maximum_attempts=4)
    with pytest.raises(ValueError, match="non-negative"):
        RetryPolicy(base_delay_seconds=-1)
    with pytest.raises(ValueError, match="cannot exceed"):
        RetryPolicy(base_delay_seconds=2, maximum_delay_seconds=1)
    with pytest.raises(ValueError, match="positive"):
        CircuitBreaker(failure_threshold=0)
    with pytest.raises(ValueError, match="positive"):
        ProviderBulkhead[int](0)


@pytest.mark.asyncio
async def test_retry_uses_retry_after_then_succeeds() -> None:
    attempts = 0
    delays: list[float] = []

    async def operation() -> str:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise ArgosError(
                ErrorCategory.RATE_LIMITED,
                "limited",
                retryable=True,
                retry_after_seconds=20,
            )
        return "ok"

    async def sleep(delay: float) -> None:
        delays.append(delay)

    result = await retry_async(
        operation,
        policy=RetryPolicy(maximum_attempts=2, maximum_delay_seconds=3),
        sleep=sleep,
    )
    assert result == "ok"
    assert delays == [3]


@pytest.mark.asyncio
async def test_retry_jitter_and_terminal_errors() -> None:
    attempts = 0
    delays: list[float] = []

    async def transient() -> int:
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise ArgosError(ErrorCategory.TIMEOUT, "timeout", retryable=True)
        return attempts

    async def sleep(delay: float) -> None:
        delays.append(delay)

    assert (
        await retry_async(
            transient,
            policy=RetryPolicy(maximum_attempts=3, base_delay_seconds=1),
            sleep=sleep,
            uniform=lambda _low, high: high,
        )
        == 3
    )
    assert delays == [1, 2]

    async def permanent() -> int:
        raise ArgosError(ErrorCategory.INVALID_INPUT, "bad", retryable=False)

    with pytest.raises(ArgosError):
        await retry_async(permanent, policy=RetryPolicy())

    async def cancelled() -> int:
        raise asyncio.CancelledError

    with pytest.raises(asyncio.CancelledError):
        await retry_async(cancelled, policy=RetryPolicy())


@pytest.mark.asyncio
async def test_circuit_breaker_transitions_and_bulkhead_run() -> None:
    breaker = CircuitBreaker(failure_threshold=2, cooldown_seconds=10)
    assert breaker.allow(0)
    breaker.record_failure(0)
    assert breaker.state is BreakerState.CLOSED
    breaker.record_failure(1)
    assert breaker.state is BreakerState.OPEN
    assert not breaker.allow(5)
    assert breaker.allow(12)
    assert breaker.state is BreakerState.HALF_OPEN
    assert not breaker.allow(12)
    breaker.record_success()
    assert breaker.allow(13)

    async def value() -> int:
        return 42

    assert await ProviderBulkhead[int](1).run(value) == 42
