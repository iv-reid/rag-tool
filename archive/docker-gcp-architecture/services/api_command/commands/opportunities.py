"""
Opportunity Commands

Handles opportunity creation and stage progression.
"""

import uuid
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field, EmailStr

from libs.domain.value_objects import Money, Percentage
from libs.domain.exceptions import DomainValidationError
from decimal import Decimal
from libs.auth import PermissionService, Resource, Action
from services.api_command.deps import (
    Actor,
    get_actor,
    get_correlation_id,
    get_event_store,
    get_permission_service_dep,
)
from services.api_command.domain.repositories import OpportunityRepository
from services.api_command.domain.aggregates.opportunity import OpportunityAggregate
from services.api_command.infra.event_store import EventStore

from shared.logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter()


class CreateOpportunityRequest(BaseModel):
    """Request to create opportunity"""

    account_id: UUID
    name: str = Field(..., min_length=1, max_length=200)
    amount: float = Field(..., gt=0)
    stage: str = Field(default="Prospecting")
    probability: int = Field(default=10, ge=0, le=100)


class CreateOpportunityResponse(BaseModel):
    """Response from creating opportunity"""

    opportunity_id: str
    event_id: str
    message: str = "Opportunity created successfully"


class AdvanceStageRequest(BaseModel):
    """Request to advance opportunity stage"""

    new_stage: str = Field(..., min_length=1)


class AdvanceStageResponse(BaseModel):
    """Response from advancing stage"""

    opportunity_id: str
    event_id: str
    new_stage: str
    message: str = "Stage advanced successfully"


class UpdateOpportunityRequest(BaseModel):
    """Request to update opportunity attributes."""

    amount: float | None = Field(None, gt=0)


class UpdateOpportunityResponse(BaseModel):
    """Response after updating opportunity."""

    opportunity_id: str
    event_id: str
    message: str = "Opportunity updated successfully"


class StakeholderRequest(BaseModel):
    """Request payload for stakeholder management."""

    email: EmailStr


class StakeholderResponse(BaseModel):
    """Response for stakeholder updates."""

    opportunity_id: str
    event_id: str
    email: EmailStr
    message: str


@router.post(
    "",
    response_model=CreateOpportunityResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Opportunity",
)
async def create_opportunity(
    request: CreateOpportunityRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> CreateOpportunityResponse:
    """Create a new sales opportunity"""

    # 1. Authorize: Check if actor can create opportunities
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.OPPORTUNITY,
        action=Action.CREATE,
    )

    # 2. Execute domain logic
    opportunity_id = str(uuid.uuid4())

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    aggregate = OpportunityAggregate.create(
        opportunity_id,
        account_id=str(request.account_id),
        name=request.name,
        amount=Money(request.amount, "USD"),
        stage=request.stage,
        probability=Percentage(request.probability),
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 3. Save
    repo = OpportunityRepository(event_store)
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)

    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("opportunity_created", opportunity_id=opportunity_id, event_id=event_id)

    return CreateOpportunityResponse(
        opportunity_id=opportunity_id,
        event_id=event_id,
    )


@router.post(
    "/{opportunity_id}/advance-stage",
    response_model=AdvanceStageResponse,
    summary="Advance Opportunity Stage",
)
async def advance_stage(
    opportunity_id: str,
    request: AdvanceStageRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> AdvanceStageResponse:
    """Advance opportunity to next stage"""

    # 1. Load aggregate
    repo = OpportunityRepository(event_store)
    aggregate = await repo.get(opportunity_id)

    # 2. Authorize: Check if actor can advance stage (ownership + permission check)
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.OPPORTUNITY,
        action="advance_stage",
        resource_data={
            "id": opportunity_id,
            "account_id": aggregate.account_id,
            "created_by": aggregate.created_by,
        },
    )

    # 3. Execute domain logic
    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    aggregate.advance_stage(
        new_stage=request.new_stage,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 4. Save
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("stage_advanced", opportunity_id=opportunity_id, new_stage=request.new_stage)

    return AdvanceStageResponse(
        opportunity_id=opportunity_id,
        event_id=event_id,
        new_stage=request.new_stage,
    )


@router.patch(
    "/{opportunity_id}",
    response_model=UpdateOpportunityResponse,
    summary="Update Opportunity",
)
async def update_opportunity(
    opportunity_id: str,
    request: UpdateOpportunityRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> UpdateOpportunityResponse:
    repo = OpportunityRepository(event_store)
    aggregate = await repo.get(opportunity_id)

    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.OPPORTUNITY,
        action=Action.UPDATE,
        resource_data={
            "id": opportunity_id,
            "account_id": aggregate.account_id,
            "created_by": aggregate.created_by,
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    if request.amount is not None:
        new_currency = aggregate.amount.currency if aggregate.amount else "USD"
        aggregate.update_amount(
            amount=Money(Decimal(str(request.amount)), new_currency),
            actor=actor_payload,
            correlation_id=correlation_id,
        )

    pending = aggregate.uncommitted_events.copy()
    if not pending:
        raise DomainValidationError("No changes supplied for update")

    await repo.save(aggregate)
    event_id = pending[0]["event_id"] if pending else ""

    logger.info("opportunity_updated", opportunity_id=opportunity_id, event_id=event_id)

    return UpdateOpportunityResponse(
        opportunity_id=opportunity_id,
        event_id=event_id,
    )


@router.post(
    "/{opportunity_id}/stakeholders",
    response_model=StakeholderResponse,
    summary="Add Opportunity Stakeholder",
)
async def add_opportunity_stakeholder(
    opportunity_id: str,
    request: StakeholderRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> StakeholderResponse:
    repo = OpportunityRepository(event_store)
    aggregate = await repo.get(opportunity_id)

    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.OPPORTUNITY,
        action=Action.UPDATE,
        resource_data={
            "id": opportunity_id,
            "account_id": aggregate.account_id,
            "created_by": aggregate.created_by,
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    aggregate.add_stakeholder(
        request.email,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    pending = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending[0]["event_id"] if pending else ""

    logger.info(
        "opportunity_stakeholder_added",
        opportunity_id=opportunity_id,
        email=request.email,
        event_id=event_id,
    )

    return StakeholderResponse(
        opportunity_id=opportunity_id,
        event_id=event_id,
        email=request.email,
        message="Stakeholder added",
    )


@router.delete(
    "/{opportunity_id}/stakeholders",
    response_model=StakeholderResponse,
    summary="Remove Opportunity Stakeholder",
)
async def remove_opportunity_stakeholder(
    opportunity_id: str,
    request: StakeholderRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> StakeholderResponse:
    repo = OpportunityRepository(event_store)
    aggregate = await repo.get(opportunity_id)

    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.OPPORTUNITY,
        action=Action.UPDATE,
        resource_data={
            "id": opportunity_id,
            "account_id": aggregate.account_id,
            "created_by": aggregate.created_by,
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    aggregate.remove_stakeholder(
        request.email,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    pending = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending[0]["event_id"] if pending else ""

    logger.info(
        "opportunity_stakeholder_removed",
        opportunity_id=opportunity_id,
        email=request.email,
        event_id=event_id,
    )

    return StakeholderResponse(
        opportunity_id=opportunity_id,
        event_id=event_id,
        email=request.email,
        message="Stakeholder removed",
    )
