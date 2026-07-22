from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from argos_dcg.domain.models import Trade
from argos_dcg.ports.exchanges import ensure_chronological
from tests.property.strategies import trades


@given(st.lists(trades, min_size=0, max_size=100))
def test_trade_chronological_normalization_preserves_multiset(values: list[Trade]) -> None:
    ordered = ensure_chronological(values)
    assert sorted(item.trade_key for item in ordered) == sorted(item.trade_key for item in values)
    assert [item.occurred_at for item in ordered] == sorted(item.occurred_at for item in values)
