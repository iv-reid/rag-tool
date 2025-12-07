"""Role-Based Access Control (RBAC) implementation."""

from dataclasses import dataclass
from enum import Enum
from typing import Optional, Set
from uuid import UUID


@dataclass
class Actor:
    """Represents an authenticated user/system in the application."""

    user_id: UUID
    role: str
    account_id: Optional[UUID] = None
    client_id: Optional[str] = None


class Role(str, Enum):
    """User roles in the system."""
    ADMIN = "admin"
    SALES = "sales"
    PROJECT_MANAGER = "project_manager"
    FINANCE = "finance"
    CLIENT = "client"
    TEAM_MEMBER = "team_member"
    VIEWER = "viewer"
    SYSTEM = "system"


class Permission(str, Enum):
    """Granular permissions in the system."""
    # Account permissions
    ACCOUNT_CREATE = "account:create"
    ACCOUNT_READ = "account:read"
    ACCOUNT_UPDATE = "account:update"
    ACCOUNT_DELETE = "account:delete"

    # Opportunity permissions
    OPPORTUNITY_CREATE = "opportunity:create"
    OPPORTUNITY_READ = "opportunity:read"
    OPPORTUNITY_UPDATE = "opportunity:update"
    OPPORTUNITY_DELETE = "opportunity:delete"
    OPPORTUNITY_ADVANCE_STAGE = "opportunity:advance_stage"

    # Proposal permissions
    PROPOSAL_CREATE = "proposal:create"
    PROPOSAL_READ = "proposal:read"
    PROPOSAL_UPDATE = "proposal:update"
    PROPOSAL_DELETE = "proposal:delete"
    PROPOSAL_SHARE = "proposal:share"
    PROPOSAL_SIGN = "proposal:sign"

    # Project permissions
    PROJECT_CREATE = "project:create"
    PROJECT_READ = "project:read"
    PROJECT_UPDATE = "project:update"
    PROJECT_DELETE = "project:delete"

    # Deliverable permissions
    DELIVERABLE_CREATE = "deliverable:create"
    DELIVERABLE_READ = "deliverable:read"
    DELIVERABLE_UPDATE = "deliverable:update"
    DELIVERABLE_DELETE = "deliverable:delete"
    DELIVERABLE_SUBMIT = "deliverable:submit"
    DELIVERABLE_APPROVE = "deliverable:approve"

    # Invoice permissions
    INVOICE_CREATE = "invoice:create"
    INVOICE_READ = "invoice:read"
    INVOICE_UPDATE = "invoice:update"
    INVOICE_DELETE = "invoice:delete"
    INVOICE_RECORD_PAYMENT = "invoice:record_payment"

    # Admin permissions
    ADMIN_ALL = "admin:*"


# Role to Permissions mapping
ROLE_PERMISSIONS: dict[Role, Set[Permission]] = {
    Role.ADMIN: {Permission.ADMIN_ALL},  # Admin has all permissions

    Role.SALES: {
        Permission.ACCOUNT_CREATE,
        Permission.ACCOUNT_READ,
        Permission.ACCOUNT_UPDATE,
        Permission.OPPORTUNITY_CREATE,
        Permission.OPPORTUNITY_READ,
        Permission.OPPORTUNITY_UPDATE,
        Permission.OPPORTUNITY_ADVANCE_STAGE,
        Permission.PROPOSAL_CREATE,
        Permission.PROPOSAL_READ,
        Permission.PROPOSAL_UPDATE,
        Permission.PROPOSAL_SHARE,
    },

    Role.PROJECT_MANAGER: {
        Permission.PROJECT_CREATE,
        Permission.PROJECT_READ,
        Permission.PROJECT_UPDATE,
        Permission.DELIVERABLE_CREATE,
        Permission.DELIVERABLE_READ,
        Permission.DELIVERABLE_UPDATE,
        Permission.DELIVERABLE_SUBMIT,
    },

    Role.FINANCE: {
        Permission.INVOICE_CREATE,
        Permission.INVOICE_READ,
        Permission.INVOICE_UPDATE,
        Permission.INVOICE_RECORD_PAYMENT,
        Permission.ACCOUNT_READ,
        Permission.PROJECT_READ,
    },

    Role.CLIENT: {
        Permission.PROPOSAL_READ,
        Permission.PROPOSAL_SIGN,
        Permission.DELIVERABLE_READ,
        Permission.DELIVERABLE_APPROVE,
        Permission.INVOICE_READ,
        Permission.PROJECT_READ,
    },

    Role.TEAM_MEMBER: {
        Permission.DELIVERABLE_CREATE,
        Permission.DELIVERABLE_READ,
        Permission.DELIVERABLE_UPDATE,
        Permission.PROJECT_READ,
    },

    Role.VIEWER: {
        Permission.ACCOUNT_READ,
        Permission.OPPORTUNITY_READ,
        Permission.PROPOSAL_READ,
        Permission.PROJECT_READ,
        Permission.DELIVERABLE_READ,
        Permission.INVOICE_READ,
    },

    Role.SYSTEM: {Permission.ADMIN_ALL},  # System processes have all permissions
}


def has_role(user_role: str, required_role: Role) -> bool:
    """
    Check if user has a specific role.

    Args:
        user_role: User's role as string
        required_role: Required role

    Returns:
        True if user has the role
    """
    try:
        return Role(user_role) == required_role or Role(user_role) == Role.ADMIN
    except ValueError:
        return False


def has_permission(user_role: str, required_permission: Permission) -> bool:
    """
    Check if user role has a specific permission.

    Args:
        user_role: User's role as string
        required_permission: Required permission

    Returns:
        True if user's role includes the permission
    """
    try:
        role = Role(user_role)
    except ValueError:
        return False

    permissions = ROLE_PERMISSIONS.get(role, set())

    # Check for admin wildcard permission
    if Permission.ADMIN_ALL in permissions:
        return True

    return required_permission in permissions


def get_permissions_for_role(role: Role) -> Set[Permission]:
    """
    Get all permissions for a role.

    Args:
        role: Role to get permissions for

    Returns:
        Set of permissions
    """
    return ROLE_PERMISSIONS.get(role, set())


__all__ = [
    "Actor",
    "Role",
    "Permission",
    "ROLE_PERMISSIONS",
    "has_role",
    "has_permission",
    "get_permissions_for_role",
]
