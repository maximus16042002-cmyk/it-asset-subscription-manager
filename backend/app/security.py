"""Passwords and login tokens.

Passwords
    Stored as  pbkdf2_sha256$<iterations>$<salt>$<hash>  (salt and hash are
    base64). PBKDF2-SHA256 is in Python's standard library, so there is no
    extra crypto dependency. The plain password is never stored or logged.

Tokens
    After a successful login the API returns a signed JWT (HS256). The
    browser sends it back as  Authorization: Bearer <token>. The token holds
    only the user id and role; the user row is re-read on every request, so
    deactivating a user or changing their role takes effect immediately.
"""
import base64
import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta

import jwt

from app.config import get_settings

PBKDF2_ITERATIONS = 600_000
_ALGORITHM = "HS256"


def _b64(raw: bytes) -> str:
    return base64.b64encode(raw).decode("ascii")


def hash_password(password: str, *, iterations: int = PBKDF2_ITERATIONS, salt: bytes | None = None) -> str:
    salt = salt or secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, iterations)
    return f"pbkdf2_sha256${iterations}${_b64(salt)}${_b64(digest)}"


def verify_password(password: str, stored: str) -> bool:
    """True if `password` matches the stored hash. Any malformed hash is a no-match."""
    try:
        scheme, iterations, salt_b64, hash_b64 = stored.split("$")
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(hash_b64)
        actual = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, int(iterations))
    except (ValueError, TypeError):
        return False
    # compare_digest takes the same time whether the first or last byte differs
    return hmac.compare_digest(actual, expected)


# Used when the username does not exist, so a wrong username takes about as
# long to reject as a wrong password (no timing hint about which usernames exist).
_DUMMY_HASH = hash_password("not-a-real-password", salt=b"\x00" * 16)


def burn_time_for_unknown_user(password: str) -> None:
    verify_password(password, _DUMMY_HASH)


def create_access_token(user_id: int, role: str) -> tuple[str, int]:
    """Returns (token, lifetime in seconds)."""
    settings = get_settings()
    lifetime = settings.jwt_expire_minutes * 60
    now = datetime.now(UTC)
    payload = {"sub": str(user_id), "role": role, "iat": now, "exp": now + timedelta(seconds=lifetime)}
    return jwt.encode(payload, settings.jwt_secret, algorithm=_ALGORITHM), lifetime


def decode_access_token(token: str) -> dict:
    """Raises jwt.InvalidTokenError (incl. ExpiredSignatureError) if the token is bad."""
    return jwt.decode(token, get_settings().jwt_secret, algorithms=[_ALGORITHM],
                      options={"require": ["sub", "exp"]})
