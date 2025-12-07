"""
Account Commands

Handles account creation and management.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel, Field

from libs.schemas import CreateAccount
from libs.auth import PermissionService, Resource, Action
from services.api_command.deps import (
    Actor,
    get_actor,
    get_correlation_id,
    get_event_store,
    get_permission_service_dep,
)
from services.api_command.domain.repositories import AccountRepository
from services.api_command.domain.aggregates.account import AccountAggregate
from services.api_command.infra.event_store import EventStore

from shared.logging_config import get_logger

logger = get_logger(__name__)

router = APIRouter()


class CreateAccountRequest(BaseModel):
    """Request to create account"""

    name: str = Field(..., min_length=1, max_length=200)
    industry: str = Field(..., min_length=1, max_length=100)
    website: str | None = Field(None, max_length=500)


class CreateAccountResponse(BaseModel):
    """Response from creating account"""

    account_id: str
    event_id: str
    message: str = "Account created successfully"


class UpdateAccountRequest(BaseModel):
    """Request body for updating account details."""

    name: str | None = Field(None, min_length=1, max_length=200)
    industry: str | None = Field(None, min_length=1, max_length=100)
    website: str | None = Field(None, max_length=500)


class UpdateAccountResponse(BaseModel):
    """Response returned after updating account details."""

    account_id: str
    event_id: str
    message: str = "Account updated successfully"


class ArchiveAccountResponse(BaseModel):
    """Response after archiving an account."""

    account_id: str
    event_id: str
    message: str = "Account archived"


class TransferOwnershipRequest(BaseModel):
    """Request to transfer account ownership."""

    new_owner_id: str = Field(..., min_length=1)


class TransferOwnershipResponse(BaseModel):
    """Response after transferring ownership."""

    account_id: str
    event_id: str
    new_owner_id: str
    message: str = "Ownership transferred"


@router.post(
    "",
    response_model=CreateAccountResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create Account",
    description="Create a new account in the CRM system",
)
async def create_account(
    request: CreateAccountRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> CreateAccountResponse:
    """
    Create a new account.

    This command:
    1. Authorizes actor can create accounts
    2. Generates a unique account ID
    3. Creates AccountCreated event
    4. Publishes event to crm.accounts topic
    5. Returns account ID and event ID
    """

    # 1. Authorize: Any authenticated user can create accounts
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.ACCOUNT,
        action=Action.CREATE,
    )

    # 2. Execute domain logic
    account_id = str(uuid.uuid4())

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    aggregate = AccountAggregate.create(
        account_id,
        name=request.name,
        industry=request.industry,
        website=request.website,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    repo = AccountRepository(event_store)
    pending_events = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)

    event_id = pending_events[0]["event_id"] if pending_events else ""

    logger.info("account_created", account_id=account_id, event_id=event_id)

    return CreateAccountResponse(account_id=account_id, event_id=event_id)


@router.put(
    "/{account_id}",
    response_model=UpdateAccountResponse,
    summary="Update Account",
)
async def update_account(
    account_id: str,
    request: UpdateAccountRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> UpdateAccountResponse:
    repo = AccountRepository(event_store)
    aggregate = await repo.get(account_id)

    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.ACCOUNT,
        action=Action.UPDATE,
        resource_data={
            "account_id": account_id,
            "owner_id": aggregate.owner_id,
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    aggregate.update_details(
        name=request.name,
        industry=request.industry,
        website=request.website,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    pending = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending[0]["event_id"] if pending else ""

    logger.info("account_updated", account_id=account_id, event_id=event_id)

    return UpdateAccountResponse(account_id=account_id, event_id=event_id)


@router.post(
    "/{account_id}/archive",
    response_model=ArchiveAccountResponse,
    summary="Archive Account",
)
async def archive_account(
    account_id: str,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> ArchiveAccountResponse:
    repo = AccountRepository(event_store)
    aggregate = await repo.get(account_id)

    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.ACCOUNT,
        action=Action.DELETE,
        resource_data={
            "account_id": account_id,
            "owner_id": aggregate.owner_id,
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    aggregate.archive(actor=actor_payload, correlation_id=correlation_id)

    pending = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending[0]["event_id"] if pending else ""

    logger.info("account_archived", account_id=account_id, event_id=event_id)

    return ArchiveAccountResponse(account_id=account_id, event_id=event_id)


@router.post(
    "/{account_id}/transfer-owner",
    response_model=TransferOwnershipResponse,
    summary="Transfer Account Ownership",
)
async def transfer_account_owner(
    account_id: str,
    request: TransferOwnershipRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> TransferOwnershipResponse:
    repo = AccountRepository(event_store)
    aggregate = await repo.get(account_id)

    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.ACCOUNT,
        action=Action.UPDATE,
        resource_data={
            "account_id": account_id,
            "owner_id": aggregate.owner_id,
        },
    )

    actor_payload = {
        "user_id": actor.user_id,
        "role": actor.role,
        "account_id": actor.account_id,
        "client_id": actor.client_id,
    }

    aggregate.transfer_ownership(
        new_owner_id=request.new_owner_id,
        actor=actor_payload,
        correlation_id=correlation_id,
    )

    pending = aggregate.uncommitted_events.copy()
    await repo.save(aggregate)
    event_id = pending[0]["event_id"] if pending else ""

    logger.info(
        "account_owner_transferred",
        account_id=account_id,
        new_owner=request.new_owner_id,
        event_id=event_id,
    )

    return TransferOwnershipResponse(
        account_id=account_id,
        event_id=event_id,
        new_owner_id=request.new_owner_id,
    )
