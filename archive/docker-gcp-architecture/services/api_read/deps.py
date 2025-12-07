"""
Dependency injection for Read API.

Provides database connections, authorization, pagination, etc.
"""

from typing import Annotated, AsyncGenerator, Any, Dict, Optional
from uuid import UUID

import asyncpg
from fastapi import Depends, HTTPException, Query, Header
import structlog

from libs.auth.jwt import (
    JWTExpiredSignatureError,
    JWTValidationError,
    decode_token,
)
from libs.auth.permission_service import PermissionService
from libs.auth.rbac import Actor

from .config import settings
from .cache import (
    CacheBackend,
    InMemoryCache,
    NullCache,
)


logger = structlog.get_logger(__name__)


# Database connection pool (singleton)
_db_pool: asyncpg.Pool | None = None


async def get_db_pool() -> asyncpg.Pool:
    """
    Get database connection pool.

    Creates pool on first call, reuses for subsequent calls.
    """
    global _db_pool
    if _db_pool is None:
        logger.info(
            "creating_db_pool",
            dsn=settings.materialize_dsn,
            pool_min=settings.materialize_pool_min,
            pool_max=settings.materialize_pool_max,
        )
        _db_pool = await asyncpg.create_pool(
            settings.materialize_dsn,
            min_size=settings.materialize_pool_min,
            max_size=settings.materialize_pool_max,
            command_timeout=settings.query_timeout_seconds,
        )
    return _db_pool


async def get_db_connection() -> AsyncGenerator[asyncpg.Connection, None]:
    """
    Get database connection from pool.

    Usage:
        async with get_db_connection() as conn:
            result = await conn.fetch("SELECT * FROM mv_pipeline")
    """
    pool = await get_db_pool()
    async with pool.acquire() as connection:
        yield connection


# Dependency type aliases
DatabaseConnection = Annotated[asyncpg.Connection, Depends(get_db_connection)]


async def close_db_pool() -> None:
    """Close global database pool if initialized."""
    global _db_pool
    if _db_pool is not None:
        await _db_pool.close()
        _db_pool = None


# Authorization
JWTPayload = Dict[str, Any]


async def get_actor(
    authorization: Annotated[str | None, Header()] = None,
) -> Actor:
    """
    Extract actor from JWT token in Authorization header.

    Raises:
        HTTPException: 401 if token is missing or invalid
    """
    if not authorization:
        raise HTTPException(status_code=401, detail="Missing Authorization header")

    if not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Invalid Authorization header format")

    token = authorization.replace("Bearer ", "")

    try:
        payload: JWTPayload = decode_token(token, expected_type="access")
    except JWTExpiredSignatureError as exc:
        logger.warning("jwt_expired", error=str(exc))
        raise HTTPException(status_code=401, detail="Token has expired") from exc
    except JWTValidationError as exc:
        logger.warning("jwt_decode_failed", error=str(exc))
        raise HTTPException(status_code=401, detail="Invalid token") from exc

    user_id = payload.get("sub") or payload.get("user_id")
    role = payload.get("role")

    if not user_id or not role:
        logger.warning("jwt_missing_claims", payload_keys=list(payload.keys()))
        raise HTTPException(status_code=401, detail="Invalid token payload")

    account_id_claim = payload.get("account_id")
    account_uuid = UUID(account_id_claim) if account_id_claim else None

    return Actor(
        user_id=UUID(str(user_id)),
        role=str(role),
        account_id=account_uuid,
        client_id=payload.get("client_id"),
    )


# Dependency type alias
CurrentActor = Annotated[Actor, Depends(get_actor)]


# Permission service
def get_permission_service() -> PermissionService:
    """Get permission service instance."""
    return PermissionService()


PermissionServiceDep = Annotated[PermissionService, Depends(get_permission_service)]


# Cache backend
_cache_backend: CacheBackend | None = None


def get_cache_backend() -> CacheBackend:
    """Provide cache backend instance respecting configuration."""
    global _cache_backend
    if not settings.cache_enabled:
        return NullCache()

    if _cache_backend is None:
        _cache_backend = InMemoryCache(settings.cache_ttl_seconds)

    return _cache_backend


CacheDependency = Annotated[CacheBackend, Depends(get_cache_backend)]


# Pagination
class PaginationParams:
    """Pagination parameters."""

    def __init__(
        self,
        page: Annotated[int, Query(ge=1)] = 1,
        page_size: Annotated[int, Query(ge=1, le=1000)] = 50,
    ):
        self.page = page
        self.page_size = min(page_size, settings.max_page_size)
        self.offset = (page - 1) * self.page_size
        self.limit = self.page_size

    def to_dict(self) -> dict:
        """Convert to dict for logging."""
        return {
            "page": self.page,
            "page_size": self.page_size,
            "offset": self.offset,
            "limit": self.limit,
        }


Pagination = Annotated[PaginationParams, Depends()]
