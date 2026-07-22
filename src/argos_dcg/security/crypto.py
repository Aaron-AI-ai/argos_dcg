"""Context-bound AES-GCM encryption for protected persistence fields."""

from __future__ import annotations

import base64
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from pydantic import Field

from argos_dcg.domain.errors import ConfigurationError, DataIntegrityError
from argos_dcg.domain.models import StrictFrozenModel


class EncryptedEnvelope(StrictFrozenModel):
    version: int = Field(default=1, ge=1, le=1)
    key_id: str = Field(min_length=1, max_length=64)
    nonce: str = Field(min_length=16, max_length=32)
    ciphertext: str = Field(min_length=16, max_length=2_000_000)


class AesGcmCipher:
    def __init__(self, key: bytes, *, key_id: str) -> None:
        if len(key) != 32:
            raise ConfigurationError("AES-GCM key must contain exactly 32 bytes")
        if not key_id or len(key_id) > 64:
            raise ConfigurationError("encryption key identifier is invalid")
        self._cipher = AESGCM(key)
        self.key_id = key_id

    @classmethod
    def from_base64(cls, value: str, *, key_id: str) -> AesGcmCipher:
        try:
            key = base64.b64decode(value, validate=True)
        except (ValueError, TypeError) as error:
            raise ConfigurationError("encryption key is not valid base64") from error
        return cls(key, key_id=key_id)

    @staticmethod
    def generate_base64_key() -> str:
        return base64.b64encode(AESGCM.generate_key(bit_length=256)).decode("ascii")

    def encrypt(self, plaintext: bytes, context: str) -> EncryptedEnvelope:
        if not context or len(context) > 500:
            raise ConfigurationError("encryption context is empty or too long")
        nonce = os.urandom(12)
        ciphertext = self._cipher.encrypt(nonce, plaintext, context.encode())
        return EncryptedEnvelope(
            key_id=self.key_id,
            nonce=base64.b64encode(nonce).decode("ascii"),
            ciphertext=base64.b64encode(ciphertext).decode("ascii"),
        )

    def decrypt(self, envelope: EncryptedEnvelope, context: str) -> bytes:
        if envelope.key_id != self.key_id:
            raise DataIntegrityError("encrypted payload references an unavailable key")
        try:
            nonce = base64.b64decode(envelope.nonce, validate=True)
            ciphertext = base64.b64decode(envelope.ciphertext, validate=True)
            return self._cipher.decrypt(nonce, ciphertext, context.encode())
        except (InvalidTag, ValueError, TypeError) as error:
            raise DataIntegrityError("encrypted payload authentication failed") from error
