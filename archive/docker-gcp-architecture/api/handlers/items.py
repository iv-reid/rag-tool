"""
Items handler - Manages item retrieval endpoints.

Following Single Responsibility Principle:
- Handles HTTP request/response for items
- Validates query parameters
- Delegates business logic to repository
- Maps domain models to API responses
"""

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.adapters.materialize_repository import MaterializeRepository
from api.domain.models import ItemFilter
from api.ports.repository import RepositoryError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["items"])


def _item_to_response(item: Any) -> dict[str, Any]:
    """
    Map Item domain model to API response format.

    Args:
        item: Item domain model

    Returns:
        Dictionary suitable for JSON serialization
    """
    return {
        "id": item.id,
        "parent_id": item.parent_id,
        "path": item.path,
        "kind": item.kind,
        "metadata": item.metadata,
        "payload": item.payload,
        "version": item.version,
        "ts": item.ts.isoformat(),
    }


@router.get("/items", status_code=status.HTTP_200_OK)
async def get_items(
    kind: str | None = Query(
        None,
        description="Filter by item kind (e.g., 'page', 'folder', 'document')",
        max_length=50,
    ),
    path_prefix: str | None = Query(
        None,
        description="Filter by path prefix (e.g., '/content')",
        max_length=500,
    ),
    limit: int = Query(
        200,
        description="Maximum number of items to return",
        ge=1,
        le=1000,
    ),
    repository: MaterializeRepository = Depends(),
) -> dict[str, Any]:
    """
    Retrieve items with optional filtering.

    Query Parameters:
        kind: Filter items by kind
        path_prefix: Filter items by path prefix
        limit: Maximum number of results (1-1000)

    Returns:
        JSON object with items array and metadata

    Raises:
        HTTPException: 400 for invalid parameters, 500 for server errors
    """
    try:
        # Create filter criteria using domain model
        filter_criteria = ItemFilter(
            kind=kind,
            path_prefix=path_prefix,
            limit=limit,
        )

        logger.info(
            "Fetching items: kind=%s, path_prefix=%s, limit=%d",
            kind,
            path_prefix,
            limit,
        )

        # Retrieve items through repository
        items = repository.find_items(filter_criteria)

        # Map to response format
        response = {
            "items": [_item_to_response(item) for item in items],
            "count": len(items),
            "filters": {
                "kind": kind,
                "path_prefix": path_prefix,
                "limit": limit,
            },
        }

        logger.debug("Retrieved %d items", len(items))
        return response

    except ValueError as e:
        # Domain validation errors
        logger.warning("Invalid filter parameters: %s", e)
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid filter parameters: {e}",
        )

    except RepositoryError as e:
        # Infrastructure errors
        logger.error("Repository error while fetching items: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve items from database",
        )

    except Exception as e:
        # Unexpected errors
        logger.error("Unexpected error in get_items: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred",
        )
