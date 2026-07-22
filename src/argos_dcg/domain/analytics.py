"""Pure, deterministic feature engineering and anomaly scoring."""

from __future__ import annotations

import hashlib
import json
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import datetime
from decimal import Decimal
from itertools import pairwise
from statistics import median

from pydantic import Field, model_validator

from argos_dcg.domain.models import (
    AnalysisStatus,
    AnomalyEvent,
    CandidateSeverity,
    FeatureName,
    FeatureValue,
    FeatureVector,
    MarketWindow,
    OrderBookSnapshot,
    QualityFlag,
    StrictFrozenModel,
    Trade,
)
from argos_dcg.domain.validation import Decimal01

ZERO = Decimal("0")
ONE = Decimal("1")


class SeverityRange(StrictFrozenModel):
    start: Decimal
    maximum: Decimal

    @model_validator(mode="after")
    def ordered(self) -> SeverityRange:
        if not self.start.is_finite() or not self.maximum.is_finite():
            raise ValueError("severity range must be finite")
        if self.start < ZERO or self.maximum <= self.start:
            raise ValueError("severity maximum must exceed a non-negative start")
        return self


DEFAULT_WEIGHTS: dict[FeatureName, Decimal] = {
    FeatureName.PRICE_RETURN_Z: Decimal("0.25"),
    FeatureName.VOLUME_RATIO: Decimal("0.20"),
    FeatureName.SPREAD_Z: Decimal("0.15"),
    FeatureName.ORDERBOOK_IMBALANCE_Z: Decimal("0.15"),
    FeatureName.TRADE_SIDE_IMBALANCE: Decimal("0.10"),
    FeatureName.TRADE_INTENSITY_RATIO: Decimal("0.10"),
    FeatureName.CROSS_EXCHANGE_DEVIATION_BPS: Decimal("0.05"),
}

DEFAULT_RANGES: dict[FeatureName, SeverityRange] = {
    FeatureName.PRICE_RETURN_Z: SeverityRange(start=Decimal("3"), maximum=Decimal("8")),
    FeatureName.VOLUME_RATIO: SeverityRange(start=Decimal("3"), maximum=Decimal("10")),
    FeatureName.SPREAD_Z: SeverityRange(start=Decimal("3"), maximum=Decimal("8")),
    FeatureName.ORDERBOOK_IMBALANCE_Z: SeverityRange(start=Decimal("3"), maximum=Decimal("8")),
    FeatureName.TRADE_SIDE_IMBALANCE: SeverityRange(start=Decimal("0.60"), maximum=Decimal("1")),
    FeatureName.TRADE_INTENSITY_RATIO: SeverityRange(start=Decimal("3"), maximum=Decimal("10")),
    FeatureName.CROSS_EXCHANGE_DEVIATION_BPS: SeverityRange(
        start=Decimal("50"), maximum=Decimal("300")
    ),
}


class DetectionPolicy(StrictFrozenModel):
    minimum_baseline_observations: int = Field(default=30, ge=2, le=100000)
    minimum_available_weight: Decimal01 = Decimal("0.60")
    candidate_threshold: Decimal01 = Decimal("0.65")
    high_threshold: Decimal01 = Decimal("0.80")
    weights: dict[FeatureName, Decimal] = Field(default_factory=lambda: dict(DEFAULT_WEIGHTS))
    ranges: dict[FeatureName, SeverityRange] = Field(default_factory=lambda: dict(DEFAULT_RANGES))
    algorithm_version: str = Field(default="argos-features-v1", min_length=1, max_length=64)

    @model_validator(mode="after")
    def complete_policy(self) -> DetectionPolicy:
        if set(self.weights) != set(FeatureName) or set(self.ranges) != set(FeatureName):
            raise ValueError("weights and severity ranges must cover every feature")
        if any(not weight.is_finite() or weight < ZERO for weight in self.weights.values()):
            raise ValueError("feature weights must be finite and non-negative")
        if sum(self.weights.values(), ZERO) != ONE:
            raise ValueError("feature weights must total exactly one")
        if self.high_threshold < self.candidate_threshold:
            raise ValueError("high threshold must not be below candidate threshold")
        return self

    @property
    def content_hash(self) -> str:
        payload = self.model_dump(mode="json")
        encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha256(encoded).hexdigest()


