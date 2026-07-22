from __future__ import annotations

from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st

from argos_dcg.domain.analytics import DetectionPolicy, linear_severity, weighted_score
from argos_dcg.domain.models import FeatureName, FeatureValue
from argos_dcg.domain.reporting import canonicalize_url

decimal_01 = st.decimals(
    min_value=Decimal("0"),
    max_value=Decimal("1"),
    places=6,
    allow_nan=False,
    allow_infinity=False,
)


@given(decimal_01, decimal_01)
def test_severity_is_bounded_and_monotonic(left: Decimal, right: Decimal) -> None:
    severity_range = DetectionPolicy().ranges[FeatureName.TRADE_SIDE_IMBALANCE]
    low, high = sorted((left, right))
    low_result = linear_severity(low, severity_range)
    high_result = linear_severity(high, severity_range)
    assert Decimal("0") <= low_result <= high_result <= Decimal("1")


@given(st.lists(decimal_01, min_size=len(FeatureName), max_size=len(FeatureName)))
def test_weighted_score_matches_reference(severities: list[Decimal]) -> None:
    policy = DetectionPolicy()
    features = tuple(
        FeatureValue(name=name, raw_value=value, severity=value, available=True)
        for name, value in zip(FeatureName, severities, strict=True)
    )
    available, score, contributions = weighted_score(features, policy)
    expected = sum(
        (policy.weights[name] * value for name, value in zip(FeatureName, severities, strict=True)),
        Decimal("0"),
    )
    assert available == Decimal("1")
    assert score == expected
    assert sum(contributions.values(), Decimal("0")) == expected


@given(
    st.sampled_from(
        (
            "https://example.com/a",
            "https://EXAMPLE.com:443/a?b=2&a=1#x",
            "https://news.example.org/",
        )
    )
)
def test_canonical_url_is_idempotent(value: str) -> None:
    once = canonicalize_url(value)
    assert canonicalize_url(once) == once
