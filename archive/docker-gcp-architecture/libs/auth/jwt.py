"""JWT utility functions for issuing and verifying access tokens."""

from __future__ import annotations

import os
import secrets
import warnings
from datetime import datetime, timedelta, timezone
from typing import Any, Dict

import jwt


class JWTError(Exception):
    """Base class for JWT-related errors."""


class JWTConfigurationError(JWTError):
    """Raised when JWT configuration is invalid."""


class JWTValidationError(JWTError):
    """Raised when token validation fails."""


class JWTExpiredSignatureError(JWTValidationError):
    """Raised when a token has expired."""


def _load_secret() -> str:
    secret = os.getenv("JWT_SECRET")
    allow_insecure = os.getenv("ALLOW_INSECURE_JWT", "false").lower() == "true"

    if not secret:
        if not allow_insecure:
            warnings.warn(
                "JWT_SECRET not set; using insecure development secret. "
                "Set JWT_SECRET or ALLOW_INSECURE_JWT=true for local development.",
                RuntimeWarning,
                stacklevel=2,
            )
        secret = "dev-secret-INSECURE-change-in-production"

    if len(secret) < 32:
        raise JWTConfigurationError("JWT_SECRET must be at least 32 characters long")

    return secret


JWT_SECRET = _load_secret()
ALLOW_INSECURE_JWT = os.getenv("ALLOW_INSECURE_JWT", "false").lower() == "true"
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
JWT_REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "30"))


def _build_base_payload(*, user_id: str, role: str, token_type: str) -> Dict[str, Any]:
    now = datetime.now(timezone.utc)
    payload: Dict[str, Any] = {
        "sub": user_id,
        "role": role,
        "type": token_type,
        "iat": int(now.timestamp()),
        "jti": secrets.token_hex(16),
    }
    return payload


def create_access_token(
    *,
    user_id: str,
    role: str,
    account_id: str | None = None,
    client_id: str | None = None,
    email: str | None = None,
    expires_delta: timedelta | None = None,
    extra_claims: Dict[str, Any] | None = None,
) -> str:
    """Create a signed JWT access token."""

    payload = _build_base_payload(user_id=user_id, role=role, token_type="access")
    expiry = expires_delta or timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    payload["exp"] = int((datetime.now(timezone.utc) + expiry).timestamp())

    if account_id:
        payload["account_id"] = account_id
    if client_id:
        payload["client_id"] = client_id
    if email:
        payload["email"] = email
    if extra_claims:
        payload.update(extra_claims)

    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def create_refresh_token(*, user_id: str, role: str) -> str:
    """Create a signed JWT refresh token."""

    payload = _build_base_payload(user_id=user_id, role=role, token_type="refresh")
    expiry = timedelta(days=JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    payload["exp"] = int((datetime.now(timezone.utc) + expiry).timestamp())

    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str, *, expected_type: str = "access") -> Dict[str, Any]:
    """Decode and validate a JWT token, returning its payload."""

    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise JWTExpiredSignatureError("Token has expired") from exc
    except jwt.InvalidTokenError as exc:
        raise JWTValidationError(f"Invalid token: {exc}") from exc

    token_type = payload.get("type")
    if token_type != expected_type:
        raise JWTValidationError(
            f"Invalid token type '{token_type}', expected '{expected_type}'"
        )

    return payload


__all__ = [
    "ALLOW_INSECURE_JWT",
    "JWT_ALGORITHM",
    "JWT_ACCESS_TOKEN_EXPIRE_MINUTES",
    "JWT_REFRESH_TOKEN_EXPIRE_DAYS",
    "JWT_SECRET",
    "JWTConfigurationError",
    "JWTError",
    "JWTExpiredSignatureError",
    "JWTValidationError",
    "create_access_token",
    "create_refresh_token",
    "decode_token",
]
