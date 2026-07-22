from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from argos_dcg.domain.models import (
    Candle,
    ExchangeId,
    Market,
    MarketWindow,
    TimeInterval,
)
from argos_dcg.settings import load_settings


def test_market_symbol_is_normalized() -> None:
    market = Market(
        exchange=ExchangeId.UPBIT,
        symbol="krw-usdt",
        quote_asset="KRW",
        base_asset="USDT",
        discovered_at=datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert market.symbol == "KRW-USDT"


def test_naive_datetime_is_rejected() -> None:
    with pytest.raises(ValidationError, match="timezone-aware"):
        Market(
            exchange=ExchangeId.UPBIT,
            symbol="KRW-USDT",
            quote_asset="KRW",
            base_asset="USDT",
            discovered_at=datetime(2026, 1, 1),
        )


def test_incoherent_candle_is_rejected(fixed_now: datetime) -> None:
    with pytest.raises(ValidationError, match="inconsistent"):
        Candle(
            exchange=ExchangeId.BITHUMB,
            market="KRW-USDT",
            interval_seconds=60,
            opened_at=fixed_now,
            open=Decimal("100"),
            high=Decimal("99"),
            low=Decimal("98"),
            close=Decimal("100"),
            volume=Decimal("1"),
        )


def test_market_window_rejects_overlap(fixed_now: datetime) -> None:
    with pytest.raises(ValidationError, match="must not overlap"):
        MarketWindow(
            exchange=ExchangeId.UPBIT,
            market="KRW-USDT",
            evaluation_at=fixed_now,
            baseline=TimeInterval(
                start=fixed_now - timedelta(hours=1),
                end=fixed_now - timedelta(minutes=4),
            ),
            current=TimeInterval(
                start=fixed_now - timedelta(minutes=5),
                end=fixed_now,
            ),
        )


def test_public_provider_catalog_needs_no_api_key() -> None:
    catalog = [
        {
            "provider": "openai",
            "model": "safe-model-name",
            "base_url": "https://api.openai.com/v1",
            "enabled": True,
        }
    ]
    settings = load_settings(
        Path("config/default.toml"),
        environ={"ARGOS_LLM_CATALOG_JSON": json.dumps(catalog)},
    )
    assert settings.llm_providers == ()
    assert settings.provider_choices() == (("openai", "safe-model-name"),)
    status = settings.safe_provider_status()[0]
    assert status["base_url"] == "https://api.openai.com/v1"
