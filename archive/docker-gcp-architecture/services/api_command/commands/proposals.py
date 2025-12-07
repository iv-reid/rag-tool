"""
Proposal Commands

Handles proposal drafting, sharing, and signing.
"""

import uuid
from typing import Annotated, Any, Dict
from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from services.api_command.deps import Actor, get_actor, get_correlation_id, get_event_store, get_permission_service_dep
from services.api_command.domain.repositories import ProposalRepository
from services.api_command.domain.aggregates.proposal import ProposalAggregate
from services.api_command.infra.event_store import EventStore

from libs.auth import PermissionService, Resource, Action

from shared.logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter()


class DraftProposalRequest(BaseModel):
    """Request to draft proposal"""

    opportunity_id: UUID
    title: str = Field(..., min_length=1, max_length=200)
    content: str = Field(..., min_length=1)
    pricing: Dict[str, Any]  # subtotal, tax, total


class DraftProposalResponse(BaseModel):
    """Response from drafting proposal"""

    proposal_id: str
    event_id: str
    message: str = "Proposal drafted successfully"


class ShareProposalRequest(BaseModel):
    """Request to share proposal"""

    recipient_email: str = Field(..., pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


class ShareProposalResponse(BaseModel):
    """Response from sharing proposal"""

    proposal_id: str
    event_id: str
    message: str = "Proposal shared successfully"


class SignProposalRequest(BaseModel):
    """Request to sign proposal"""

    signer_name: str = Field(..., min_length=1)
    signature: str = Field(..., min_length=1)  # Base64 encoded signature


class SignProposalResponse(BaseModel):
    """Response from signing proposal"""

    proposal_id: str
    event_id: str
    message: str = "Proposal signed successfully"


@router.post(
    "",
    response_model=DraftProposalResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Draft Proposal",
)
async def draft_proposal(
    request: DraftProposalRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> DraftProposalResponse:
    """Draft a new proposal for an opportunity"""
    # 1. Authorize
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.PROPOSAL,
        action=Action.CREATE,
    )

    proposal_id = str(uuid.uuid4())

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    # 2. Execute domain logic
    aggregate = ProposalAggregate.draft(
        proposal_id,
        opportunity_id=str(request.opportunity_id),
        title=request.title,
        content=request.content,
        pricing=request.pricing,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 3. Save
    repo = ProposalRepository(event_store)
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("proposal_drafted", proposal_id=proposal_id)

    return DraftProposalResponse(
        proposal_id=proposal_id,
        event_id=event_id,
    )


@router.post(
    "/{proposal_id}/share",
    response_model=ShareProposalResponse,
    summary="Share Proposal",
)
async def share_proposal(
    proposal_id: str,
    request: ShareProposalRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> ShareProposalResponse:
    """Share proposal with client"""
    # 1. Load aggregate
    repo = ProposalRepository(event_store)
    aggregate = await repo.get(proposal_id)

    # 2. Authorize
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.PROPOSAL,
        action=Action.SHARE,
        resource_data={
            "proposal_id": proposal_id,
            "creator_id": aggregate.creator_id,
            "status": aggregate.status,
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    # 3. Execute domain logic
    aggregate.share(
        recipient_email=request.recipient_email,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 4. Save
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("proposal_shared", proposal_id=proposal_id)

    return ShareProposalResponse(
        proposal_id=proposal_id,
        event_id=event_id,
    )


@router.post(
    "/{proposal_id}/sign",
    response_model=SignProposalResponse,
    summary="Sign Proposal",
)
async def sign_proposal(
    proposal_id: str,
    request: SignProposalRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> SignProposalResponse:
    """Sign proposal (client acceptance)"""
    # 1. Load aggregate
    repo = ProposalRepository(event_store)
    aggregate = await repo.get(proposal_id)

    # 2. Authorize
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.PROPOSAL,
        action=Action.SIGN,
        resource_data={
            "proposal_id": proposal_id,
            "status": aggregate.status,
            "shared_with": list(getattr(aggregate, "shared_with", [])),
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    # 3. Execute domain logic
    aggregate.sign(
        signer_name=request.signer_name,
        signature=request.signature,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    # 4. Save
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("proposal_signed", proposal_id=proposal_id)

    return SignProposalResponse(
        proposal_id=proposal_id,
        event_id=event_id,
    )
