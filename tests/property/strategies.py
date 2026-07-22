"""Reusable bounded Hypothesis strategies for Argos domain properties."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from hypothesis import strategies as st

from argos_dcg.domain.models import ExchangeId, Side, Trade

utc_datetimes = st.datetimes(
    min_value=datetime(2020, 1, 1),
    max_value=datetime(2035, 12, 31, 23, 59, 59),
    timezones=st.just(UTC),
)
positive_decimals = st.decimals(
    min_value=Decimal("0.00000001"),
    max_value=Decimal("1000000000"),
    places=8,
    allow_nan=False,
    allow_infinity=False,
)
market_symbols = st.sampled_from(("KRW-USDT", "KRW-USDC", "KRW-BTC", "USDT-BTC"))

trades = st.builds(
    Trade,
    trade_key=st.uuids().map(lambda value: f"trade:{value.hex}"),
    exchange=st.sampled_from(tuple(ExchangeId)),
    market=market_symbols,
    provider_trade_id=st.none() | st.uuids().map(lambda value: value.hex),
    occurred_at=utc_datetimes,
    price=positive_decimals,
    quantity=positive_decimals,
    side=st.sampled_from(tuple(Side)),
    source_precision=st.sampled_from(("second", "millisecond", "microsecond")),
)
