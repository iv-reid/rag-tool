"""
Comprehensive tests for shared/auth.py

Tests cover:
1. Token generation and validation
2. Security vulnerabilities (JWT attacks)
3. Token revocation and refresh
4. Role-based access control
5. Fuzzing for malformed tokens
"""

import os
import time
import jwt as pyjwt
import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock, patch
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials

# Set environment variables before importing auth module
os.environ["ALLOW_INSECURE_JWT"] = "true"
os.environ["JWT_SECRET"] = "test-secret-key-with-minimum-32-characters-required"

from shared.auth import (
    create_token,
    verify_token,
    revoke_token,
    refresh_access_token,
    require_role,
    _revoked_tokens,
    JWT_SECRET,
    JWT_ALGORITHM,
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_REFRESH_TOKEN_EXPIRE_DAYS,
)


class TestTokenCreation:
    """Test token generation functionality."""

    def test_create_access_token_contains_required_claims(self):
        """Access token should contain all required claims."""
        token = create_token("user123", "admin", "access")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload["sub"] == "user123"
        assert payload["role"] == "admin"
        assert payload["type"] == "access"
        assert "iat" in payload
        assert "exp" in payload
        assert "jti" in payload

    def test_create_refresh_token_contains_required_claims(self):
        """Refresh token should contain all required claims."""
        token = create_token("user456", "client", "refresh")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload["sub"] == "user456"
        assert payload["role"] == "client"
        assert payload["type"] == "refresh"
        assert "iat" in payload
        assert "exp" in payload
        assert "jti" in payload

    def test_access_token_expiration_is_correct(self):
        """Access token should expire after configured minutes."""
        token = create_token("user789", "admin", "access")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        iat = datetime.fromtimestamp(payload["iat"], tz=timezone.utc)
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        duration = (exp - iat).total_seconds() / 60

        assert abs(duration - JWT_ACCESS_TOKEN_EXPIRE_MINUTES) < 1  # Within 1 minute

    def test_refresh_token_expiration_is_correct(self):
        """Refresh token should expire after configured days."""
        token = create_token("user000", "client", "refresh")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        iat = datetime.fromtimestamp(payload["iat"], tz=timezone.utc)
        exp = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        duration = (exp - iat).total_seconds() / 86400

        assert abs(duration - JWT_REFRESH_TOKEN_EXPIRE_DAYS) < 0.1  # Within 2.4 hours

    def test_jti_is_unique_across_tokens(self):
        """Each token should have a unique JTI claim."""
        token1 = create_token("user1", "admin", "access")
        token2 = create_token("user1", "admin", "access")

        payload1 = pyjwt.decode(token1, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        payload2 = pyjwt.decode(token2, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload1["jti"] != payload2["jti"]

    def test_different_users_get_different_tokens(self):
        """Tokens for different users should have different subjects."""
        token1 = create_token("user1", "admin", "access")
        token2 = create_token("user2", "admin", "access")

        payload1 = pyjwt.decode(token1, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        payload2 = pyjwt.decode(token2, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload1["sub"] != payload2["sub"]


class TestTokenValidation:
    """Test token validation functionality."""

    def test_valid_access_token_passes_verification(self):
        """Valid access token should be verified successfully."""
        token = create_token("user123", "admin", "access")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        payload = verify_token(credentials, required_type="access")

        assert payload["sub"] == "user123"
        assert payload["role"] == "admin"
        assert payload["type"] == "access"

    def test_valid_refresh_token_passes_verification(self):
        """Valid refresh token should be verified successfully."""
        token = create_token("user456", "client", "refresh")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        payload = verify_token(credentials, required_type="refresh")

        assert payload["sub"] == "user456"
        assert payload["type"] == "refresh"

    def test_expired_token_raises_exception(self):
        """Expired token should raise HTTPException with 401."""
        # Create token with negative expiration (already expired)
        now = datetime.now(timezone.utc)
        expired_payload = {
            "sub": "user123",
            "role": "admin",
            "type": "access",
            "iat": now - timedelta(hours=2),
            "exp": now - timedelta(hours=1),  # Expired 1 hour ago
            "jti": "test-jti",
        }
        expired_token = pyjwt.encode(expired_payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=expired_token)

        with pytest.raises(HTTPException) as exc_info:
            verify_token(credentials)

        assert exc_info.value.status_code == 401
        assert "expired" in exc_info.value.detail.lower()

    def test_invalid_signature_raises_exception(self):
        """Token with invalid signature should raise HTTPException."""
        token = create_token("user123", "admin", "access")
        # Modify token to corrupt signature
        corrupted_token = token[:-10] + "corrupted0"
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=corrupted_token)

        with pytest.raises(HTTPException) as exc_info:
            verify_token(credentials)

        assert exc_info.value.status_code == 401
        assert "invalid" in exc_info.value.detail.lower()

    def test_wrong_token_type_raises_exception(self):
        """Access token used as refresh token should raise exception."""
        token = create_token("user123", "admin", "access")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        with pytest.raises(HTTPException) as exc_info:
            verify_token(credentials, required_type="refresh")

        assert exc_info.value.status_code == 401
        assert "invalid token type" in exc_info.value.detail.lower()

    def test_revoked_token_raises_exception(self):
        """Revoked token should raise HTTPException."""
        token = create_token("user123", "admin", "access")
        revoke_token(token)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        with pytest.raises(HTTPException) as exc_info:
            verify_token(credentials)

        assert exc_info.value.status_code == 401
        assert "revoked" in exc_info.value.detail.lower()

        # Clean up
        _revoked_tokens.discard(token)


class TestSecurityVulnerabilities:
    """Test security vulnerabilities and attack vectors."""

    def test_algorithm_confusion_attack_none(self):
        """Token with 'none' algorithm should be rejected."""
        # Create token with 'none' algorithm (algorithm confusion attack)
        payload = {
            "sub": "user123",
            "role": "admin",
            "type": "access",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(hours=1),
            "jti": "malicious-jti",
        }
        malicious_token = pyjwt.encode(payload, "", algorithm="none")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=malicious_token)

        with pytest.raises(HTTPException) as exc_info:
            verify_token(credentials)

        assert exc_info.value.status_code == 401

    def test_token_tampering_detection(self):
        """Modified token claims should be detected."""
        token = create_token("user123", "client", "access")

        # Decode without verification
        unverified_payload = pyjwt.decode(token, options={"verify_signature": False}, algorithms=[JWT_ALGORITHM])

        # Tamper with role claim
        unverified_payload["role"] = "admin"

        # Re-encode with same secret (but signature won't match)
        tampered_token = pyjwt.encode(unverified_payload, "wrong-secret", algorithm=JWT_ALGORITHM)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=tampered_token)

        with pytest.raises(HTTPException) as exc_info:
            verify_token(credentials)

        assert exc_info.value.status_code == 401

    def test_weak_secret_detection(self):
        """JWT module should reject secrets shorter than 32 characters."""
        with patch.dict(os.environ, {"JWT_SECRET": "short", "ALLOW_INSECURE_JWT": "false"}):
            with pytest.raises(RuntimeError) as exc_info:
                import importlib
                import shared.auth
                importlib.reload(shared.auth)

            assert "at least 32 characters" in str(exc_info.value)

    def test_missing_jwt_secret_without_insecure_flag(self):
        """Missing JWT_SECRET without ALLOW_INSECURE_JWT should raise error."""
        with patch.dict(os.environ, {"JWT_SECRET": "", "ALLOW_INSECURE_JWT": "false"}, clear=True):
            with pytest.raises(RuntimeError) as exc_info:
                import importlib
                import shared.auth
                importlib.reload(shared.auth)

            assert "JWT_SECRET" in str(exc_info.value)

    def test_malformed_jwt_structure(self):
        """Malformed JWT strings should be rejected."""
        malformed_tokens = [
            "not.a.jwt",  # Invalid structure
            "header.payload",  # Missing signature
            "..",  # Empty parts
            "eyJhbGciOiJIUzI1NiJ9.invalid-base64.signature",  # Invalid base64
        ]

        for malformed in malformed_tokens:
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=malformed)
            with pytest.raises(HTTPException):
                verify_token(credentials)


