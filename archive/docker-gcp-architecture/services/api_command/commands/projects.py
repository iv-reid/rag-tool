"""
Project Commands

Handles project creation and deliverable management.
"""

import uuid
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from services.api_command.deps import Actor, get_actor, get_correlation_id, get_event_store, get_permission_service_dep
from services.api_command.domain.repositories import ProjectRepository
from services.api_command.domain.aggregates.project import ProjectAggregate
from services.api_command.infra.event_store import EventStore

from libs.auth import PermissionService, Resource, Action

from shared.logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter()


class StartProjectRequest(BaseModel):
    """Request to start project"""

    opportunity_id: UUID
    name: str = Field(..., min_length=1, max_length=200)
    start_date: str  # ISO date
    end_date: str  # ISO date


class StartProjectResponse(BaseModel):
    """Response from starting project"""

    project_id: str
    event_id: str
    message: str = "Project started successfully"


class SubmitDeliverableRequest(BaseModel):
    """Request to submit deliverable"""

    project_id: UUID
    milestone_id: UUID
    title: str = Field(..., min_length=1, max_length=200)
    artifact_uri: str  # S3/signed URL


class SubmitDeliverableResponse(BaseModel):
    """Response from submitting deliverable"""

    deliverable_id: str
    event_id: str
    message: str = "Deliverable submitted successfully"


class ApproveDeliverableRequest(BaseModel):
    """Request to approve deliverable"""

    project_id: UUID
    comment: str | None = None


class ApproveDeliverableResponse(BaseModel):
    """Response from approving deliverable"""

    deliverable_id: str
    event_id: str
    message: str = "Deliverable approved successfully"


@router.post(
    "",
    response_model=StartProjectResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Start Project",
)
async def start_project(
    request: StartProjectRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> StartProjectResponse:
    """Start a new project"""
    # 1. Authorize
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.PROJECT,
        action=Action.CREATE,
    )

    project_id = str(uuid.uuid4())

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    start_dt = datetime.fromisoformat(request.start_date)
    end_dt = datetime.fromisoformat(request.end_date)

    # 2. Execute domain logic
    aggregate = ProjectAggregate.start(
        project_id,
        opportunity_id=str(request.opportunity_id),
        name=request.name,
        start_date=start_dt,
        end_date=end_dt,
        client_id=actor.client_id,
        account_id=actor.account_id,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 3. Save
    repo = ProjectRepository(event_store)
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("project_started", project_id=project_id)

    return StartProjectResponse(
        project_id=project_id,
        event_id=event_id,
    )


@router.post(
    "/deliverables",
    response_model=SubmitDeliverableResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Submit Deliverable",
)
async def submit_deliverable(
    request: SubmitDeliverableRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> SubmitDeliverableResponse:
    """Submit deliverable for review"""
    # 1. Load aggregate
    repo = ProjectRepository(event_store)
    aggregate = await repo.get(str(request.project_id))

    # 2. Authorize
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.DELIVERABLE,
        action=Action.CREATE,
        resource_data={
            "project_id": str(request.project_id),
            "project_manager_id": getattr(aggregate, "project_manager_id", None),
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    # 3. Execute domain logic
    deliverable_id = aggregate.submit_deliverable(
        milestone_id=str(request.milestone_id),
        title=request.title,
        artifact_uri=request.artifact_uri,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 4. Save
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("deliverable_submitted", deliverable_id=deliverable_id)

    return SubmitDeliverableResponse(
        deliverable_id=deliverable_id,
        event_id=event_id,
    )


@router.post(
    "/deliverables/{deliverable_id}/approve",
    response_model=ApproveDeliverableResponse,
    summary="Approve Deliverable",
)
async def approve_deliverable(
    deliverable_id: str,
    request: ApproveDeliverableRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> ApproveDeliverableResponse:
    """Approve deliverable (client or PM)"""
    # 1. Load aggregate
    repo = ProjectRepository(event_store)
    aggregate = await repo.get(str(request.project_id))

    # 2. Authorize
    # Note: For deliverable approval, we need the deliverable's status and client_id
    # These would be available from the aggregate or a separate deliverable aggregate
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.DELIVERABLE,
        action=Action.APPROVE,
        resource_data={
            "deliverable_id": deliverable_id,
            "project_id": str(request.project_id),
            "client_id": aggregate.client_id if hasattr(aggregate, "client_id") else None,
            "status": "submitted",  # Deliverable must be in submitted status to approve
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    # 3. Execute domain logic
    aggregate.approve_deliverable(
        deliverable_id=deliverable_id,
        comment=request.comment,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 4. Save
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("deliverable_approved", deliverable_id=deliverable_id)

    return ApproveDeliverableResponse(
        deliverable_id=deliverable_id,
        event_id=event_id,
    )
