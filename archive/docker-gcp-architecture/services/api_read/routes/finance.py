"""
Finance and AR Aging query endpoints.

Reads from mv_ar_aging materialized view.
"""

from typing import Annotated, List, Optional
from uuid import UUID

from fastapi import APIRouter, Query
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
class ARAgingBucket(BaseModel):
    """AR aging bucket."""

    days_0_30: float = Field(..., description="Amount due 0-30 days")
    days_31_60: float = Field(..., description="Amount due 31-60 days")
    days_61_90: float = Field(..., description="Amount due 61-90 days")
    days_over_90: float = Field(..., description="Amount due over 90 days")
    total_due: float = Field(..., description="Total amount due")


class AccountARDetail(BaseModel):
    """AR aging detail for an account."""

    account_id: UUID
    account_name: str
    client_name: str
    total_invoiced: float
    total_paid: float
    total_due: float
    overdue_amount: float
    oldest_invoice_days: Optional[int] = None
    invoice_count: int
    unpaid_invoice_count: int
    aging: ARAgingBucket


class ARAgingResponse(BaseModel):
    """AR aging report response."""

    accounts: List[AccountARDetail]
    total_count: int
    page: int
    page_size: int
    summary: ARAgingBucket


@router.get("/ar-aging", response_model=ARAgingResponse)
async def get_ar_aging(
    actor: CurrentActor,
    conn: DatabaseConnection,
    permissions: PermissionServiceDep,
    pagination: Pagination,
    account_id: Annotated[UUID | None, Query(description="Filter by account ID")] = None,
    min_overdue: Annotated[float | None, Query(description="Minimum overdue amount")] = None,
    cache: CacheDependency = None,
) -> ARAgingResponse:
    """
    Get AR aging report.

    Reads from mv_ar_aging materialized view.

    Authorization:
    - Finance and Admin can see all accounts
    - Clients can see only their own account
    - Other roles cannot access

    Shows:
    - Total invoiced, paid, and due amounts per account
    - Aging buckets (0-30, 31-60, 61-90, 90+ days)
    - Overdue amounts
    - Invoice counts

    Filters:
    - account_id: Show only specific account
    - min_overdue: Filter accounts with minimum overdue amount
    """
    logger.info(
        "get_ar_aging",
        actor_id=str(actor.user_id),
        actor_role=actor.role,
        account_id=str(account_id) if account_id else None,
        min_overdue=min_overdue,
    )

    # Authorization - only finance, admin, and clients can access
    await permissions.authorize(
        actor=actor,
        action="read",
        resource_type="ar_aging",
        context={},
    )

    cache_key = build_cache_key(
        "finance:ar_aging",
        actor,
        account_id=account_id,
        min_overdue=min_overdue,
        page=pagination.page,
        page_size=pagination.page_size,
    )

    if cache:
        cached = await cache.get(cache_key)
        if cached:
            return ARAgingResponse.model_validate(cached)

    # Build query
    query_conditions = []
    query_params = []
    param_index = 1

    if account_id:
        query_conditions.append(f"account_id = ${param_index}")
        query_params.append(account_id)
        param_index += 1

    if min_overdue is not None:
        query_conditions.append(f"overdue_amount >= ${param_index}")
        query_params.append(min_overdue)
        param_index += 1

    # Role-based filtering (clients see only their own account)
    if actor.role == "client":
        if actor.account_id:
            query_conditions.append(f"account_id = ${param_index}")
            query_params.append(actor.account_id)
            param_index += 1
        else:
            # No account_id means client can't see anything
            return ARAgingResponse(
                accounts=[],
                total_count=0,
                page=pagination.page,
                page_size=pagination.page_size,
                summary=ARAgingBucket(
                    days_0_30=0.0,
                    days_31_60=0.0,
                    days_61_90=0.0,
                    days_over_90=0.0,
                    total_due=0.0,
                ),
            )

    where_clause = f"WHERE {' AND '.join(query_conditions)}" if query_conditions else ""

    # Query for total count
    count_query = f"""
        SELECT COUNT(*)
        FROM mv_ar_aging
        {where_clause}
    """

    total_count = await conn.fetchval(count_query, *query_params)

    # Query for summary totals
    summary_query = f"""
        SELECT
            COALESCE(SUM(days_0_30), 0.0) as days_0_30,
            COALESCE(SUM(days_31_60), 0.0) as days_31_60,
            COALESCE(SUM(days_61_90), 0.0) as days_61_90,
            COALESCE(SUM(days_over_90), 0.0) as days_over_90,
            COALESCE(SUM(total_due), 0.0) as total_due
        FROM mv_ar_aging
        {where_clause}
    """

    summary_row = await conn.fetchrow(summary_query, *query_params)
    summary = ARAgingBucket(**dict(summary_row)) if summary_row else ARAgingBucket(
        days_0_30=0.0, days_31_60=0.0, days_61_90=0.0, days_over_90=0.0, total_due=0.0
    )

    # Query for account details
    accounts_query = f"""
        SELECT
            account_id,
            account_name,
            client_name,
            total_invoiced,
            total_paid,
            total_due,
            overdue_amount,
            oldest_invoice_days,
            invoice_count,
            unpaid_invoice_count,
            days_0_30,
            days_31_60,
            days_61_90,
            days_over_90
        FROM mv_ar_aging
        {where_clause}
        ORDER BY overdue_amount DESC, total_due DESC
        LIMIT ${param_index} OFFSET ${param_index + 1}
    """

    query_params.extend([pagination.limit, pagination.offset])

    rows = await conn.fetch(accounts_query, *query_params)

    accounts = []
    for row in rows:
        row_dict = dict(row)
        aging = ARAgingBucket(
            days_0_30=row_dict.pop("days_0_30"),
            days_31_60=row_dict.pop("days_31_60"),
            days_61_90=row_dict.pop("days_61_90"),
            days_over_90=row_dict.pop("days_over_90"),
            total_due=row_dict["total_due"],
        )
        accounts.append(AccountARDetail(**row_dict, aging=aging))

    logger.info(
        "get_ar_aging_success",
        total_count=total_count,
        returned_count=len(accounts),
        total_due=summary.total_due,
    )

    response = ARAgingResponse(
        accounts=accounts,
        total_count=total_count or 0,
        page=pagination.page,
        page_size=pagination.page_size,
        summary=summary,
    )

    if cache:
        await cache.set(cache_key, response.model_dump())

    return response
