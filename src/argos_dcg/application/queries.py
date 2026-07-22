"""Authorized bounded read models for Streamlit."""

from __future__ import annotations

from datetime import timedelta
from decimal import Decimal
from typing import Any

from pydantic import Field

from argos_dcg.application.contracts import (
    Clock,
    DashboardQuery,
    DashboardView,
    EventSummaryView,
    SystemClock,
)
from argos_dcg.domain.errors import DataIntegrityError
from argos_dcg.domain.models import (
    Action,
    AnalysisReport,
    AnomalyEvent,
    CollectionStatus,
    DataQualityEvent,
    Evidence,
    FeatureVector,
    Judgement,
    Market,
    MarketWindow,
    StrictFrozenModel,
    UserIdentity,
)
from argos_dcg.domain.validation import AwareDateTime
from argos_dcg.ports.repositories import Repository
from argos_dcg.security.authorization import AuthorizationPolicy


class EventDetailView(StrictFrozenModel):
    event: AnomalyEvent
    features: FeatureVector
    judgements: tuple[Judgement, ...]
    evidence: tuple[Evidence, ...]
    reports: tuple[AnalysisReport, ...]
    market_window: MarketWindow
    quality_events: tuple[DataQualityEvent, ...]


class OperationsView(StrictFrozenModel):
    database: dict[str, Any] = Field(max_length=20)
    worker_id: str | None = None
    worker_heartbeat_at: AwareDateTime | None = None
    worker_state: str
    audit_verified: bool
    audit_first_mismatch: str | None = None
    collection_statuses: tuple[CollectionStatus, ...] = ()


class QueryService:
    def __init__(
        self,
        repository: Repository,
        authorization: AuthorizationPolicy,
        *,
        clock: Clock | None = None,
        freshness_seconds: int = 180,
    ) -> None:
        if not 10 <= freshness_seconds <= 86400:
            raise ValueError("freshness threshold is out of bounds")
        self.repository = repository
        self.authorization = authorization
        self.clock = clock or SystemClock()
        self.freshness_seconds = freshness_seconds

    def dashboard(self, query: DashboardQuery, actor: UserIdentity) -> DashboardView:
        self.authorization.require(actor, Action.VIEW_DASHBOARD)
        tickers = self.repository.dashboard_tickers(
            exchanges=query.exchanges,
            markets=query.markets,
            start=query.start,
            end=query.end,
            limit=query.limit,
        )
        orderbooks = self.repository.dashboard_orderbooks(
            exchanges=query.exchanges,
            markets=query.markets,
            start=query.start,
            end=query.end,
            limit=min(query.limit, 2000),
        )
        now = self.clock.now()
        latest = max(
            (
                *(item.captured_at for item in tickers),
                *(item.captured_at for item in orderbooks),
            ),
            default=None,
        )
        if latest is None:
            freshness = "no_data"
        elif latest > now:
            freshness = "future_timestamp"
        elif now - latest > timedelta(seconds=self.freshness_seconds):
            freshness = "stale"
        else:
            freshness = "fresh"
        rows = tuple(
            {
                "timestamp": item.captured_at,
                "exchange": item.exchange.value,
                "market": item.market,
                "price": item.last_price,
                "volume": item.accumulated_volume,
                "change_rate": item.change_rate,
            }
            for item in tickers
        )
        orderbook_rows: list[dict[str, Any]] = []
        for item in orderbooks:
            best = item.levels[0]
            midpoint = (best.ask_price + best.bid_price) / Decimal("2")
            spread_bps = (best.ask_price - best.bid_price) / midpoint * Decimal("10000")
            ask_quantity = item.total_ask
            if ask_quantity is None:
                ask_quantity = sum((level.ask_quantity for level in item.levels), Decimal("0"))
            bid_quantity = item.total_bid
            if bid_quantity is None:
                bid_quantity = sum((level.bid_quantity for level in item.levels), Decimal("0"))
            total_quantity = ask_quantity + bid_quantity
            imbalance = (
                (bid_quantity - ask_quantity) / total_quantity
                if total_quantity > 0
                else Decimal("0")
            )
            orderbook_rows.append(
                {
                    "timestamp": item.captured_at,
                    "exchange": item.exchange.value,
                    "market": item.market,
                    "spread_bps": spread_bps,
                    "orderbook_imbalance": imbalance,
                }
            )
        summaries = self.events(actor, limit=20)
        return DashboardView(
            rows=rows,
            orderbook_rows=tuple(orderbook_rows),
            events=summaries,
            freshness=freshness,
            partial=freshness in {"stale", "future_timestamp"},
        )

    def events(self, actor: UserIdentity, *, limit: int = 100) -> tuple[EventSummaryView, ...]:
        self.authorization.require(actor, Action.VIEW_EVENTS)
        events = self.repository.list_events(limit=limit)
        return tuple(
            EventSummaryView(
                event_id=item.event_id,
                exchange=item.exchange,
                market=item.market,
                evaluated_at=item.evaluation_at,
                score=item.score,
                status=item.status,
                report_count=len(self.repository.list_reports(event_id=item.event_id, limit=100)),
            )
            for item in events
        )

    def event_detail(self, event_id: str, actor: UserIdentity) -> EventDetailView:
        self.authorization.require(actor, Action.VIEW_EVENTS)
        event = self.repository.get_event(event_id)
        if event is None:
            raise DataIntegrityError("event does not exist")
        features = self.repository.get_feature_vector(event.feature_vector_id)
        if features is None:
            raise DataIntegrityError("event feature lineage is missing")
        current_minutes = max(
            1,
            int((features.current.end - features.current.start).total_seconds() / 60),
        )
        market_window = self.repository.load_window(
            event.exchange,
            event.market,
            features.baseline.start,
            features.current.end,
            current_window_minutes=current_minutes,
        )
        return EventDetailView(
            event=event,
            features=features,
            judgements=self.repository.list_judgements(event_id),
            evidence=self.repository.list_evidence(event_id),
            reports=self.repository.list_reports(event_id=event_id, limit=100),
            market_window=market_window,
            quality_events=self.repository.list_quality_events(
                exchange=event.exchange,
                market=event.market,
                start=features.baseline.start,
                end=features.current.end + timedelta(microseconds=1),
                limit=100,
            ),
        )

    def markets(self, actor: UserIdentity) -> tuple[Market, ...]:
        self.authorization.require(actor, Action.MANAGE_SETTINGS)
        return self.repository.list_markets(active_only=True)

    def operations(self, actor: UserIdentity) -> OperationsView:
        self.authorization.require(actor, Action.VIEW_OPERATIONS)
        heartbeat = self.repository.get_worker_heartbeat()
        now = self.clock.now()
        if heartbeat is None:
            worker_state = "missing"
        elif now - heartbeat[1] > timedelta(seconds=self.freshness_seconds):
            worker_state = "stale"
        else:
            worker_state = "healthy"
        verified, mismatch = self.repository.verify_audit()
        return OperationsView(
            database=self.repository.health_probe(),
            worker_id=heartbeat[0] if heartbeat else None,
            worker_heartbeat_at=heartbeat[1] if heartbeat else None,
            worker_state=worker_state,
            audit_verified=verified,
            audit_first_mismatch=mismatch,
            collection_statuses=self.repository.list_collection_statuses(limit=100),
        )
