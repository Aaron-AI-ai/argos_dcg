from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from argos_dcg.adapters.storage.sqlite import SQLiteRepository
from argos_dcg.security.crypto import AesGcmCipher


@pytest.fixture
def fixed_now() -> datetime:
    return datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)


@pytest.fixture
def cipher() -> AesGcmCipher:
    return AesGcmCipher(bytes(range(32)), key_id="test-v1")


@pytest.fixture
def repository(tmp_path: Path, cipher: AesGcmCipher) -> SQLiteRepository:
    result = SQLiteRepository(tmp_path / "argos.db", cipher)
    result.initialize()
    return result