def linear_severity(value: Decimal, severity_range: SeverityRange) -> Decimal:
    """Map a non-negative signal monotonically to the closed interval [0, 1]."""
    if not value.is_finite():
        raise ValueError("severity input must be finite")
    if value <= severity_range.start:
        return ZERO
    if value >= severity_range.maximum:
        return ONE
    return (value - severity_range.start) / (severity_range.maximum - severity_range.start)


def median_decimal(values: Sequence[Decimal]) -> Decimal:
    if not values:
        raise ValueError("median requires at least one value")
    return median(values)


def robust_z(value: Decimal, baseline: Sequence[Decimal]) -> tuple[Decimal, frozenset[QualityFlag]]:
    """Return a finite robust z-score using MAD, IQR, then constant-baseline fallback."""
    if not value.is_finite() or not baseline or any(not item.is_finite() for item in baseline):
        raise ValueError("robust z input must be finite and baseline non-empty")
    center = median_decimal(baseline)
    deviations = [abs(item - center) for item in baseline]
    scale = median_decimal(deviations)
    if scale != ZERO:
        return Decimal("0.67448975") * (value - center) / scale, frozenset()

    ordered = sorted(baseline)
    midpoint = len(ordered) // 2
    lower = ordered[:midpoint]
    upper = ordered[midpoint + (len(ordered) % 2) :]
    if lower and upper:
        iqr = median_decimal(upper) - median_decimal(lower)
        scale = iqr / Decimal("1.349")
    if scale == ZERO:
        return ZERO, frozenset({QualityFlag.CONSTANT_BASELINE})
    return (value - center) / scale, frozenset()


def _within(timestamp: datetime, start: datetime, end: datetime) -> bool:
    return start <= timestamp < end


def _split_trades(window: MarketWindow) -> tuple[list[Trade], list[Trade]]:
    baseline = [
        item
        for item in window.trades
        if _within(item.occurred_at, window.baseline.start, window.baseline.end)
    ]
    current = [
        item
        for item in window.trades
        if _within(item.occurred_at, window.current.start, window.current.end)
    ]
    return sorted(baseline, key=lambda item: item.occurred_at), sorted(
        current, key=lambda item: item.occurred_at
    )


def _split_books(window: MarketWindow) -> tuple[list[OrderBookSnapshot], list[OrderBookSnapshot]]:
    baseline = [
        item
        for item in window.orderbooks
        if _within(item.captured_at, window.baseline.start, window.baseline.end)
    ]
    current = [
        item
        for item in window.orderbooks
        if _within(item.captured_at, window.current.start, window.current.end)
    ]
    return sorted(baseline, key=lambda item: item.captured_at), sorted(
        current, key=lambda item: item.captured_at
    )


def _returns(items: Sequence[Trade]) -> list[Decimal]:
    values: list[Decimal] = []
    for previous, current in pairwise(items):
        values.append((current.price / previous.price).ln())
    return values


def _book_spread(item: OrderBookSnapshot) -> Decimal:
    ask = item.levels[0].ask_price
    bid = item.levels[0].bid_price
    midpoint = (ask + bid) / Decimal("2")
    return (ask - bid) / midpoint


def _book_imbalance(item: OrderBookSnapshot) -> Decimal | None:
    bid = sum((level.bid_quantity for level in item.levels), ZERO)
    ask = sum((level.ask_quantity for level in item.levels), ZERO)
    if bid + ask == ZERO:
        return None
    return (bid - ask) / (bid + ask)


