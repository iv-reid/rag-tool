"""
Client Portal query endpoints.

Reads from mv_client_portal materialized view.
"""

from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
import structlog
import json

from ..cache import build_cache_key
from ..deps import (
    CacheDependency,
    CurrentActor,
    DatabaseConnection,
    PermissionServiceDep,
)


logger = structlog.get_logger(__name__)

router = APIRouter()


# Response models
class DeliverableInfo(BaseModel):
    """Deliverable information."""

    deliverable_id: UUID
    title: str
    status: str
    submitted_at: Optional[str] = None
    approved_at: Optional[str] = None


class InvoiceInfo(BaseModel):
    """Invoice information."""

    invoice_id: UUID
    invoice_number: str
    total: float
    amount_due: float
    status: str  # "draft", "issued", "partially_paid", "paid", "overdue"
    due_date: str
    issued_at: str


class ProjectPortalInfo(BaseModel):
    """Project information for client portal."""

    project_id: UUID
    project_name: str
    status: str  # "active", "on_hold", "completed"
    health_status: str  # "red", "yellow", "green"
    completion_percentage: float
    start_date: str
    planned_end_date: Optional[str] = None
    last_update_at: Optional[str] = None

    # Summary counts
    deliverables_total: int
    deliverables_approved: int
    invoices_total: int
    invoices_paid: int

    # Recent deliverables (top 5)
    recent_deliverables: List[DeliverableInfo] = Field(default_factory=list)


class ClientPortalResponse(BaseModel):
    """Client portal data response."""

    account_id: UUID
    account_name: str
    client_name: str

    # Projects
    projects: List[ProjectPortalInfo] = Field(default_factory=list)
    projects_active: int
    projects_completed: int

    # Invoices
    recent_invoices: List[InvoiceInfo] = Field(default_factory=list)
    total_invoiced: float
    total_paid: float
    total_due: float