class TestTokenRevocation:
    """Test token revocation functionality."""

    def test_revoke_token_adds_to_revocation_list(self):
        """Revoking a token should add it to the revocation list."""
        token = create_token("user123", "admin", "access")
        initial_size = len(_revoked_tokens)

        revoke_token(token)

        assert len(_revoked_tokens) == initial_size + 1
        assert token in _revoked_tokens

        # Clean up
        _revoked_tokens.discard(token)

    def test_revoked_token_cannot_be_used(self):
        """Revoked token should fail validation."""
        token = create_token("user123", "admin", "access")
        revoke_token(token)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        with pytest.raises(HTTPException) as exc_info:
            verify_token(credentials)

        assert exc_info.value.status_code == 401

        # Clean up
        _revoked_tokens.discard(token)


class TestTokenRefresh:
    """Test token refresh functionality."""

    def test_refresh_token_generates_new_tokens(self):
        """Valid refresh token should generate new access and refresh tokens."""
        refresh_token = create_token("user123", "admin", "refresh")

        new_access, new_refresh = refresh_access_token(refresh_token)

        # Verify new access token
        access_payload = pyjwt.decode(new_access, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        assert access_payload["sub"] == "user123"
        assert access_payload["role"] == "admin"
        assert access_payload["type"] == "access"

        # Verify new refresh token
        refresh_payload = pyjwt.decode(new_refresh, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        assert refresh_payload["sub"] == "user123"
        assert refresh_payload["type"] == "refresh"

        # Clean up
        _revoked_tokens.discard(refresh_token)

    def test_refresh_token_revokes_old_token(self):
        """Refreshing should revoke the old refresh token."""
        refresh_token = create_token("user123", "admin", "refresh")

        new_access, new_refresh = refresh_access_token(refresh_token)

        # Old refresh token should be revoked
        assert refresh_token in _revoked_tokens

        # Clean up
        _revoked_tokens.discard(refresh_token)

    def test_invalid_refresh_token_raises_exception(self):
        """Invalid refresh token should raise HTTPException."""
        invalid_token = "invalid.token.here"

        with pytest.raises(HTTPException) as exc_info:
            refresh_access_token(invalid_token)

        assert exc_info.value.status_code == 401

    def test_access_token_cannot_be_used_for_refresh(self):
        """Access token should not be accepted as refresh token."""
        access_token = create_token("user123", "admin", "access")

        with pytest.raises(HTTPException) as exc_info:
            refresh_access_token(access_token)

        assert exc_info.value.status_code == 401
        assert "invalid refresh token" in exc_info.value.detail.lower()

    def test_expired_refresh_token_raises_exception(self):
        """Expired refresh token should raise HTTPException."""
        now = datetime.now(timezone.utc)
        expired_payload = {
            "sub": "user123",
            "role": "admin",
            "type": "refresh",
            "iat": now - timedelta(days=31),
            "exp": now - timedelta(days=1),  # Expired
            "jti": "test-jti",
        }
        expired_token = pyjwt.encode(expired_payload, JWT_SECRET, algorithm=JWT_ALGORITHM)

        with pytest.raises(HTTPException) as exc_info:
            refresh_access_token(expired_token)

        assert exc_info.value.status_code == 401
        assert "expired" in exc_info.value.detail.lower()


class TestRoleBasedAccess:
    """Test role-based access control."""

    def test_require_role_accepts_matching_role(self):
        """User with matching role should pass authorization."""
        token = create_token("user123", "admin", "access")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        role_checker = require_role("admin")
        payload = role_checker(credentials)

        assert payload["role"] == "admin"

    def test_require_role_rejects_non_matching_role(self):
        """User with non-matching role should fail authorization."""
        token = create_token("user123", "client", "access")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        role_checker = require_role("admin")

        with pytest.raises(HTTPException) as exc_info:
            role_checker(credentials)

        assert exc_info.value.status_code == 403
        assert "insufficient permissions" in exc_info.value.detail.lower()

    def test_require_role_with_multiple_roles(self):
        """Test multiple role requirements."""
        admin_token = create_token("admin_user", "admin", "access")
        client_token = create_token("client_user", "client", "access")

        admin_checker = require_role("admin")
        client_checker = require_role("client")

        # Admin token with admin checker
        admin_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=admin_token)
        payload = admin_checker(admin_creds)
        assert payload["role"] == "admin"

        # Client token with client checker
        client_creds = HTTPAuthorizationCredentials(scheme="Bearer", credentials=client_token)
        payload = client_checker(client_creds)
        assert payload["role"] == "client"

        # Admin token with client checker (should fail)
        with pytest.raises(HTTPException):
            client_checker(admin_creds)


class TestFuzzing:
    """Fuzzing tests for edge cases and malicious inputs."""

    def test_fuzz_user_id_special_characters(self):
        """Test user IDs with special characters."""
        special_user_ids = [
            "user@example.com",
            "user;DROP TABLE users;",
            "user<script>alert('xss')</script>",
            "user\x00null",
            "user\n\r\t",
            "../../../etc/passwd",
        ]

        for user_id in special_user_ids:
            token = create_token(user_id, "admin", "access")
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
            payload = verify_token(credentials)
            assert payload["sub"] == user_id

    def test_fuzz_role_special_characters(self):
        """Test roles with special characters."""
        special_roles = [
            "admin;DROP TABLE roles;",
            "role\x00",
            "role<script>",
            "../admin",
        ]

        for role in special_roles:
            token = create_token("user123", role, "access")
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
            payload = verify_token(credentials)
            assert payload["role"] == role

    def test_fuzz_extreme_expiration_values(self):
        """Test with extreme expiration times."""
        # Very long expiration (100 years)
        now = datetime.now(timezone.utc)
        long_payload = {
            "sub": "user123",
            "role": "admin",
            "type": "access",
            "iat": now,
            "exp": now + timedelta(days=36500),  # 100 years
            "jti": "test-jti",
        }
        long_token = pyjwt.encode(long_payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=long_token)
        payload = verify_token(credentials)
        assert payload["sub"] == "user123"

    def test_fuzz_malformed_jwt_strings(self):
        """Test various malformed JWT strings."""
        malformed = [
            "",  # Empty
            " ",  # Whitespace
            "a.b.c.d",  # Too many parts
            "header.payload.signature.extra",  # Extra parts
            "...",  # Empty parts
            "\x00\x00\x00",  # Null bytes
            "a" * 10000,  # Very long string
        ]

        for token in malformed:
            credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
            with pytest.raises(HTTPException):
                verify_token(credentials)


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_token_exactly_at_expiration(self):
        """Token exactly at expiration time should be rejected."""
        now = datetime.now(timezone.utc)
        payload = {
            "sub": "user123",
            "role": "admin",
            "type": "access",
            "iat": now - timedelta(minutes=15),
            "exp": now,  # Expires exactly now
            "jti": "test-jti",
        }
        token = pyjwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        # Sleep to ensure token expires
        time.sleep(0.1)

        with pytest.raises(HTTPException):
            verify_token(credentials)

    def test_token_with_future_iat(self):
        """Token with future issued-at time should still be valid."""
        now = datetime.now(timezone.utc)
        future_payload = {
            "sub": "user123",
            "role": "admin",
            "type": "access",
            "iat": now + timedelta(minutes=5),  # Future iat
            "exp": now + timedelta(hours=1),
            "jti": "test-jti",
        }
        token = pyjwt.encode(future_payload, JWT_SECRET, algorithm=JWT_ALGORITHM)
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)

        # Should still work (JWT doesn't validate iat by default)
        payload = verify_token(credentials)
        assert payload["sub"] == "user123"

    def test_empty_user_id(self):
        """Token with empty user ID should work (validation is application's responsibility)."""
        token = create_token("", "admin", "access")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        payload = verify_token(credentials)
        assert payload["sub"] == ""

    def test_very_long_user_id(self):
        """Token with very long user ID should work."""
        long_user_id = "a" * 1000
        token = create_token(long_user_id, "admin", "access")
        credentials = HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)
        payload = verify_token(credentials)
        assert payload["sub"] == long_user_id


class TestConfiguration:
    """Test configuration and environment variable handling."""

    def test_jwt_secret_is_loaded(self):
        """JWT_SECRET should be loaded from environment."""
        assert JWT_SECRET is not None
        assert len(JWT_SECRET) >= 32

    def test_jwt_algorithm_default(self):
        """Default algorithm should be HS256."""
        assert JWT_ALGORITHM == "HS256"

    def test_access_token_expiration_default(self):
        """Default access token expiration should be 15 minutes."""
        assert JWT_ACCESS_TOKEN_EXPIRE_MINUTES == 15

    def test_refresh_token_expiration_default(self):
        """Default refresh token expiration should be 30 days."""
        assert JWT_REFRESH_TOKEN_EXPIRE_DAYS == 30


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
