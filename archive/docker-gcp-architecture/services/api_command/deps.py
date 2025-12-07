"""
Dependency Injection

FastAPI dependencies for the Command API.
"""

import uuid
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from libs.auth import (
    ALLOW_INSECURE_JWT,
    JWTExpiredSignatureError,
    JWTValidationError,
    PermissionService,
    decode_token,
    get_permission_service,
)
from shared.logging_config import get_logger

logger = get_logger(__name__)


# Actor information (from JWT in production, placeholder for now)
class Actor:
    """Represents the actor performing a command"""

    def __init__(
        self,
        user_id: str,
        role: str,
        account_id: str | None = None,
        client_id: str | None = None,
        email: str | None = None,
    ):
        self.user_id = user_id
        self.role = role
        self.account_id = account_id
        self.client_id = client_id
        self.email = email

    def to_dict(self) -> dict:
        """Convert actor to dictionary for authorization checks"""
        return {
            "user_id": self.user_id,
            "role": self.role,
            "account_id": self.account_id,
            "client_id": self.client_id,
            "email": self.email,
        }


DEVELOPMENT_ACTOR_ID = str(uuid.uuid4())
DEVELOPMENT_ACCOUNT_ID = str(uuid.uuid4())


async def get_actor(
    request: Request,
    authorization: Annotated[str | None, Header()] = None,
) -> Actor:
    """Resolve the caller from a Bearer JWT token."""

    if not authorization:
        if ALLOW_INSECURE_JWT:
            logger.warning(
                "auth.missing_authorization_header",
                message="ALLOW_INSECURE_JWT enabled; using development actor",
            )
            return Actor(
                user_id=DEVELOPMENT_ACTOR_ID,
                role="admin",
                account_id=DEVELOPMENT_ACCOUNT_ID,
                email="dev@example.com",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
        )

    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header must be Bearer token",
        )

    try:
        payload = decode_token(token, expected_type="access")
    except JWTExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired",
        ) from exc
    except JWTValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    user_id = payload.get("sub")
    role = payload.get("role")

    if not user_id or not role:
        logger.error(
            "auth.invalid_token_claims",
            missing_claims=[claim for claim in ("sub", "role") if claim not in payload],
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token missing required claims",
        )

    actor = Actor(
        user_id=user_id,
        role=role,
        account_id=payload.get("account_id"),
        client_id=payload.get("client_id"),
        email=payload.get("email"),
    )

    logger.debug(
        "auth.actor_resolved",
        user_id=actor.user_id,
        role=actor.role,
        account_id=actor.account_id,
        client_id=actor.client_id,
    )

    return actor


def get_event_store(request: Request):
    """Get event store from app state"""
    return request.app.state.event_store


def get_correlation_id(
    x_correlation_id: Annotated[str | None, Header()] = None,
) -> str | None:
    """Extract correlation ID from headers"""
    return x_correlation_id


def get_permission_service_dep() -> PermissionService:
    """Get permission service instance"""
    return get_permission_service()
