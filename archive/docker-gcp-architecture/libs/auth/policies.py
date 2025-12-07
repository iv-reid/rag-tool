"""
Attribute-Based Access Control (ABAC) Policies.

Policies define fine-grained authorization rules based on:
- User attributes (role, user_id, account_id)
- Resource attributes (owner, account, status)
- Context (time, IP, etc.)
"""

from abc import ABC, abstractmethod
from typing import Any, Dict
import structlog

from .rbac import Role, Permission, has_permission

logger = structlog.get_logger()


class Policy(ABC):
    """Base class for authorization policies."""

    @abstractmethod
    async def can_perform(
        self,
        actor: Dict[str, Any],
        action: str,
        resource: Dict[str, Any] | None = None,
    ) -> bool:
        """
        Check if actor can perform action on resource.

        Args:
            actor: Actor information (user_id, role, account_id)
            action: Action to perform (e.g., 'create', 'update', 'approve')
            resource: Optional resource data for context-based checks

        Returns:
            True if action is authorized
        """
        pass


class AccountPolicy(Policy):
    """Authorization policy for Account resources."""

    async def can_perform(
        self,
        actor: Dict[str, Any],
        action: str,
        resource: Dict[str, Any] | None = None,
    ) -> bool:
        """
        Account authorization rules:
        - CREATE: Any authenticated user
        - READ: Account owner or admin
        - UPDATE: Account owner or admin
        - DELETE: Admin only
        """
        role = actor.get("role")
        user_id = actor.get("user_id")

        if action == "create":
            # Any authenticated user can create an account
            return True

        if action == "read":
            # Owner or admin can read
            if has_permission(role, Permission.ACCOUNT_READ):
                if role == "admin":
                    return True
                # Check ownership
                if resource:
                    return resource.get("owner_id") == user_id
            return False

        if action in ("update", "delete"):
            # Admin can update/delete any account
            if role == "admin":
                return True
            # Owner can update their account (but not delete)
            if action == "update" and resource:
                return resource.get("owner_id") == user_id
            return False

        return False


class OpportunityPolicy(Policy):
    """Authorization policy for Opportunity resources."""

    async def can_perform(
        self,
        actor: Dict[str, Any],
        action: str,
        resource: Dict[str, Any] | None = None,
    ) -> bool:
        """
        Opportunity authorization rules:
        - CREATE: Sales role or account owner
        - READ: Account owner, sales team, or admin
        - UPDATE: Opportunity creator, sales team, or admin
        - ADVANCE_STAGE: Sales team or admin
        """
        role = actor.get("role")
        user_id = actor.get("user_id")
        account_id = actor.get("account_id")

        if action == "create":
            # Sales role or admin can create
            return has_permission(role, Permission.OPPORTUNITY_CREATE)

        if action == "read":
            # Sales, admin, or same account
            if has_permission(role, Permission.OPPORTUNITY_READ):
                if role in ("admin", "sales"):
                    return True
                # Check if in same account
                if resource:
                    return resource.get("account_id") == account_id
            return False

        if action == "update":
            if has_permission(role, Permission.OPPORTUNITY_UPDATE):
                if role == "admin":
                    return True
                # Creator or same account
                if resource:
                    return (
                        resource.get("created_by") == user_id
                        or resource.get("account_id") == account_id
                    )
            return False

        if action == "advance_stage":
            return has_permission(role, Permission.OPPORTUNITY_ADVANCE_STAGE)

        return False


class ProposalPolicy(Policy):
    """Authorization policy for Proposal resources."""

    async def can_perform(
        self,
        actor: Dict[str, Any],
        action: str,
        resource: Dict[str, Any] | None = None,
    ) -> bool:
        """
        Proposal authorization rules:
        - CREATE: Sales role or account owner
        - READ: Account owner, sales, or client (if shared)
        - UPDATE: Proposal creator or admin (only if not signed)
        - SHARE: Proposal creator, sales, or admin
        - SIGN: Client only (must be shared with them)
        """
        role = actor.get("role")
        user_id = actor.get("user_id")
        account_id = actor.get("account_id")

        if action == "create":
            return has_permission(role, Permission.PROPOSAL_CREATE)

        if action == "read":
            if has_permission(role, Permission.PROPOSAL_READ):
                if role in ("admin", "sales"):
                    return True
                if role == "client" and resource:
                    # Client can read if proposal is shared with them
                    shared_with = resource.get("shared_with", [])
                    user_email = actor.get("email")
                    return user_email in shared_with
                # Account member can read
                if resource:
                    return resource.get("account_id") == account_id
            return False

        if action == "update":
            if not resource:
                return False
            # Cannot update signed proposal
            if resource.get("status") == "signed":
                return False
            if has_permission(role, Permission.PROPOSAL_UPDATE):
                if role == "admin":
                    return True
                return resource.get("drafted_by") == user_id
            return False

        if action == "share":
            return has_permission(role, Permission.PROPOSAL_SHARE)

        if action == "sign":
            if role != "client":
                return False
            if not resource:
                return False
            # Client must be in shared_with list
            shared_with = resource.get("shared_with", [])
            user_email = actor.get("email")
            return user_email in shared_with

        return False


