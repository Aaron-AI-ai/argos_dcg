from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from hypothesis import given
from hypothesis import strategies as st

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.domain.models import ExchangeId, Market, Trade
from argos_dcg.domain.validation import normalize_market_symbol
from argos_dcg.security.crypto import AesGcmCipher
from tests.property.strategies import market_symbols, trades


@given(trades)
def test_trade_json_round_trip(trade: Trade) -> None:
    encoded = trade.model_dump_json()
    assert type(trade).model_validate_json(encoded) == trade


@given(st.binary(max_size=4096), st.from_regex(r"ctx:[A-Za-z0-9]{1,32}", fullmatch=True))
def test_cipher_round_trip(plaintext: bytes, context: str) -> None:
    cipher = AesGcmCipher(bytes(range(32)), key_id="property-key")
    assert cipher.decrypt(cipher.encrypt(plaintext, context), context) == plaintext


@given(market_symbols)
def test_market_normalization_is_idempotent(symbol: str) -> None:
    assert normalize_market_symbol(normalize_market_symbol(symbol)) == normalize_market_symbol(
        symbol
    )


@given(
    st.lists(
        st.text(alphabet=st.characters(blacklist_categories=("Cs",)), min_size=1, max_size=50),
        min_size=0,
        max_size=20,
    )
)
def test_audit_append_preserves_chain(details: list[str]) -> None:
    with TemporaryDirectory() as directory:
        cipher = AesGcmCipher(bytes(range(32)), key_id="audit-property")
        repository = SQLiteRepository(Path(directory) / "audit.db", cipher)
        repository.initialize()
        now = datetime(2026, 1, 1, tzinfo=UTC)
        assert repository.verify_audit() == (True, None)
        for index, detail in enumerate(details):
            repository.append_audit(
                actor="property",
                action="append",
                resource=f"item:{index}",
                result="succeeded",
                correlation_id=f"corr:{index}",
                occurred_at=now,
                detail={"value": detail},
            )
            assert repository.verify_audit() == (True, None)


@given(st.lists(st.booleans(), min_size=1, max_size=20))
def test_market_upsert_matches_set_model(active_values: list[bool]) -> None:
    with TemporaryDirectory() as directory:
        cipher = AesGcmCipher(bytes(range(32)), key_id="market-property")
        repository = SQLiteRepository(Path(directory) / "market.db", cipher)
        repository.initialize()
        now = datetime(2026, 1, 1, tzinfo=UTC)
        for active in active_values:
            repository.upsert_markets(
                (
                    Market(
                        exchange=ExchangeId.UPBIT,
                        symbol="KRW-USDT",
                        quote_asset="KRW",
                        base_asset="USDT",
                        active=active,
                        discovered_at=now,
                    ),
                )
            )
        stored = repository.list_markets(active_only=False)
        assert len(stored) == 1
        assert stored[0].active is active_values[-1]
