"""Authorization and permission management."""

from .permission_service import PermissionService, Action, Resource, get_permission_service
from .policies import (
    Policy,
    AccountPolicy,
    OpportunityPolicy,
    ProposalPolicy,
    DeliverablePolicy,
    InvoicePolicy,
)
from .rbac import Role, Permission, has_role, has_permission
from .jwt import (
    ALLOW_INSECURE_JWT,
    JWT_ALGORITHM,
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_REFRESH_TOKEN_EXPIRE_DAYS,
    JWT_SECRET,
    JWTConfigurationError,
    JWTError,
    JWTExpiredSignatureError,
    JWTValidationError,
    create_access_token,
    create_refresh_token,
    decode_token,
)

__all__ = [
    "PermissionService",
    "get_permission_service",
    "Action",
    "Resource",
    "Policy",
    "AccountPolicy",
    "OpportunityPolicy",
    "ProposalPolicy",
    "DeliverablePolicy",
    "InvoicePolicy",
    "Role",
    "Permission",
    "has_role",
    "has_permission",
    "ALLOW_INSECURE_JWT",
    "JWT_ALGORITHM",
    "JWT_ACCESS_TOKEN_EXPIRE_MINUTES",
    "JWT_REFRESH_TOKEN_EXPIRE_DAYS",
    "JWT_SECRET",
    "JWTConfigurationError",
    "JWTError",
    "JWTExpiredSignatureError",
    "JWTValidationError",
    "create_access_token",
    "create_refresh_token",
    "decode_token",
]
