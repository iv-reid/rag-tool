"""
Health check handler.

Following Single Responsibility Principle:
- Only handles health check logic
- Delegates actual health verification to repository
"""

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status

from api.adapters.materialize_repository import MaterializeRepository
from api.ports.repository import RepositoryError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["health"])


@router.get("/health", status_code=status.HTTP_200_OK)
async def health_check(
    repository: MaterializeRepository = Depends(),
) -> dict[str, Any]:
    """
    Health check endpoint.

    Verifies that the API service and its dependencies are operational.

    Returns:
        Health status with component checks

    Raises:
        HTTPException: 503 if service is unhealthy
    """
    health_status = {
        "status": "healthy",
        "service": "api",
        "database": "unknown",
    }

    try:
        # Check database connectivity
        db_healthy = repository.health_check()
        health_status["database"] = "healthy" if db_healthy else "unhealthy"

        if not db_healthy:
            health_status["status"] = "unhealthy"
            logger.warning("Health check failed: database unhealthy")
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=health_status,
            )

        logger.debug("Health check passed")
        return health_status

    except RepositoryError as e:
        logger.error("Health check failed: %s", e)
        health_status["status"] = "unhealthy"
        health_status["database"] = "error"
        health_status["error"] = str(e)

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=health_status,
        )
    except Exception as e:
        logger.error("Unexpected error during health check: %s", e)
        health_status["status"] = "unhealthy"
        health_status["error"] = "Internal error"

        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=health_status,
        )
