from datetime import datetime, timedelta, timezone
from secrets import token_urlsafe
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

from app.core.config import settings

_password_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=2)
ALGORITHM = "HS256"


def hash_password(password: str) -> str:
    return _password_hasher.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return _password_hasher.verify(hashed, password)
    except (VerificationError, InvalidHashError):
        return False


def create_access_token(subject: str) -> tuple[str, str, datetime]:
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(minutes=settings.access_token_minutes)
    jti = token_urlsafe(32)
    payload = {"sub": subject, "jti": jti, "iat": now, "exp": expires_at}
    return jwt.encode(payload, settings.secret_key, algorithm=ALGORITHM), jti, expires_at


def decode_access_token(token: str) -> dict[str, Any] | None:
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[ALGORITHM])
        subject = payload.get("sub")
        jti = payload.get("jti")
        if not isinstance(subject, str) or not subject.isdigit() or not isinstance(jti, str):
            return None
        return payload
    except jwt.PyJWTError:
        return None
