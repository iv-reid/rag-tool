"""
Project Health query endpoints.

Reads from mv_project_health materialized view.
"""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException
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
class RiskItem(BaseModel):
    """Risk item."""

    risk_id: UUID
    title: str
    severity: str  # "low", "medium", "high", "critical"
    status: str    # "open", "mitigated", "closed"
    description: Optional[str] = None


class ProjectHealth(BaseModel):
    """Project health from mv_project_health view."""

    project_id: UUID
    project_name: str
    account_id: UUID
    client_name: str
    status: str
    health_status: str  # "red", "yellow", "green"
    health_score: int = Field(..., ge=0, le=100)

    # Task metrics
    tasks_total: int
    tasks_completed: int
    tasks_in_progress: int
    completion_percentage: float

    # Schedule metrics
    days_elapsed: int
    days_total: int
    schedule_percentage: float
    is_on_schedule: bool

    # Risk metrics
    high_risks_open: int
    total_risks_open: int
    risk_score: int = Field(..., ge=0, le=100)

    # Recent activity
    last_update_at: Optional[str] = None  # ISO datetime string
    last_deliverable_at: Optional[str] = None

    # Timeline
    start_date: str
    planned_end_date: Optional[str] = None
    actual_end_date: Optional[str] = None


class ProjectHealthDetail(ProjectHealth):
    """Detailed project health with risks."""

    risks: List[RiskItem] = Field(default_factory=list)


@router.get("/{project_id}/health", response_model=ProjectHealthDetail)
async def get_project_health(
    project_id: UUID,
    actor: CurrentActor,
    conn: DatabaseConnection,
    permissions: PermissionServiceDep,
    cache: CacheDependency = None,
) -> ProjectHealthDetail:
    """
    Get health metrics for a specific project.

    Reads from mv_project_health materialized view.

    Authorization:
    - Project team members can see their projects
    - Clients can see their own projects
    - PM and Admin can see all projects

    Returns:
    - Health status (red/yellow/green) and score
    - Task completion metrics
    - Schedule adherence
    - Open risks by severity
    - Recent activity timestamps
    """
    logger.info(
        "get_project_health",
        project_id=str(project_id),
        actor_id=str(actor.user_id),
        actor_role=actor.role,
    )

    cache_key = build_cache_key("projects:health", actor, project_id=project_id)

    if cache:
        cached = await cache.get(cache_key)
        if cached:
            await permissions.authorize(
                actor=actor,
                action="read",
                resource_type="project",
                context={
                    "project_id": project_id,
                    "account_id": cached.get("account_id"),
                },
            )
            return ProjectHealthDetail.model_validate(cached)

    # Fetch project health
    query = """
        SELECT
            project_id,
            project_name,
            account_id,
            client_name,
            status,
            health_status,
            health_score,
            tasks_total,
            tasks_completed,
            tasks_in_progress,
            completion_percentage,
            days_elapsed,
            days_total,
            schedule_percentage,
            is_on_schedule,
            high_risks_open,
            total_risks_open,
            risk_score,
            last_update_at::text,
            last_deliverable_at::text,
            start_date::text,
            planned_end_date::text,
            actual_end_date::text
        FROM mv_project_health
        WHERE project_id = $1
    """

    row = await conn.fetchrow(query, project_id)

    if not row:
        logger.warning("project_not_found", project_id=str(project_id))
        raise HTTPException(status_code=404, detail="Project not found")

    project_data = dict(row)

    # Authorization check
    await permissions.authorize(
        actor=actor,
        action="read",
        resource_type="project",
        context={
            "project_id": project_id,
            "account_id": project_data.get("account_id"),
            "client_id": project_data.get("client_id"),
        },
    )

    # Fetch open risks for the project (from a hypothetical risks table/view)
    # TODO: Create mv_project_risks view
    risks_query = """
        SELECT
            risk_id,
            title,
            severity,
            status,
            description
        FROM project_risks
        WHERE project_id = $1
        AND status = 'open'
        ORDER BY
            CASE severity
                WHEN 'critical' THEN 1
                WHEN 'high' THEN 2
                WHEN 'medium' THEN 3
                WHEN 'low' THEN 4
            END,
            created_at DESC
        LIMIT 10
    """

    # For now, return empty risks list until view is created
    risks = []
    # risks_rows = await conn.fetch(risks_query, project_id)
    # risks = [RiskItem(**dict(r)) for r in risks_rows]

    logger.info(
        "get_project_health_success",
        project_id=str(project_id),
        health_status=project_data["health_status"],
        health_score=project_data["health_score"],
    )

    response = ProjectHealthDetail(**project_data, risks=risks)

    if cache:
        await cache.set(cache_key, response.model_dump())

    return response


