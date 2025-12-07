"""
Pages handler - Manages page retrieval endpoints.

Following Single Responsibility Principle:
- Handles HTTP request/response for pages
- Validates query parameters
- Delegates business logic to repository
- Maps domain models to API responses
"""

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from api.adapters.materialize_repository import MaterializeRepository
from api.domain.models import PageFilter
from api.ports.repository import RepositoryError

logger = logging.getLogger(__name__)

router = APIRouter(tags=["pages"])


def _page_to_response(page: Any) -> dict[str, Any]:
    """
    Map Page domain model to API response format.

    Args:
        page: Page domain model

    Returns:
        Dictionary suitable for JSON serialization
    """
    return {
        "id": page.id,
        "path": page.path,
        "title": page.title,
        "lang": page.lang,
        "body_html": page.body_html,
        "version": page.version,
        "ts": page.ts.isoformat(),
    }


@router.get("/pages", status_code=status.HTTP_200_OK)
async def get_pages(
    path_prefix: str | None = Query(
        None,
        description="Filter by path prefix (e.g., '/content')",
        max_length=500,
    ),
    lang: str | None = Query(
        None,
        description="Filter by language code (e.g., 'en', 'es')",
        max_length=10,
    ),
    limit: int = Query(
        200,
        description="Maximum number of pages to return",
        ge=1,
        le=1000,
    ),
    repository: MaterializeRepository = Depends(),
) -> dict[str, Any]:
    """
    Retrieve pages with optional filtering.

    Query Parameters:
        path_prefix: Filter pages by path prefix
        lang: Filter pages by language code
        limit: Maximum number of results (1-1000)

    Returns:
        JSON object with pages array and metadata

    Raises:
        HTTPException: 400 for invalid parameters, 500 for server errors
    """
    try:
        # Create filter criteria using domain model
        filter_criteria = PageFilter(
            path_prefix=path_prefix,
            lang=lang,
            limit=limit,
        )

        logger.info(
            "Fetching pages: path_prefix=%s, lang=%s, limit=%d",
            path_prefix,
            lang,
            limit,
        )

        # Retrieve pages through repository
        pages = repository.find_pages(filter_criteria)

        # Map to response format
        response = {
            "pages": [_page_to_response(page) for page in pages],
            "count": len(pages),
            "filters": {
                "path_prefix": path_prefix,
                "lang": lang,
                "limit": limit,
            },
        }

        logger.debug("Retrieved %d pages", len(pages))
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
        logger.error("Repository error while fetching pages: %s", e)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve pages from database",
        )

    except Exception as e:
        # Unexpected errors
        logger.error("Unexpected error in get_pages: %s", e, exc_info=True)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="An unexpected error occurred",
        )
