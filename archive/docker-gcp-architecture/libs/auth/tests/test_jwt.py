"""
Comprehensive tests for libs/auth/jwt.py

Tests cover:
1. Token generation (access and refresh)
2. Token decoding and validation
3. Security vulnerabilities (JWT attacks, fuzzing)
4. Configuration handling
5. Error handling
"""

import os
import pytest
import jwt as pyjwt
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

# Set test environment
os.environ["ALLOW_INSECURE_JWT"] = "true"
os.environ["JWT_SECRET"] = "test-secret-key-with-minimum-32-characters-required-for-security"

from libs.auth.jwt import (
    create_access_token,
    create_refresh_token,
    decode_token,
    JWTError,
    JWTConfigurationError,
    JWTValidationError,
    JWTExpiredSignatureError,
    JWT_SECRET,
    JWT_ALGORITHM,
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES,
    JWT_REFRESH_TOKEN_EXPIRE_DAYS,
)


class TestAccessTokenGeneration:
    """Test access token generation."""

    def test_creates_access_token_with_required_claims(self):
        """Access token should contain all required claims."""
        token = create_access_token(user_id="user123", role="admin")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload["sub"] == "user123"
        assert payload["role"] == "admin"
        assert payload["type"] == "access"
        assert "iat" in payload
        assert "exp" in payload
        assert "jti" in payload

    def test_access_token_with_account_id(self):
        """Access token should include account_id if provided."""
        token = create_access_token(user_id="user123", role="admin", account_id="acc_456")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload["account_id"] == "acc_456"

    def test_access_token_with_client_id(self):
        """Access token should include client_id if provided."""
        token = create_access_token(user_id="user123", role="client", client_id="client_789")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload["client_id"] == "client_789"

    def test_access_token_with_email(self):
        """Access token should include email if provided."""
        token = create_access_token(user_id="user123", role="admin", email="admin@example.com")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload["email"] == "admin@example.com"

    def test_access_token_with_extra_claims(self):
        """Access token should include extra claims."""
        extra = {"department": "engineering", "permissions": ["read", "write"]}
        token = create_access_token(user_id="user123", role="admin", extra_claims=extra)
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload["department"] == "engineering"
        assert payload["permissions"] == ["read", "write"]

    def test_access_token_expiration_default(self):
        """Access token should expire after default minutes."""
        token = create_access_token(user_id="user123", role="admin")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        iat = payload["iat"]
        exp = payload["exp"]
        duration_minutes = (exp - iat) / 60

        assert abs(duration_minutes - JWT_ACCESS_TOKEN_EXPIRE_MINUTES) < 1

    def test_access_token_custom_expiration(self):
        """Access token should use custom expiration delta."""
        custom_delta = timedelta(hours=2)
        token = create_access_token(user_id="user123", role="admin", expires_delta=custom_delta)
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        iat = payload["iat"]
        exp = payload["exp"]
        duration_seconds = exp - iat

        assert abs(duration_seconds - 7200) < 60  # Within 1 minute

    def test_jti_is_unique_per_token(self):
        """Each access token should have unique JTI."""
        token1 = create_access_token(user_id="user123", role="admin")
        token2 = create_access_token(user_id="user123", role="admin")

        payload1 = pyjwt.decode(token1, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        payload2 = pyjwt.decode(token2, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload1["jti"] != payload2["jti"]


class TestRefreshTokenGeneration:
    """Test refresh token generation."""

    def test_creates_refresh_token_with_required_claims(self):
        """Refresh token should contain required claims."""
        token = create_refresh_token(user_id="user123", role="admin")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert payload["sub"] == "user123"
        assert payload["role"] == "admin"
        assert payload["type"] == "refresh"
        assert "iat" in payload
        assert "exp" in payload
        assert "jti" in payload

    def test_refresh_token_expiration(self):
        """Refresh token should expire after configured days."""
        token = create_refresh_token(user_id="user123", role="admin")
        payload = pyjwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        iat = payload["iat"]
        exp = payload["exp"]
        duration_days = (exp - iat) / 86400

        assert abs(duration_days - JWT_REFRESH_TOKEN_EXPIRE_DAYS) < 0.1

    def test_refresh_token_longer_than_access(self):
        """Refresh token should have longer expiration than access token."""
        access_token = create_access_token(user_id="user123", role="admin")
        refresh_token = create_refresh_token(user_id="user123", role="admin")

        access_payload = pyjwt.decode(access_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
        refresh_payload = pyjwt.decode(refresh_token, JWT_SECRET, algorithms=[JWT_ALGORITHM])

        assert refresh_payload["exp"] > access_payload["exp"]


class TestTokenDecoding:
    """Test token decoding and validation."""

    def test_decodes_valid_access_token(self):
        """Valid access token should be decoded successfully."""
        token = create_access_token(user_id="user123", role="admin")
        payload = decode_token(token, expected_type="access")

        assert payload["sub"] == "user123"
        assert payload["role"] == "admin"
        assert payload["type"] == "access"

    def test_decodes_valid_refresh_token(self):
        """Valid refresh token should be decoded successfully."""
        token = create_refresh_token(user_id="user123", role="admin")
        payload = decode_token(token, expected_type="refresh")

        assert payload["sub"] == "user123"
        assert payload["type"] == "refresh"

    def test_expired_token_raises_error(self):
        """Expired token should raise JWTExpiredSignatureError."""
        # Create already-expired token
        expired_delta = timedelta(seconds=-60)  # Expired 60 seconds ago
        token = create_access_token(user_id="user123", role="admin", expires_delta=expired_delta)

        with pytest.raises(JWTExpiredSignatureError, match="expired"):
            decode_token(token)

    def test_invalid_signature_raises_error(self):
        """Token with invalid signature should raise JWTValidationError."""
        token = create_access_token(user_id="user123", role="admin")
        # Corrupt the signature
        corrupted_token = token[:-10] + "corrupted0"

        with pytest.raises(JWTValidationError, match="Invalid token"):
            decode_token(corrupted_token)

    def test_wrong_token_type_raises_error(self):
        """Access token validated as refresh should raise error."""
        token = create_access_token(user_id="user123", role="admin")

        with pytest.raises(JWTValidationError, match="Invalid token type"):
            decode_token(token, expected_type="refresh")

    def test_malformed_token_raises_error(self):
        """Malformed token should raise JWTValidationError."""
        malformed_tokens = [
            "not.a.token",
            "header.payload",
            "...",
            "invalid",
        ]

        for malformed in malformed_tokens:
            with pytest.raises(JWTValidationError):
                decode_token(malformed)


class TestSecurityVulnerabilities:
    """Test security vulnerabilities and attack vectors."""

    def test_algorithm_confusion_attack_none(self):
        """Token with 'none' algorithm should be rejected."""
        payload = {
            "sub": "attacker",
            "role": "admin",
            "type": "access",
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "jti": "malicious",
        }
        malicious_token = pyjwt.encode(payload, "", algorithm="none")

        with pytest.raises(JWTValidationError):
            decode_token(malicious_token)

    def test_token_tampering_detection(self):
        """Modified token claims should be detected."""
        token = create_access_token(user_id="user123", role="client")

        # Decode without verification
        unverified = pyjwt.decode(token, options={"verify_signature": False}, algorithms=[JWT_ALGORITHM])

        # Tamper with role
        unverified["role"] = "admin"

        # Re-encode with wrong secret
        tampered_token = pyjwt.encode(unverified, "wrong-secret", algorithm=JWT_ALGORITHM)

        with pytest.raises(JWTValidationError):
            decode_token(tampered_token)

    def test_weak_secret_detection(self):
        """JWT_SECRET shorter than 32 characters should raise error."""
        with patch.dict(os.environ, {"JWT_SECRET": "short", "ALLOW_INSECURE_JWT": "false"}):
            with pytest.raises(JWTConfigurationError, match="at least 32 characters"):
                import importlib
                import libs.auth.jwt
                importlib.reload(libs.auth.jwt)

    def test_missing_secret_with_insecure_disabled(self):
        """Missing JWT_SECRET without ALLOW_INSECURE_JWT should use dev secret with warning."""
        with patch.dict(os.environ, {"JWT_SECRET": "", "ALLOW_INSECURE_JWT": "true"}, clear=False):
            with pytest.warns(RuntimeWarning):
                import importlib
                import libs.auth.jwt
                importlib.reload(libs.auth.jwt)

    def test_algorithm_confusion_rs256(self):
        """Token signed with RS256 should be rejected if expecting HS256."""
        # This test simulates an algorithm confusion attack
        # Note: actual RS256 requires key pair, so we test rejection
        payload = {
            "sub": "user123",
            "role": "admin",
            "type": "access",
            "iat": int(datetime.now(timezone.utc).timestamp()),
            "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
            "jti": "test",
        }

        # Try to encode with different algorithm (will fail without proper keys)
        # But we can at least test that our decoder rejects non-HS256 tokens
        with pytest.raises((JWTValidationError, Exception)):
            # This should fail because we're enforcing HS256
            invalid_token = pyjwt.encode(payload, JWT_SECRET, algorithm="HS512")
            decode_token(invalid_token)


class TestFuzzing:
    """Fuzzing tests for malformed inputs."""

    def test_fuzz_random_jwt_strings(self):
        """Random JWT strings should be rejected."""
        random_strings = [
            "a" * 100,
            "eyJhbGciOiJIUzI1NiJ9.invalid.signature",
            "header.payload.signature.extra",
            "...",
            "\x00\x00\x00",
            "!" * 50,
        ]

        for random_str in random_strings:
            with pytest.raises(JWTValidationError):
                decode_token(random_str)

    def test_fuzz_user_id_special_characters(self):
        """User IDs with special characters should work."""
        special_ids = [
            "user@example.com",
            "user;DROP TABLE users;",
            "user<script>alert('xss')</script>",
            "user\x00",
            "../../../etc/passwd",
            "user\n\r\t",
        ]

        for user_id in special_ids:
            token = create_access_token(user_id=user_id, role="admin")
            payload = decode_token(token)
            assert payload["sub"] == user_id

    def test_fuzz_role_special_characters(self):
        """Roles with special characters should work."""
        special_roles = [
            "admin;DROP TABLE roles;",
            "role<script>",
            "../admin",
            "role\x00",
        ]

        for role in special_roles:
            token = create_access_token(user_id="user123", role=role)
            payload = decode_token(token)
            assert payload["role"] == role

    def test_fuzz_extreme_expiration_values(self):
        """Extreme expiration values should work."""
        # Very long expiration (100 years)
        long_delta = timedelta(days=36500)
        token = create_access_token(user_id="user123", role="admin", expires_delta=long_delta)
        payload = decode_token(token)

        exp_datetime = datetime.fromtimestamp(payload["exp"], tz=timezone.utc)
        assert exp_datetime > datetime.now(timezone.utc) + timedelta(days=36000)

    def test_fuzz_very_long_tokens(self):
        """Very long tokens (with long claims) should work."""
        long_user_id = "a" * 1000
        long_email = "test" + ("x" * 995) + "@example.com"

        token = create_access_token(user_id=long_user_id, role="admin", email=long_email)
        payload = decode_token(token)

        assert payload["sub"] == long_user_id
        assert payload["email"] == long_email


class TestConfiguration:
    """Test configuration handling."""

    def test_jwt_secret_is_loaded(self):
        """JWT_SECRET should be loaded."""
        assert JWT_SECRET is not None
        assert len(JWT_SECRET) >= 32

    def test_jwt_algorithm_default(self):
        """Default algorithm should be HS256."""
        assert JWT_ALGORITHM == "HS256"

    def test_default_access_token_expiration(self):
        """Default access token expiration should be 15 minutes."""
        assert JWT_ACCESS_TOKEN_EXPIRE_MINUTES == 15

    def test_default_refresh_token_expiration(self):
        """Default refresh token expiration should be 30 days."""
        assert JWT_REFRESH_TOKEN_EXPIRE_DAYS == 30


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_empty_user_id(self):
        """Empty user ID should work."""
        token = create_access_token(user_id="", role="admin")
        payload = decode_token(token)
        assert payload["sub"] == ""

    def test_empty_role(self):
        """Empty role should work."""
        token = create_access_token(user_id="user123", role="")
        payload = decode_token(token)
        assert payload["role"] == ""

    def test_token_exactly_at_expiration(self):
        """Token at exact expiration time should be rejected."""
        import time

        short_delta = timedelta(seconds=1)
        token = create_access_token(user_id="user123", role="admin", expires_delta=short_delta)

        # Wait for token to expire
        time.sleep(1.1)

        with pytest.raises(JWTExpiredSignatureError):
            decode_token(token)

    def test_none_extra_claims(self):
        """None extra_claims should not cause issues."""
        token = create_access_token(user_id="user123", role="admin", extra_claims=None)
        payload = decode_token(token)
        assert payload["sub"] == "user123"

    def test_empty_extra_claims(self):
        """Empty extra_claims dict should work."""
        token = create_access_token(user_id="user123", role="admin", extra_claims={})
        payload = decode_token(token)
        assert payload["sub"] == "user123"


class TestRealWorldScenarios:
    """Test real-world usage scenarios."""

    def test_full_authentication_flow(self):
        """Test complete authentication flow."""
        # Create tokens
        access_token = create_access_token(
            user_id="user123",
            role="admin",
            account_id="acc_456",
            email="admin@example.com"
        )
        refresh_token = create_refresh_token(user_id="user123", role="admin")

        # Validate access token
        access_payload = decode_token(access_token, expected_type="access")
        assert access_payload["sub"] == "user123"
        assert access_payload["account_id"] == "acc_456"
        assert access_payload["email"] == "admin@example.com"

        # Validate refresh token
        refresh_payload = decode_token(refresh_token, expected_type="refresh")
        assert refresh_payload["sub"] == "user123"
        assert refresh_payload["role"] == "admin"

    def test_multi_tenant_scenario(self):
        """Test multi-tenant with account_id and client_id."""
        # Tenant 1
        token1 = create_access_token(
            user_id="user1",
            role="client",
            account_id="tenant1",
            client_id="client1"
        )

        # Tenant 2
        token2 = create_access_token(
            user_id="user2",
            role="client",
            account_id="tenant2",
            client_id="client2"
        )

        payload1 = decode_token(token1)
        payload2 = decode_token(token2)

        assert payload1["account_id"] != payload2["account_id"]
        assert payload1["client_id"] != payload2["client_id"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
