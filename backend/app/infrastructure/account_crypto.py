"""Account numbers are stored encrypted (AES-256-GCM) and matched by a keyed hash."""

import base64
import hashlib
import hmac
import secrets

from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings

NONCE_BYTES = 12


def _key(name: str) -> bytes:
    return base64.b64decode(getattr(get_settings(), name).get_secret_value())


def encrypt(account_no: str) -> bytes:
    nonce = secrets.token_bytes(NONCE_BYTES)
    return nonce + AESGCM(_key("account_encryption_key")).encrypt(nonce, account_no.encode(), None)


def decrypt(stored: bytes) -> str:
    nonce, ciphertext = stored[:NONCE_BYTES], stored[NONCE_BYTES:]
    return AESGCM(_key("account_encryption_key")).decrypt(nonce, ciphertext, None).decode()


def fingerprint(account_no: str) -> str:
    return hmac.new(_key("account_hash_key"), account_no.encode(), hashlib.sha256).hexdigest()
