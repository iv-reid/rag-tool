"""
Invoice Commands

Handles invoice creation and payment recording.
"""

import uuid
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from libs.domain.value_objects import Money
from services.api_command.deps import Actor, get_actor, get_correlation_id, get_event_store, get_permission_service_dep
from services.api_command.domain.repositories import InvoiceRepository
from services.api_command.domain.aggregates.invoice import InvoiceAggregate
from services.api_command.infra.event_store import EventStore

from libs.auth import PermissionService, Resource, Action

from shared.logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter()


class IssueInvoiceRequest(BaseModel):
    """Request to issue invoice"""

    project_id: UUID
    invoice_type: str = Field(..., pattern="^(deposit|milestone|time_and_materials)$")
    amount: float = Field(..., gt=0)
    due_date: str  # ISO date


class IssueInvoiceResponse(BaseModel):
    """Response from issuing invoice"""

    invoice_id: str
    event_id: str
    message: str = "Invoice issued successfully"


class RecordPaymentRequest(BaseModel):
    """Request to record payment"""

    amount: float = Field(..., gt=0)
    payment_method: str


class RecordPaymentResponse(BaseModel):
    """Response from recording payment"""

    invoice_id: str
    payment_id: str
    event_id: str
    message: str = "Payment recorded successfully"


@router.post(
    "",
    response_model=IssueInvoiceResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Issue Invoice",
)
async def issue_invoice(
    request: IssueInvoiceRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> IssueInvoiceResponse:
    """Issue a new invoice"""
    # 1. Authorize
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.INVOICE,
        action=Action.CREATE,
    )

    invoice_id = str(uuid.uuid4())

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    # 2. Execute domain logic
    aggregate = InvoiceAggregate.issue(
        invoice_id,
        project_id=str(request.project_id),
        invoice_type=request.invoice_type,
        amount=Money(request.amount, "USD"),
        due_date=datetime.fromisoformat(request.due_date),
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 3. Save
    repo = InvoiceRepository(event_store)
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("invoice_issued", invoice_id=invoice_id)

    return IssueInvoiceResponse(
        invoice_id=invoice_id,
        event_id=event_id,
    )


@router.post(
    "/{invoice_id}/payments",
    response_model=RecordPaymentResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Record Payment",
)
async def record_payment(
    invoice_id: str,
    request: RecordPaymentRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> RecordPaymentResponse:
    """Record payment against invoice"""
    # 1. Load aggregate
    repo = InvoiceRepository(event_store)
    aggregate = await repo.get(invoice_id)

    # 2. Authorize
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.INVOICE,
        action="record_payment",
        resource_data={
            "invoice_id": invoice_id,
            "status": aggregate.status if hasattr(aggregate, "status") else "issued",
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    # 3. Execute domain logic
    aggregate.record_payment(
        amount=Money(request.amount, "USD"),
        payment_method=request.payment_method,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 4. Save
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event = pending_events[0] if pending_events else {}

    logger.info("payment_recorded", invoice_id=invoice_id, payment_id=event.get("data", {}).get("payment_id"))

    return RecordPaymentResponse(
        invoice_id=invoice_id,
        payment_id=event.get("data", {}).get("payment_id", ""),
        event_id=event.get("event_id", ""),
    )