class ProjectPolicy(Policy):
    """Authorization policy for Project resources."""

    async def can_perform(
        self,
        actor: Dict[str, Any],
        action: str,
        resource: Dict[str, Any] | None = None,
    ) -> bool:
        role = actor.get("role")
        account_id = actor.get("account_id")
        client_id = actor.get("client_id")

        # Normalize identifiers for comparison
        resource_account = resource.get("account_id") if resource else None
        resource_client = resource.get("client_id") if resource else None

        if action == "create":
            return has_permission(role, Permission.PROJECT_CREATE)

        if action == "read":
            if has_permission(role, Permission.PROJECT_READ):
                if role == Role.CLIENT.value:
                    return bool(resource_client) and resource_client == client_id
                if resource_account and account_id:
                    return str(resource_account) == str(account_id)
                # Allow if resource context unavailable (list endpoints handle filtering)
                return True
            return False

        if action == "update":
            if has_permission(role, Permission.PROJECT_UPDATE):
                if role == Role.ADMIN.value:
                    return True
                if resource_account and account_id:
                    return str(resource_account) == str(account_id)
            return False

        if action == "delete":
            return role == Role.ADMIN.value

        return False


class DeliverablePolicy(Policy):
    """Authorization policy for Deliverable resources."""

    async def can_perform(
        self,
        actor: Dict[str, Any],
        action: str,
        resource: Dict[str, Any] | None = None,
    ) -> bool:
        """
        Deliverable authorization rules:
        - CREATE/SUBMIT: Team member, PM, or admin
        - READ: Project team or client
        - UPDATE: Deliverable creator or PM (only if not approved)
        - APPROVE: Client only (must be project client)
        """
        role = actor.get("role")
        user_id = actor.get("user_id")
        account_id = actor.get("account_id")

        if action in ("create", "submit"):
            return has_permission(role, Permission.DELIVERABLE_CREATE)

        if action == "read":
            if has_permission(role, Permission.DELIVERABLE_READ):
                if role in ("admin", "project_manager"):
                    return True
                if role == "client" and resource:
                    # Client can read their project deliverables
                    return resource.get("client_id") == user_id
                # Team member can read
                if resource:
                    team_members = resource.get("team_members", [])
                    return user_id in team_members
            return False

        if action == "update":
            if not resource:
                return False
            # Cannot update approved deliverable
            if resource.get("status") == "approved":
                return False
            if has_permission(role, Permission.DELIVERABLE_UPDATE):
                if role in ("admin", "project_manager"):
                    return True
                return resource.get("submitted_by") == user_id
            return False

        if action == "approve":
            if role != "client":
                return False
            if not resource:
                return False
            # Must be in SUBMITTED status
            if resource.get("status") != "submitted":
                return False
            # Client must be the project client
            return resource.get("client_id") == user_id

        return False


class InvoicePolicy(Policy):
    """Authorization policy for Invoice resources."""

    async def can_perform(
        self,
        actor: Dict[str, Any],
        action: str,
        resource: Dict[str, Any] | None = None,
    ) -> bool:
        """
        Invoice authorization rules:
        - CREATE: Finance team or admin
        - READ: Finance, admin, or client (for their invoices)
        - UPDATE: Finance or admin (only if not paid)
        - RECORD_PAYMENT: Finance or admin
        """
        role = actor.get("role")
        user_id = actor.get("user_id")

        if action == "create":
            return has_permission(role, Permission.INVOICE_CREATE)

        if action == "read":
            if has_permission(role, Permission.INVOICE_READ):
                if role in ("admin", "finance"):
                    return True
                if role == "client" and resource:
                    # Client can read their invoices
                    return resource.get("client_id") == user_id
            return False

        if action == "update":
            if not resource:
                return False
            # Cannot update paid invoice
            if resource.get("status") in ("paid", "partially_paid"):
                return False
            return has_permission(role, Permission.INVOICE_UPDATE)

        if action == "record_payment":
            return has_permission(role, Permission.INVOICE_RECORD_PAYMENT)

        return False


__all__ = [
    "Policy",
    "AccountPolicy",
    "OpportunityPolicy",
    "ProposalPolicy",
    "DeliverablePolicy",
    "InvoicePolicy",
]
