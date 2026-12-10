"""API key handling: keys are generated once, shown once, stored hashed (SHA-256)."""

import hashlib
import hmac
import secrets

KEY_PREFIX = "a4b_"


def new_api_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


def hash_key(api_key: str) -> str:
    return hashlib.sha256(api_key.encode("utf-8")).hexdigest()


def key_matches(presented: str, stored_hash: str) -> bool:
    return hmac.compare_digest(hash_key(presented), stored_hash)


def hash_payload(payload: str) -> str:
    """Fingerprint used for submission dedupe."""
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
