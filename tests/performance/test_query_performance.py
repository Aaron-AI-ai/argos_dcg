from __future__ import annotations

import math
import os
import time
from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.application.contracts import DashboardQuery
from argos_dcg.application.queries import QueryService
from argos_dcg.domain.models import ExchangeId, TickerSnapshot, UserIdentity
from argos_dcg.security.authorization import AuthorizationPolicy


class FixedClock:
    def __init__(self, value: datetime) -> None:
        self.value = value

    def now(self) -> datetime:
        return self.value


def _bounded_environment_integer(name: str, default: int, maximum: int) -> int:
    value = int(os.environ.get(name, str(default)))
    if not 1 <= value <= maximum:
        raise ValueError(f"{name} must be from 1 through {maximum}")
    return value


@pytest.mark.performance
def test_dashboard_query_p95_is_below_two_seconds(
    repository: SQLiteRepository,
    fixed_now: datetime,
) -> None:
    points_per_market = _bounded_environment_integer("ARGOS_PERF_POINTS_PER_MARKET", 25, 100_000)
    samples = _bounded_environment_integer("ARGOS_PERF_SAMPLES", 20, 100)
    markets = tuple(f"KRW-ASSET{index:02d}" for index in range(20))
    snapshots = tuple(
        TickerSnapshot(
            exchange=ExchangeId.UPBIT,
            market=market,
            captured_at=fixed_now - timedelta(seconds=point),
            last_price=Decimal(1000 + point),
            accumulated_volume=Decimal(point),
            change_rate=Decimal("0.01"),
        )
        for market in markets
        for point in range(1, points_per_market + 1)
    )
    repository.add_tickers(snapshots)
    actor = UserIdentity(
        subject="performance:reader",
        groups=frozenset({"argos-viewer"}),
        authenticated_at=fixed_now,
        provider="test",
    )
    service = QueryService(
        repository,
        AuthorizationPolicy(),
        clock=FixedClock(fixed_now),
    )
    query = DashboardQuery(
        exchanges=(ExchangeId.UPBIT,),
        markets=markets,
        start=fixed_now - timedelta(seconds=points_per_market + 1),
        end=fixed_now + timedelta(seconds=1),
        limit=10_000,
    )
    service.dashboard(query, actor)
    durations: list[float] = []
    for _ in range(samples):
        started = time.perf_counter()
        view = service.dashboard(query, actor)
        durations.append(time.perf_counter() - started)
        assert view.rows
    p95_index = max(0, math.ceil(len(durations) * 0.95) - 1)
    p95_seconds = sorted(durations)[p95_index]
    print(f"dashboard_query_rows={len(snapshots)} samples={samples} p95_seconds={p95_seconds:.6f}")
    assert p95_seconds < 2.0, (
        f"dashboard query p95 {p95_seconds:.6f}s exceeded 2.0s for {len(snapshots)} ticker rows"
    )