def _bucket_values(
    trades: Sequence[Trade], *, start: datetime, bucket_seconds: int, mode: str
) -> list[Decimal]:
    buckets: defaultdict[int, Decimal] = defaultdict(lambda: ZERO)
    for trade in trades:
        offset = int((trade.occurred_at - start).total_seconds())
        index = max(0, offset // bucket_seconds)
        buckets[index] += trade.quantity if mode == "volume" else ONE
    if not buckets:
        return []
    return [buckets[index] for index in range(max(buckets) + 1)]


def _unavailable(name: FeatureName) -> FeatureValue:
    return FeatureValue(
        name=name,
        available=False,
        quality_flags=frozenset({QualityFlag.INSUFFICIENT_OBSERVATIONS}),
    )


def _z_feature(
    name: FeatureName,
    current_values: Sequence[Decimal],
    baseline_values: Sequence[Decimal],
    policy: DetectionPolicy,
) -> FeatureValue:
    if not current_values or len(baseline_values) < policy.minimum_baseline_observations:
        return _unavailable(name)
    value, flags = robust_z(median_decimal(current_values), baseline_values)
    severity = linear_severity(abs(value), policy.ranges[name])
    return FeatureValue(
        name=name,
        raw_value=value,
        severity=severity,
        available=True,
        quality_flags=flags,
    )


def weighted_score(
    features: Sequence[FeatureValue], policy: DetectionPolicy
) -> tuple[Decimal, Decimal | None, dict[FeatureName, Decimal]]:
    available = [feature for feature in features if feature.available]
    available_weight = sum((policy.weights[item.name] for item in available), ZERO)
    if available_weight < policy.minimum_available_weight:
        return available_weight, None, {}
    contributions = {
        item.name: policy.weights[item.name] * (item.severity or ZERO) / available_weight
        for item in available
    }
    return available_weight, sum(contributions.values(), ZERO), contributions


class FeatureEngine:
    """Calculate all seven explainable features without external I/O."""

    def calculate(
        self,
        window: MarketWindow,
        policy: DetectionPolicy,
        *,
        reference_prices: Sequence[Decimal] = (),
    ) -> FeatureVector:
        baseline_trades, current_trades = _split_trades(window)
        baseline_books, current_books = _split_books(window)
        features: list[FeatureValue] = []

        features.append(
            _z_feature(
                FeatureName.PRICE_RETURN_Z,
                _returns(current_trades),
                _returns(baseline_trades),
                policy,
            )
        )

        bucket_seconds = int((window.current.end - window.current.start).total_seconds())
        baseline_volumes = _bucket_values(
            baseline_trades,
            start=window.baseline.start,
            bucket_seconds=bucket_seconds,
            mode="volume",
        )
        current_volume = sum((item.quantity for item in current_trades), ZERO)
        if len(baseline_trades) < policy.minimum_baseline_observations or not baseline_volumes:
            features.append(_unavailable(FeatureName.VOLUME_RATIO))
        else:
            baseline_volume = median_decimal(baseline_volumes)
            flags: frozenset[QualityFlag] = frozenset()
            if baseline_volume == ZERO:
                ratio = policy.ranges[FeatureName.VOLUME_RATIO].maximum if current_volume else ZERO
                flags = frozenset({QualityFlag.ZERO_BASELINE})
            else:
                ratio = current_volume / baseline_volume
            features.append(
                FeatureValue(
                    name=FeatureName.VOLUME_RATIO,
                    raw_value=ratio,
                    severity=linear_severity(ratio, policy.ranges[FeatureName.VOLUME_RATIO]),
                    available=True,
                    quality_flags=flags,
                )
            )

        features.append(
            _z_feature(
                FeatureName.SPREAD_Z,
                [_book_spread(item) for item in current_books],
                [_book_spread(item) for item in baseline_books],
                policy,
            )
        )
        features.append(
            _z_feature(
                FeatureName.ORDERBOOK_IMBALANCE_Z,
                [value for item in current_books if (value := _book_imbalance(item)) is not None],
                [value for item in baseline_books if (value := _book_imbalance(item)) is not None],
                policy,
            )
        )

        buy = sum((item.quantity for item in current_trades if item.side.value == "buy"), ZERO)
        sell = sum((item.quantity for item in current_trades if item.side.value == "sell"), ZERO)
        if buy + sell == ZERO:
            features.append(_unavailable(FeatureName.TRADE_SIDE_IMBALANCE))
        else:
            imbalance = (buy - sell) / (buy + sell)
            features.append(
                FeatureValue(
                    name=FeatureName.TRADE_SIDE_IMBALANCE,
                    raw_value=imbalance,
                    severity=linear_severity(
                        abs(imbalance), policy.ranges[FeatureName.TRADE_SIDE_IMBALANCE]
                    ),
                    available=True,
                )
            )

        baseline_counts = _bucket_values(
            baseline_trades,
            start=window.baseline.start,
            bucket_seconds=bucket_seconds,
            mode="count",
        )
        if len(baseline_trades) < policy.minimum_baseline_observations or not baseline_counts:
            features.append(_unavailable(FeatureName.TRADE_INTENSITY_RATIO))
        else:
            baseline_count = median_decimal(baseline_counts)
            current_count = Decimal(len(current_trades))
            flags = frozenset()
            if baseline_count == ZERO:
                ratio = (
                    policy.ranges[FeatureName.TRADE_INTENSITY_RATIO].maximum
                    if current_count
                    else ZERO
                )
                flags = frozenset({QualityFlag.ZERO_BASELINE})
            else:
                ratio = current_count / baseline_count
            features.append(
                FeatureValue(
                    name=FeatureName.TRADE_INTENSITY_RATIO,
                    raw_value=ratio,
                    severity=linear_severity(
                        ratio, policy.ranges[FeatureName.TRADE_INTENSITY_RATIO]
                    ),
                    available=True,
                    quality_flags=flags,
                )
            )

        valid_references = [
            price for price in reference_prices if price.is_finite() and price > ZERO
        ]
        current_prices = [item.price for item in current_trades]
        if len(valid_references) < 2 or not current_prices:
            features.append(_unavailable(FeatureName.CROSS_EXCHANGE_DEVIATION_BPS))
        else:
            exchange_price = current_prices[-1]
            reference = median_decimal(valid_references)
            deviation_bps = abs(exchange_price - reference) / reference * Decimal("10000")
            features.append(
                FeatureValue(
                    name=FeatureName.CROSS_EXCHANGE_DEVIATION_BPS,
                    raw_value=deviation_bps,
                    severity=linear_severity(
                        deviation_bps,
                        policy.ranges[FeatureName.CROSS_EXCHANGE_DEVIATION_BPS],
                    ),
                    available=True,
                )
            )

        available_weight, score, contributions = weighted_score(features, policy)
        completed = tuple(
            item.model_copy(update={"contribution": contributions.get(item.name)})
            for item in features
        )
        identity = "|".join(
            (
                window.exchange.value,
                window.market,
                window.evaluation_at.isoformat(),
                policy.content_hash,
            )
        )
        return FeatureVector(
            feature_vector_id=f"fv:{hashlib.sha256(identity.encode()).hexdigest()[:32]}",
            exchange=window.exchange,
            market=window.market,
            evaluation_at=window.evaluation_at,
            current=window.current,
            baseline=window.baseline,
            features=completed,
            available_weight=available_weight,
            score=score,
            algorithm_version=policy.algorithm_version,
            policy_hash=policy.content_hash,
        )


class AnomalyDetector:
    def detect(self, vector: FeatureVector, policy: DetectionPolicy) -> AnomalyEvent | None:
        if vector.score is None or vector.score < policy.candidate_threshold:
            return None
        digest = hashlib.sha256(
            f"{vector.feature_vector_id}|{policy.candidate_threshold}".encode()
        ).hexdigest()[:32]
        severity = (
            CandidateSeverity.HIGH
            if vector.score >= policy.high_threshold
            else CandidateSeverity.CANDIDATE
        )
        return AnomalyEvent(
            event_id=f"event:{digest}",
            feature_vector_id=vector.feature_vector_id,
            exchange=vector.exchange,
            market=vector.market,
            evaluation_at=vector.evaluation_at,
            score=vector.score,
            threshold=policy.candidate_threshold,
            candidate_severity=severity,
            status=AnalysisStatus.PENDING_ANALYSIS,
            created_at=vector.evaluation_at,
        )


def available_feature_names(features: Iterable[FeatureValue]) -> frozenset[FeatureName]:
    return frozenset(item.name for item in features if item.available)
