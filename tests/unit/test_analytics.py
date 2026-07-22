from __future__ import annotations

from datetime import datetime, timedelta
from decimal import Decimal

import pytest

from argos_dcg.domain.analytics import (
    AnomalyDetector,
    DetectionPolicy,
    FeatureEngine,
    available_feature_names,
    linear_severity,
    median_decimal,
    robust_z,
    weighted_score,
)
from argos_dcg.domain.models import (
    CandidateSeverity,
    ExchangeId,
    FeatureName,
    FeatureValue,
    MarketWindow,
    OrderBookLevel,
    OrderBookSnapshot,
    QualityFlag,
    Side,
    TimeInterval,
    Trade,
)


def test_weighted_score_matches_simple_oracle() -> None:
    policy = DetectionPolicy()
    features = tuple(
        FeatureValue(
            name=name,
            raw_value=Decimal(index) / 10,
            severity=Decimal(index) / 10,
            available=True,
        )
        for index, name in enumerate(FeatureName, start=1)
    )
    available, score, contributions = weighted_score(features, policy)
    expected = sum(policy.weights[item.name] * (item.severity or Decimal("0")) for item in features)
    assert available == Decimal("1")
    assert score == expected
    assert sum(contributions.values()) == expected


def test_constant_baseline_is_finite_zero() -> None:
    value, flags = robust_z(Decimal("10"), [Decimal("10")] * 30)
    assert value == 0
    assert flags == frozenset({QualityFlag.CONSTANT_BASELINE})


def test_linear_severity_boundaries() -> None:
    severity_range = DetectionPolicy().ranges[FeatureName.PRICE_RETURN_Z]
    assert linear_severity(Decimal("1"), severity_range) == 0
    assert linear_severity(Decimal("10"), severity_range) == 1


def test_robust_statistics_validation_and_iqr_fallback() -> None:
    with pytest.raises(ValueError, match="at least one"):
        median_decimal([])
    with pytest.raises(ValueError, match="finite"):
        robust_z(Decimal("NaN"), [Decimal("1")])
    value, flags = robust_z(
        Decimal("3"), [Decimal("1"), Decimal("1"), Decimal("1"), Decimal("1"), Decimal("2")]
    )
    assert value > 0
    assert not flags
    with pytest.raises(ValueError, match="finite"):
        linear_severity(Decimal("NaN"), DetectionPolicy().ranges[FeatureName.PRICE_RETURN_Z])


def _trade(index: int, occurred_at: datetime, price: str, quantity: str) -> Trade:
    return Trade(
        trade_key=f"trade:analytics:{index}",
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        occurred_at=occurred_at,
        price=Decimal(price),
        quantity=Decimal(quantity),
        side=Side.BUY if index % 2 else Side.SELL,
    )


def _book(index: int, captured_at: datetime, ask: str, bid: str) -> OrderBookSnapshot:
    return OrderBookSnapshot(
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        captured_at=captured_at,
        levels=(
            OrderBookLevel(
                ask_price=Decimal(ask),
                ask_quantity=Decimal("1"),
                bid_price=Decimal(bid),
                bid_quantity=Decimal(str(index + 2)),
            ),
        ),
    )


def test_feature_engine_calculates_all_signals_and_detector_levels(fixed_now: datetime) -> None:
    baseline = TimeInterval(
        start=fixed_now - timedelta(minutes=35),
        end=fixed_now - timedelta(minutes=5),
    )
    current = TimeInterval(start=fixed_now - timedelta(minutes=5), end=fixed_now)
    baseline_trades = tuple(
        _trade(
            index,
            baseline.start + timedelta(minutes=index * 4),
            str(Decimal("100") + Decimal(index) / Decimal("10")),
            "1",
        )
        for index in range(7)
    )
    current_trades = (
        _trade(10, current.start + timedelta(minutes=1), "100", "10"),
        _trade(11, current.start + timedelta(minutes=2), "120", "10"),
        _trade(12, current.start + timedelta(minutes=3), "145", "10"),
    )
    baseline_books = tuple(
        _book(index, baseline.start + timedelta(minutes=index * 4), "101", "99")
        for index in range(7)
    )
    current_books = (
        _book(20, current.start + timedelta(minutes=1), "130", "90"),
        _book(21, current.start + timedelta(minutes=2), "135", "88"),
    )
    window = MarketWindow(
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        evaluation_at=fixed_now,
        baseline=baseline,
        current=current,
        trades=(*baseline_trades, *current_trades),
        orderbooks=(*baseline_books, *current_books),
    )
    policy = DetectionPolicy(minimum_baseline_observations=2)
    vector = FeatureEngine().calculate(
        window,
        policy,
        reference_prices=(Decimal("99"), Decimal("101"), Decimal("NaN")),
    )
    assert available_feature_names(vector.features) == frozenset(FeatureName)
    assert vector.score is not None
    high = AnomalyDetector().detect(vector.model_copy(update={"score": Decimal("0.9")}), policy)
    candidate = AnomalyDetector().detect(
        vector.model_copy(update={"score": Decimal("0.7")}), policy
    )
    assert high is not None and high.candidate_severity is CandidateSeverity.HIGH
    assert candidate is not None and candidate.candidate_severity is CandidateSeverity.CANDIDATE
    assert AnomalyDetector().detect(vector.model_copy(update={"score": None}), policy) is None


def test_empty_window_marks_features_unavailable_and_score_absent(fixed_now: datetime) -> None:
    window = MarketWindow(
        exchange=ExchangeId.UPBIT,
        market="KRW-USDT",
        evaluation_at=fixed_now,
        baseline=TimeInterval(
            start=fixed_now - timedelta(minutes=65),
            end=fixed_now - timedelta(minutes=5),
        ),
        current=TimeInterval(start=fixed_now - timedelta(minutes=5), end=fixed_now),
    )
    vector = FeatureEngine().calculate(window, DetectionPolicy())
    assert not available_feature_names(vector.features)
    assert vector.score is None
    available_weight, score, contributions = weighted_score(vector.features, DetectionPolicy())
    assert available_weight == 0 and score is None and not contributions