@router.get("/{client_id}/portal", response_model=ClientPortalResponse)
async def get_client_portal(
    client_id: UUID,
    actor: CurrentActor,
    conn: DatabaseConnection,
    permissions: PermissionServiceDep,
    cache: CacheDependency = None,
) -> ClientPortalResponse:
    """
    Get client portal data for a specific client.

    Reads from mv_client_portal materialized view.

    Authorization:
    - Client users can only see their own portal
    - PM and Admin can see all client portals

    Returns:
    - Account information
    - All projects with health status and progress
    - Recent deliverables per project
    - Recent invoices and payment status
    - Financial summary
    """
    logger.info(
        "get_client_portal",
        client_id=str(client_id),
        actor_id=str(actor.user_id),
        actor_role=actor.role,
    )

    # Authorization check
    await permissions.authorize(
        actor=actor,
        action="read",
        resource_type="client_portal",
        context={"client_id": client_id},
    )

    # Verify client users can only see their own data
    if actor.role == "client" and actor.account_id != client_id:
        logger.warning(
            "unauthorized_client_portal_access",
            actor_account_id=str(actor.account_id) if actor.account_id else None,
            requested_client_id=str(client_id),
        )
        raise HTTPException(status_code=403, detail="Access denied to this client portal")

    cache_key = build_cache_key("clients:portal", actor, client_id=client_id)

    if cache:
        cached = await cache.get(cache_key)
        if cached:
            return ClientPortalResponse.model_validate(cached)

    # Query for client account information
    account_query = """
        SELECT
            account_id,
            account_name,
            client_name
        FROM mv_client_portal
        WHERE account_id = $1
        LIMIT 1
    """

    account_row = await conn.fetchrow(account_query, client_id)

    if not account_row:
        logger.warning("client_not_found", client_id=str(client_id))
        raise HTTPException(status_code=404, detail="Client not found")

    account_data = dict(account_row)

    # Query for projects
    projects_query = """
        SELECT
            project_id,
            project_name,
            status,
            health_status,
            completion_percentage,
            start_date,
            planned_end_date,
            last_update_at,
            deliverables_total,
            deliverables_approved,
            invoices_total,
            invoices_paid,
            recent_deliverables,
            recent_invoices
        FROM mv_client_portal
        WHERE account_id = $1
        ORDER BY last_update_at DESC NULLS LAST
    """

    project_rows = await conn.fetch(projects_query, client_id)

    projects: List[ProjectPortalInfo] = []
    projects_active = 0
    projects_completed = 0
    aggregated_invoices: list[dict] = []

    for row in project_rows:
        project_dict = dict(row)

        status_value = str(project_dict.get("status", "")).lower()
        if status_value == "completed":
            projects_completed += 1
        elif status_value == "active":
            projects_active += 1

        deliverables_payload = project_dict.pop("recent_deliverables", []) or []
        if isinstance(deliverables_payload, str):
            try:
                deliverables_payload = json.loads(deliverables_payload)
            except json.JSONDecodeError:
                deliverables_payload = []

        invoices_payload = project_dict.pop("recent_invoices", []) or []
        if isinstance(invoices_payload, str):
            try:
                invoices_payload = json.loads(invoices_payload)
            except json.JSONDecodeError:
                invoices_payload = []
        if isinstance(invoices_payload, list):
            aggregated_invoices.extend(invoices_payload)
        elif invoices_payload:
            aggregated_invoices.append(invoices_payload)

        recent_deliverables: List[DeliverableInfo] = []
        for item in deliverables_payload:
            try:
                deliverable_id = UUID(str(item.get("deliverable_id")))
            except (TypeError, ValueError):
                logger.warning(
                    "client_portal.invalid_deliverable",
                    deliverable=item,
                )
                continue

            recent_deliverables.append(
                DeliverableInfo(
                    deliverable_id=deliverable_id,
                    title=str(item.get("title", "Untitled")),
                    status=str(item.get("status", "Pending Review")),
                    submitted_at=item.get("submitted_at"),
                    approved_at=item.get("approved_at"),
                )
            )

        try:
            project_id = UUID(str(project_dict["project_id"]))
        except (TypeError, ValueError) as exc:
            logger.error("client_portal.invalid_project_id", error=str(exc), project=project_dict)
            continue

        project_info = ProjectPortalInfo(
            project_id=project_id,
            project_name=str(project_dict.get("project_name", "Unnamed Project")),
            status=status_value or "active",
            health_status=str(project_dict.get("health_status", "green")),
            completion_percentage=float(project_dict.get("completion_percentage", 0.0)),
            start_date=str(project_dict.get("start_date")),
            planned_end_date=str(project_dict.get("planned_end_date")) if project_dict.get("planned_end_date") else None,
            last_update_at=str(project_dict.get("last_update_at")) if project_dict.get("last_update_at") else None,
            deliverables_total=int(project_dict.get("deliverables_total", 0)),
            deliverables_approved=int(project_dict.get("deliverables_approved", 0)),
            invoices_total=int(project_dict.get("invoices_total", 0)),
            invoices_paid=int(project_dict.get("invoices_paid", 0)),
            recent_deliverables=recent_deliverables,
        )

        projects.append(project_info)

    aggregated_invoices.sort(key=lambda inv: inv.get("issued_at"), reverse=True)
    recent_invoices: List[InvoiceInfo] = []
    for item in aggregated_invoices[:10]:
        try:
            invoice_id = UUID(str(item.get("invoice_id")))
        except (TypeError, ValueError):
            logger.warning("client_portal.invalid_invoice", invoice=item)
            continue

        recent_invoices.append(
            InvoiceInfo(
                invoice_id=invoice_id,
                invoice_number=str(item.get("invoice_number", "")),
                total=float(item.get("total", 0.0)),
                amount_due=float(item.get("amount_due", 0.0)),
                status=str(item.get("status", "unpaid")),
                due_date=str(item.get("due_date")),
                issued_at=str(item.get("issued_at")),
            )
        )

    # Calculate financial summary (from AR aging view)
    finance_query = """
        SELECT
            COALESCE(total_invoiced, 0.0) as total_invoiced,
            COALESCE(total_paid, 0.0) as total_paid,
            COALESCE(total_due, 0.0) as total_due
        FROM mv_ar_aging
        WHERE account_id = $1
    """

    finance_row = await conn.fetchrow(finance_query, client_id)

    if finance_row:
        total_invoiced = float(finance_row["total_invoiced"])
        total_paid = float(finance_row["total_paid"])
        total_due = float(finance_row["total_due"])
    else:
        total_invoiced = 0.0
        total_paid = 0.0
        total_due = 0.0

    logger.info(
        "get_client_portal_success",
        client_id=str(client_id),
        projects_count=len(projects),
        invoices_count=len(recent_invoices),
        total_due=total_due,
    )

    response = ClientPortalResponse(
        **account_data,
        projects=projects,
        projects_active=projects_active,
        projects_completed=projects_completed,
        recent_invoices=recent_invoices,
        total_invoiced=total_invoiced,
        total_paid=total_paid,
        total_due=total_due,
    )

    if cache:
        await cache.set(cache_key, response.model_dump())

    return response


