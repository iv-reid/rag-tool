"""Permission service for centralized authorization checks."""

from dataclasses import asdict
from enum import Enum
from typing import Any, Dict, Type, Union
import structlog

from libs.domain.exceptions import AuthorizationError

from .policies import (
    Policy,
    AccountPolicy,
    OpportunityPolicy,
    ProposalPolicy,
    ProjectPolicy,
    DeliverablePolicy,
    InvoicePolicy,
)
from .rbac import Actor

logger = structlog.get_logger()


class Resource(str, Enum):
    """Resource types in the system."""
    ACCOUNT = "account"
    OPPORTUNITY = "opportunity"
    PROPOSAL = "proposal"
    PROJECT = "project"
    DELIVERABLE = "deliverable"
    INVOICE = "invoice"


class Action(str, Enum):
    """Common actions across resources."""
    CREATE = "create"
    READ = "read"
    UPDATE = "update"
    DELETE = "delete"
    SHARE = "share"
    SIGN = "sign"
    SUBMIT = "submit"
    APPROVE = "approve"
    ADVANCE_STAGE = "advance_stage"
    RECORD_PAYMENT = "record_payment"


class PermissionService:
    """
    Centralized permission service using policy-based authorization.

    Delegates authorization decisions to resource-specific policies,
    providing a clean interface for command handlers.
    """

    def __init__(self):
        """Initialize permission service with policy registry."""
        self._policies: Dict[Resource, Policy] = {
            Resource.ACCOUNT: AccountPolicy(),
            Resource.OPPORTUNITY: OpportunityPolicy(),
            Resource.PROPOSAL: ProposalPolicy(),
            Resource.PROJECT: ProjectPolicy(),
            Resource.DELIVERABLE: DeliverablePolicy(),
            Resource.INVOICE: InvoicePolicy(),
        }

    def register_policy(self, resource: Resource, policy: Policy) -> None:
        """
        Register a custom policy for a resource.

        Args:
            resource: Resource type
            policy: Policy instance
        """
        self._policies[resource] = policy

    async def authorize(
        self,
        actor: Union[Actor, Dict[str, Any]],
        resource_type: Union[Resource, str],
        action: Union[Action, str],
        context: Dict[str, Any] | None = None,
        resource_data: Dict[str, Any] | None = None,
    ) -> None:
        """
        Authorize an action.

        Raises AuthorizationError if not authorized.

        Args:
            actor: Actor object or dict with actor information (user_id, role, account_id)
            resource_type: Type of resource (Resource enum or string)
            action: Action to perform (Action enum or string)
            context: Optional context data (alias for resource_data)
            resource_data: Optional resource data for context

        Raises:
            AuthorizationError: If action is not authorized
        """
        # Convert Actor to dict if needed
        actor_dict = asdict(actor) if isinstance(actor, Actor) else actor

        # Convert resource_type to Resource enum if it's a string
        if isinstance(resource_type, str):
            try:
                resource_type = Resource(resource_type)
            except ValueError:
                # If not a valid Resource enum value, keep as is for custom resources
                pass

        # Use context if provided, otherwise fall back to resource_data
        data = context if context is not None else resource_data

        authorized = await self.check(actor_dict, resource_type, action, data)

        if not authorized:
            resource_type_str = resource_type.value if isinstance(resource_type, Resource) else str(resource_type)
            logger.warning(
                "authorization.denied",
                user_id=actor_dict.get("user_id"),
                role=actor_dict.get("role"),
                resource_type=resource_type_str,
                action=str(action),
                resource_id=data.get("id") if data else None,
            )

            raise AuthorizationError(
                f"User {actor_dict.get('user_id')} with role {actor_dict.get('role')} "
                f"is not authorized to {action} {resource_type_str}"
            )

        resource_type_str = resource_type.value if isinstance(resource_type, Resource) else str(resource_type)
        logger.info(
            "authorization.granted",
            user_id=actor_dict.get("user_id"),
            role=actor_dict.get("role"),
            resource_type=resource_type_str,
            action=str(action),
        )

    async def check(
        self,
        actor: Dict[str, Any],
        resource_type: Resource,
        action: Action | str,
        resource_data: Dict[str, Any] | None = None,
    ) -> bool:
        """
        Check if action is authorized (non-throwing version).

        Args:
            actor: Actor information (user_id, role, account_id)
            resource_type: Type of resource
            action: Action to perform
            resource_data: Optional resource data for context

        Returns:
            True if authorized, False otherwise
        """
        policy = self._policies.get(resource_type)

        if not policy:
            logger.error(
                "authorization.no_policy",
                resource_type=resource_type.value,
            )
            return False

        action_str = action.value if isinstance(action, Action) else action

        try:
            return await policy.can_perform(actor, action_str, resource_data)
        except Exception as e:
            logger.error(
                "authorization.policy_error",
                resource_type=resource_type.value,
                action=action_str,
                error=str(e),
                exc_info=True,
            )
            return False

    async def can_create(
        self,
        actor: Dict[str, Any],
        resource_type: Resource,
    ) -> bool:
        """Check if actor can create a resource."""
        return await self.check(actor, resource_type, Action.CREATE)

    async def can_read(
        self,
        actor: Dict[str, Any],
        resource_type: Resource,
        resource_data: Dict[str, Any],
    ) -> bool:
        """Check if actor can read a resource."""
        return await self.check(actor, resource_type, Action.READ, resource_data)

    async def can_update(
        self,
        actor: Dict[str, Any],
        resource_type: Resource,
        resource_data: Dict[str, Any],
    ) -> bool:
        """Check if actor can update a resource."""
        return await self.check(actor, resource_type, Action.UPDATE, resource_data)

    async def can_delete(
        self,
        actor: Dict[str, Any],
        resource_type: Resource,
        resource_data: Dict[str, Any],
    ) -> bool:
        """Check if actor can delete a resource."""
        return await self.check(actor, resource_type, Action.DELETE, resource_data)


# Global instance (can be replaced with DI in production)
_permission_service = PermissionService()


def get_permission_service() -> PermissionService:
    """Get the global permission service instance."""
    return _permission_service


__all__ = [
    "PermissionService",
    "Resource",
    "Action",
    "get_permission_service",
]
