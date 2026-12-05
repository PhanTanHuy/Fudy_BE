import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import jwt
from pwdlib import PasswordHash
from sqlalchemy.orm import Session

from app.core.config import (
    APP_ENV,
    AUTH_TEST_OTP_ENABLED,
    JWT_ACCESS_TOKEN_MINUTES,
    JWT_ISSUER,
    JWT_REFRESH_TOKEN_DAYS,
    JWT_SECRET_KEY,
    TEST_OTP_CODE,
)
from app.models.auth import RefreshSession
from app.models.identity import User


password_hasher = PasswordHash.recommended()
DUMMY_PASSWORD_HASH = password_hasher.hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)


def create_otp_hash(challenge_id: UUID) -> str:
    if not AUTH_TEST_OTP_ENABLED or APP_ENV not in {"development", "test"}:
        raise RuntimeError("The fixed OTP is disabled outside an explicitly enabled development environment.")
    return hashlib.sha256(f"{challenge_id}:{TEST_OTP_CODE}".encode("utf-8")).hexdigest()


def verify_otp(challenge_id: UUID, submitted_code: str, expected_hash: str) -> bool:
    submitted_hash = hashlib.sha256(f"{challenge_id}:{submitted_code}".encode("utf-8")).hexdigest()
    return secrets.compare_digest(submitted_hash, expected_hash)


def create_access_token(user: User, now: datetime | None = None) -> str:
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(minutes=JWT_ACCESS_TOKEN_MINUTES)
    return jwt.encode(
        {
            "sub": str(user.id),
            "roles": [role.name.value for role in user.roles],
            "typ": "access",
            "jti": secrets.token_hex(16),
            "iat": issued_at,
            "exp": expires_at,
            "iss": JWT_ISSUER,
        },
        JWT_SECRET_KEY,
        algorithm="HS256",
    )


def create_refresh_token(user_id: UUID, jti: str, now: datetime | None = None) -> tuple[str, datetime]:
    issued_at = now or datetime.now(UTC)
    expires_at = issued_at + timedelta(days=JWT_REFRESH_TOKEN_DAYS)
    token = jwt.encode(
        {
            "sub": str(user_id),
            "typ": "refresh",
            "jti": jti,
            "iat": issued_at,
            "exp": expires_at,
            "iss": JWT_ISSUER,
        },
        JWT_SECRET_KEY,
        algorithm="HS256",
    )
    return token, expires_at


def issue_refresh_session(db: Session, user: User) -> tuple[str, datetime]:
    jti = secrets.token_urlsafe(24)
    token, expires_at = create_refresh_token(user.id, jti)
    db.add(RefreshSession(jti=jti, user_id=user.id, expires_at=expires_at))
    return token, expires_at


def decode_token(token: str, expected_type: str) -> dict[str, Any]:
    claims = jwt.decode(
        token,
        JWT_SECRET_KEY,
        algorithms=["HS256"],
        issuer=JWT_ISSUER,
        options={"require": ["sub", "typ", "jti", "iat", "exp", "iss"]},
    )
    if claims.get("typ") != expected_type:
        raise jwt.InvalidTokenError("Unexpected token type.")
    return claims


def utc_now() -> datetime:
    return datetime.now(UTC)