@router.get("", response_model=List[ProjectHealth])
async def list_project_health(
    actor: CurrentActor,
    conn: DatabaseConnection,
    permissions: PermissionServiceDep,
    pagination: Pagination,
    account_id: Optional[UUID] = None,
    status: Optional[str] = None,
    health_status: Optional[str] = None,
    cache: CacheDependency = None,
) -> List[ProjectHealth]:
    """
    List project health metrics with filters.

    Authorization:
    - Clients see only their projects
    - Team members see projects they're assigned to
    - PM and Admin see all projects

    Filters:
    - account_id: Filter by account
    - status: Filter by project status (active, completed, on_hold)
    - health_status: Filter by health (red, yellow, green)
    """
    logger.info(
        "list_project_health",
        actor_id=str(actor.user_id),
        account_id=str(account_id) if account_id else None,
        status=status,
        health_status=health_status,
        pagination=pagination.to_dict(),
    )

    # Authorization
    await permissions.authorize(
        actor=actor,
        action="read",
        resource_type="project",
        context={
            "account_id": str(account_id) if account_id else None,
            "client_id": actor.client_id,
        },
    )

    cache_key = build_cache_key(
        "projects:list",
        actor,
        account_id=account_id,
        status=status,
        health_status=health_status,
        page=pagination.page,
        page_size=pagination.page_size,
    )

    if cache:
        cached = await cache.get(cache_key)
        if cached:
            return [ProjectHealth.model_validate(item) for item in cached]

    # Build query
    query_conditions = []
    query_params = []
    param_index = 1

    if account_id:
        query_conditions.append(f"account_id = ${param_index}")
        query_params.append(account_id)
        param_index += 1

    if status:
        query_conditions.append(f"status = ${param_index}")
        query_params.append(status)
        param_index += 1

    if health_status:
        query_conditions.append(f"health_status = ${param_index}")
        query_params.append(health_status)
        param_index += 1

    # Role-based filtering
    if actor.role == "client":
        if actor.account_id:
            query_conditions.append(f"account_id = ${param_index}")
            query_params.append(actor.account_id)
            param_index += 1
        else:
            return []

    where_clause = f"WHERE {' AND '.join(query_conditions)}" if query_conditions else ""

    query = f"""
        SELECT
            project_id,
            project_name,
            account_id,
            client_name,
            status,
            health_status,
            health_score,
            tasks_total,
            tasks_completed,
            tasks_in_progress,
            completion_percentage,
            days_elapsed,
            days_total,
            schedule_percentage,
            is_on_schedule,
            high_risks_open,
            total_risks_open,
            risk_score,
            last_update_at::text,
            last_deliverable_at::text,
            start_date::text,
            planned_end_date::text,
            actual_end_date::text
        FROM mv_project_health
        {where_clause}
        ORDER BY health_score ASC, last_update_at DESC
        LIMIT ${param_index} OFFSET ${param_index + 1}
    """

    query_params.extend([pagination.limit, pagination.offset])

    rows = await conn.fetch(query, *query_params)
    projects = [ProjectHealth(**dict(row)) for row in rows]

    logger.info("list_project_health_success", count=len(projects))

    if cache:
        await cache.set(cache_key, [project.model_dump() for project in projects])

    return projects
