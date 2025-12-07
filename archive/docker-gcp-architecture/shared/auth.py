"""
JWT Authentication Middleware

Production-grade JWT authentication with expiration, refresh tokens, and secure defaults.

Environment Variables:
    JWT_SECRET: Secret key for signing tokens (REQUIRED in production)
    JWT_ALGORITHM: Algorithm for signing (default: HS256)
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: Access token TTL (default: 15)
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: Refresh token TTL (default: 30)

Production Integration:
    Replace this with Auth0, Clerk, or similar:
    - from auth0.authentication import GetToken
    - from clerk_backend_api import Clerk
"""

import os
import secrets
import jwt
from datetime import datetime, timedelta, timezone
from typing import Optional, Dict, Tuple
from fastapi import HTTPException, Security, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

# Configuration
ALLOW_INSECURE_JWT = os.getenv("ALLOW_INSECURE_JWT", "false").lower() == "true"

def get_jwt_secret() -> str:
    """Get JWT secret from Secret Manager in production."""
    deployment_mode = os.getenv("DEPLOYMENT_MODE", "local")

    if deployment_mode == "gcp":
        try:
            import google.cloud.secretmanager as secretmanager
        except ImportError:
            raise RuntimeError("google-cloud-secret-manager is not installed. Run: pip install google-cloud-secret-manager")

        client = secretmanager.SecretManagerServiceClient()
        project_id = os.getenv("GCP_PROJECT_ID")
        if not project_id:
            raise RuntimeError("GCP_PROJECT_ID must be set in GCP deployment mode")

        secret_name = f"projects/{project_id}/secrets/jwt-secret/versions/latest"
        try:
            response = client.access_secret_version(request={"name": secret_name})
            return response.payload.data.decode("UTF-8")
        except Exception as e:
            raise RuntimeError(f"Failed to access secret manager: {e}")
    else:
        secret = os.getenv("JWT_SECRET")
        if not secret:
            if not ALLOW_INSECURE_JWT:
                raise RuntimeError("JWT_SECRET must be set for local development")
            return "dev-secret-INSECURE-change-in-production"
        return secret

JWT_SECRET = get_jwt_secret()

if len(JWT_SECRET) < 32:
    raise RuntimeError("JWT_SECRET must be at least 32 characters long for security")

JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
JWT_ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "15"))
JWT_REFRESH_TOKEN_EXPIRE_DAYS = int(os.getenv("JWT_REFRESH_TOKEN_EXPIRE_DAYS", "30"))

import redis

# Redis-based token revocation (distributed across instances)
# Set REDIS_URL environment variable to Redis instance (Cloud Memorystore in GCP)
redis_client = redis.from_url(
    os.getenv("REDIS_URL", "redis://localhost:6379"),
    decode_responses=True
)


def revoke_token(token: str, ttl_seconds: int = 2592000) -> None:
    """Revoke token using Redis with TTL."""
    redis_client.setex(f"revoked:{token}", time=ttl_seconds, value="1")

def is_token_revoked(token: str) -> bool:
    """Check if token is revoked in Redis."""
    return redis_client.exists(f"revoked:{token}") > 0
def create_token(user_id: str, role: str, token_type: str = "access") -> str:
    """
    Create JWT token for user with expiration.

    Args:
        user_id: Unique user identifier
        role: User role (admin, client, etc.)
        token_type: "access" or "refresh"

    Returns:
        Encoded JWT token string

    Security:
        - Includes expiration time (exp claim)
        - Includes issued-at time (iat claim)
        - Uses explicit algorithm (HS256)
    """
    now = datetime.now(timezone.utc)

    if token_type == "access":
        expires_delta = timedelta(minutes=JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    else:  # refresh
        expires_delta = timedelta(days=JWT_REFRESH_TOKEN_EXPIRE_DAYS)

    payload = {
        "sub": user_id,
        "role": role,
        "type": token_type,
        "iat": now,
        "exp": now + expires_delta,
        "jti": secrets.token_hex(16),
    }

    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def verify_token(
    credentials: HTTPAuthorizationCredentials = Security(security),
    required_type: str = "access"
) -> Dict:
    """
    Verify JWT token and return payload.

    Args:
        credentials: HTTP Bearer token from request
        required_type: Expected token type ("access" or "refresh")

    Returns:
        Decoded token payload

    Raises:
        HTTPException: If token is invalid, expired, or revoked

    Security:
        - Validates signature with explicit algorithm
        - Checks expiration time
        - Checks token revocation status
        - Validates token type
    """
    token = credentials.credentials

    # Check if token is revoked
    if is_token_revoked(token):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked"
        )

    try:
        # Decode with explicit algorithm to prevent algorithm manipulation attacks
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM]
        )

        # Validate token type
        if payload.get("type") != required_type:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail=f"Invalid token type: expected {required_type}"
            )

        return payload

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired"
        )
    except jwt.InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token: {str(e)}"
        )


def revoke_token(token: str) -> None:
    """
    Revoke a token (add to revocation list).

    Args:
        token: JWT token string to revoke

    Note:
        In production, use Redis with TTL matching token expiration:
        redis.setex(f"revoked:{token}", ttl=token_expiry, value="1")
    """
    _revoked_tokens.add(token)


def refresh_access_token(refresh_token: str) -> Tuple[str, str]:
    """
    Exchange refresh token for new access token.

    Args:
        refresh_token: Valid refresh token

    Returns:
        Tuple of (new_access_token, new_refresh_token)

    Raises:
        HTTPException: If refresh token is invalid
    """
    try:
        # Verify refresh token
        payload = jwt.decode(
            refresh_token,
            JWT_SECRET,
            algorithms=[JWT_ALGORITHM]
        )

        if payload.get("type") != "refresh":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid refresh token"
            )

        # Check revocation
        if refresh_token in _revoked_tokens:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Refresh token has been revoked"
            )

        # Create new tokens
        user_id = payload["sub"]
        role = payload["role"]

        new_access_token = create_token(user_id, role, "access")
        new_refresh_token = create_token(user_id, role, "refresh")

        # Revoke old refresh token
        revoke_token(refresh_token)

        return new_access_token, new_refresh_token

    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token has expired"
        )
    except jwt.InvalidTokenError as e:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid refresh token: {str(e)}"
        )


def require_role(required_role: str):
    """
    Dependency for requiring specific role.

    Args:
        required_role: Role required to access endpoint (e.g., "admin")

    Returns:
        Dependency function for FastAPI

    Example:
        @app.post("/admin/projects")
        async def create_project(
            payload: dict = Depends(require_role("admin"))
        ):
            return {"user_id": payload["sub"]}
    """
    def role_checker(credentials: HTTPAuthorizationCredentials = Security(security)) -> Dict:
        payload = verify_token(credentials)

        if payload.get("role") != required_role:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions: requires {required_role} role"
            )

        return payload

    return role_checker
