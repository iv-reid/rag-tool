"""
Sales Pipeline query endpoints.

Reads from mv_pipeline materialized view.
"""

from typing import Annotated, List, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field
import structlog

from ..cache import build_cache_key
from ..deps import (
    CacheDependency,
    CurrentActor,
    DatabaseConnection,
    Pagination,
    PermissionServiceDep,
)


logger = structlog.get_logger(__name__)

router = APIRouter()


# Response models
class PipelineItem(BaseModel):
    """Pipeline item from mv_pipeline view."""

    opportunity_id: UUID
    account_id: UUID
    account_name: str
    client_name: str
    title: str
    stage: str
    estimated_value: Optional[float] = None
    probability: int = Field(..., ge=0, le=100)
    pipeline_value: float = Field(..., description="estimated_value * (probability / 100)")
    days_in_stage: int
    last_action_at: str  # ISO datetime string
    created_at: str


class PipelineResponse(BaseModel):
    """Pipeline query response."""

    items: List[PipelineItem]
    total_count: int
    page: int
    page_size: int
    total_pipeline_value: float


@router.get("", response_model=PipelineResponse)
async def get_pipeline(
    actor: CurrentActor,
    conn: DatabaseConnection,
    permissions: PermissionServiceDep,
    pagination: Pagination,
    account_id: Annotated[UUID | None, Query(description="Filter by account ID")] = None,
    stage: Annotated[str | None, Query(description="Filter by stage")] = None,
    min_value: Annotated[float | None, Query(description="Minimum estimated value")] = None,
    cache: CacheDependency = None,
) -> PipelineResponse:
    """
    Get sales pipeline with filters.

    Reads from mv_pipeline materialized view.

    Authorization:
    - Sales and Admin can see all opportunities
    - Account owners can see their own opportunities
    - Clients cannot access pipeline

    Filters:
    - account_id: Show only opportunities for specific account
    - stage: Filter by opportunity stage (discovery, qualification, proposal, etc.)
    - min_value: Filter by minimum estimated value

    Returns paginated results with total pipeline value.
    """
    logger.info(
        "get_pipeline",
        actor_id=str(actor.user_id),
        actor_role=actor.role,
        account_id=str(account_id) if account_id else None,
        stage=stage,
        min_value=min_value,
        pagination=pagination.to_dict(),
    )

    # Authorization check
    await permissions.authorize(
        actor=actor,
        action="read",
        resource_type="pipeline",
        context={},
    )

    cache_key = build_cache_key(
        "pipeline:list",
        actor,
        account_id=account_id,
        stage=stage,
        min_value=min_value,
        page=pagination.page,
        page_size=pagination.page_size,
    )

    if cache:
        cached = await cache.get(cache_key)
        if cached:
            return PipelineResponse.model_validate(cached)

    # Build query
    query_conditions = []
    query_params = []
    param_index = 1

    # Filter by account if specified
    if account_id:
        query_conditions.append(f"account_id = ${param_index}")
        query_params.append(account_id)
        param_index += 1

    # Filter by stage if specified
    if stage:
        query_conditions.append(f"stage = ${param_index}")
        query_params.append(stage)
        param_index += 1

    # Filter by minimum value if specified
    if min_value is not None:
        query_conditions.append(f"estimated_value >= ${param_index}")
        query_params.append(min_value)
        param_index += 1

    # Role-based filtering (non-admin/sales users see only their accounts)
    if actor.role not in ["admin", "sales", "system"]:
        if actor.account_id:
            query_conditions.append(f"account_id = ${param_index}")
            query_params.append(actor.account_id)
            param_index += 1
        else:
            # No account_id means user can't see anything
            return PipelineResponse(
                items=[],
                total_count=0,
                page=pagination.page,
                page_size=pagination.page_size,
                total_pipeline_value=0.0,
            )

    where_clause = f"WHERE {' AND '.join(query_conditions)}" if query_conditions else ""

    # Query for total count
    count_query = f"""
        SELECT COUNT(*)
        FROM mv_pipeline
        {where_clause}
    """

    total_count = await conn.fetchval(count_query, *query_params)

    # Query for total pipeline value
    value_query = f"""
        SELECT COALESCE(SUM(pipeline_value), 0.0)
        FROM mv_pipeline
        {where_clause}
    """

    total_pipeline_value = await conn.fetchval(value_query, *query_params)

    # Query for items
    items_query = f"""
        SELECT
            opportunity_id,
            account_id,
            account_name,
            client_name,
            title,
            stage,
            estimated_value,
            probability,
            pipeline_value,
            days_in_stage,
            last_action_at::text,
            created_at::text
        FROM mv_pipeline
        {where_clause}
        ORDER BY pipeline_value DESC, created_at DESC
        LIMIT ${param_index} OFFSET ${param_index + 1}
    """

    query_params.extend([pagination.limit, pagination.offset])

    rows = await conn.fetch(items_query, *query_params)

    items = [PipelineItem(**dict(row)) for row in rows]

    logger.info(
        "get_pipeline_success",
        total_count=total_count,
        returned_count=len(items),
        total_value=total_pipeline_value,
    )

    response = PipelineResponse(
        items=items,
        total_count=total_count or 0,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pipeline_value=float(total_pipeline_value or 0.0),
    )

    if cache:
        await cache.set(cache_key, response.model_dump())

    return response


@router.get("/stages", response_model=List[str])
async def get_pipeline_stages(
    actor: CurrentActor,
    conn: DatabaseConnection,
    permissions: PermissionServiceDep,
    cache: CacheDependency = None,
) -> List[str]:
    """
    Get list of all pipeline stages.

    Returns unique stages from mv_pipeline.
    """
    logger.info("get_pipeline_stages", actor_id=str(actor.user_id))

    # Authorization
    await permissions.authorize(
        actor=actor,
        action="read",
        resource_type="pipeline",
        context={},
    )

    cache_key = build_cache_key("pipeline:stages", actor)

    if cache:
        cached = await cache.get(cache_key)
        if cached:
            return list(cached)

    query = """
        SELECT DISTINCT stage
        FROM mv_pipeline
        ORDER BY stage
    """

    rows = await conn.fetch(query)
    stages = [row["stage"] for row in rows]

    logger.info("get_pipeline_stages_success", stage_count=len(stages))

    if cache:
        await cache.set(cache_key, stages)

    return stages