@router.get("/{client_id}/projects", response_model=List[ProjectPortalInfo])
async def get_client_projects(
    client_id: UUID,
    actor: CurrentActor,
    conn: DatabaseConnection,
    permissions: PermissionServiceDep,
    cache: CacheDependency = None,
) -> List[ProjectPortalInfo]:
    """
    Get all projects for a client.

    Simplified endpoint that returns just the projects list.
    """
    logger.info("get_client_projects", client_id=str(client_id), actor_id=str(actor.user_id))

    # Authorization
    await permissions.authorize(
        actor=actor,
        action="read",
        resource_type="client_portal",
        context={"client_id": client_id},
    )

    if actor.role == "client" and actor.account_id != client_id:
        raise HTTPException(status_code=403, detail="Access denied")

    cache_key = build_cache_key("clients:projects", actor, client_id=client_id)

    if cache:
        cached = await cache.get(cache_key)
        if cached:
            return [ProjectPortalInfo.model_validate(item) for item in cached]

    query = """
        SELECT
            project_id,
            project_name,
            status,
            health_status,
            completion_percentage,
            start_date,
            planned_end_date,
            last_update_at,
            deliverables_total,
            deliverables_approved,
            invoices_total,
            invoices_paid,
            recent_deliverables
        FROM mv_client_portal
        WHERE account_id = $1
        ORDER BY last_update_at DESC NULLS LAST
    """

    rows = await conn.fetch(query, client_id)

    projects: List[ProjectPortalInfo] = []
    for row in rows:
        record = dict(row)
        deliverables_payload = record.pop("recent_deliverables", []) or []
        if isinstance(deliverables_payload, str):
            try:
                deliverables_payload = json.loads(deliverables_payload)
            except json.JSONDecodeError:
                deliverables_payload = []
        deliverables_items: List[DeliverableInfo] = []

        for item in deliverables_payload:
            try:
                deliverable_id = UUID(str(item.get("deliverable_id")))
            except (TypeError, ValueError):
                continue
            deliverables_items.append(
                DeliverableInfo(
                    deliverable_id=deliverable_id,
                    title=str(item.get("title", "Untitled")),
                    status=str(item.get("status", "Pending Review")),
                    submitted_at=item.get("submitted_at"),
                    approved_at=item.get("approved_at"),
                )
            )

        try:
            project_id = UUID(str(record["project_id"]))
        except (TypeError, ValueError):
            logger.warning("client_projects.invalid_project_id", project=record)
            continue

        projects.append(
            ProjectPortalInfo(
                project_id=project_id,
                project_name=str(record.get("project_name", "Unnamed Project")),
                status=str(record.get("status", "active")).lower(),
                health_status=str(record.get("health_status", "green")),
                completion_percentage=float(record.get("completion_percentage", 0.0)),
                start_date=str(record.get("start_date")),
                planned_end_date=str(record.get("planned_end_date")) if record.get("planned_end_date") else None,
                last_update_at=str(record.get("last_update_at")) if record.get("last_update_at") else None,
                deliverables_total=int(record.get("deliverables_total", 0)),
                deliverables_approved=int(record.get("deliverables_approved", 0)),
                invoices_total=int(record.get("invoices_total", 0)),
                invoices_paid=int(record.get("invoices_paid", 0)),
                recent_deliverables=deliverables_items,
            )
        )

    logger.info("get_client_projects_success", count=len(projects))

    if cache:
        await cache.set(cache_key, [project.model_dump() for project in projects])

    return projects
