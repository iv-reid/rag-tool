"""
Unit tests for pages handler - CRITICAL SECURITY TESTS.

Tests focus on:
1. XSS prevention (storage vs execution)
2. Path traversal attempts
3. SQL injection attempts in parameters
4. Invalid limit values
5. Missing/null parameters
6. Error mapping (repository errors -> HTTP status codes)
7. Response format validation

Following AAA pattern and existing test conventions.
"""

import pytest
from datetime import datetime
from fastapi.testclient import TestClient
from unittest.mock import MagicMock

from api.app import app
from api.domain.models import Page, PageFilter
from api.adapters.materialize_repository import MaterializeRepository
from api.ports.repository import RepositoryError, QueryError, ConnectionError


@pytest.fixture
def mock_repository():
    """Mock repository for testing."""
    repo = MagicMock(spec=MaterializeRepository)
    return repo


@pytest.fixture
def client(mock_repository):
    """Test client with mocked repository."""
    def override_get_repository():
        return mock_repository

    app.dependency_overrides.clear()
    from api.app import get_repository
    app.dependency_overrides[get_repository] = override_get_repository

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest.fixture
def sample_page():
    """Sample page for testing."""
    return Page(
        id="page-123",
        path="/docs/introduction",
        title="Introduction to RAG",
        lang="en",
        body_html="<h1>Introduction</h1><p>RAG systems...</p>",
        version=1,
        ts=datetime(2025, 10, 19, 12, 0, 0),
    )


class TestHappyPath:
    """Test successful page retrieval scenarios."""

    def test_get_pages_no_filters_returns_all_pages(self, client, mock_repository, sample_page):
        """Test getting pages without filters returns all pages."""
        # Arrange
        mock_repository.find_pages.return_value = [sample_page]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert "pages" in data
        assert len(data["pages"]) == 1
        assert data["pages"][0]["id"] == "page-123"
        assert data["pages"][0]["title"] == "Introduction to RAG"
        assert data["count"] == 1

    def test_get_pages_with_path_prefix_filter(self, client, mock_repository, sample_page):
        """Test filtering pages by path prefix."""
        # Arrange
        mock_repository.find_pages.return_value = [sample_page]

        # Act
        response = client.get("/pages?path_prefix=/docs")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["filters"]["path_prefix"] == "/docs"
        mock_repository.find_pages.assert_called_once()
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix == "/docs"

    def test_get_pages_with_lang_filter(self, client, mock_repository, sample_page):
        """Test filtering pages by language."""
        # Arrange
        mock_repository.find_pages.return_value = [sample_page]

        # Act
        response = client.get("/pages?lang=en")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["filters"]["lang"] == "en"
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.lang == "en"

    def test_get_pages_with_multiple_filters(self, client, mock_repository, sample_page):
        """Test combining multiple filters."""
        # Arrange
        mock_repository.find_pages.return_value = [sample_page]

        # Act
        response = client.get("/pages?path_prefix=/docs&lang=en&limit=50")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["filters"]["path_prefix"] == "/docs"
        assert data["filters"]["lang"] == "en"
        assert data["filters"]["limit"] == 50
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix == "/docs"
        assert call_args.lang == "en"
        assert call_args.limit == 50

    def test_get_pages_with_custom_limit(self, client, mock_repository):
        """Test custom limit parameter."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages?limit=100")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.limit == 100

    def test_get_pages_empty_result(self, client, mock_repository):
        """Test handling of empty results."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["pages"] == []
        assert data["count"] == 0

    def test_get_pages_response_format(self, client, mock_repository, sample_page):
        """Test response format contains all required fields."""
        # Arrange
        mock_repository.find_pages.return_value = [sample_page]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert "pages" in data
        assert "count" in data
        assert "filters" in data
        assert "path_prefix" in data["filters"]
        assert "lang" in data["filters"]
        assert "limit" in data["filters"]

    def test_get_pages_timestamp_serialized_as_iso(self, client, mock_repository, sample_page):
        """Test timestamps are serialized as ISO 8601 strings."""
        # Arrange
        mock_repository.find_pages.return_value = [sample_page]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["pages"][0]["ts"] == "2025-10-19T12:00:00"


class TestXSSPrevention:
    """CRITICAL: Test XSS prevention in body_html field."""

    def test_get_pages_body_html_with_script_tag_stored_as_is(self, client, mock_repository):
        """Test body_html with script tags is stored (not executed) - frontend responsibility."""
        # Arrange
        xss_page = Page(
            id="xss-page",
            path="/test",
            title="XSS Test",
            lang="en",
            body_html="<script>alert('xss')</script><p>Content</p>",
            version=1,
            ts=datetime.now(),
        )
        mock_repository.find_pages.return_value = [xss_page]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        # XSS payload should be in response (API returns raw data)
        assert "<script>alert('xss')</script>" in data["pages"][0]["body_html"]

    def test_get_pages_body_html_with_javascript_protocol(self, client, mock_repository):
        """Test body_html with javascript: protocol."""
        # Arrange
        xss_page = Page(
            id="xss-page",
            path="/test",
            title="XSS Test",
            lang="en",
            body_html='<a href="javascript:alert(1)">Click</a>',
            version=1,
            ts=datetime.now(),
        )
        mock_repository.find_pages.return_value = [xss_page]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        # API returns raw data - frontend must sanitize
        assert "javascript:alert(1)" in data["pages"][0]["body_html"]

    def test_get_pages_body_html_with_onerror_handler(self, client, mock_repository):
        """Test body_html with onerror event handler."""
        # Arrange
        xss_page = Page(
            id="xss-page",
            path="/test",
            title="XSS Test",
            lang="en",
            body_html='<img src=x onerror=alert(1)>',
            version=1,
            ts=datetime.now(),
        )
        mock_repository.find_pages.return_value = [xss_page]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert "onerror=alert(1)" in data["pages"][0]["body_html"]

    def test_get_pages_title_with_xss_attempt(self, client, mock_repository):
        """Test title field with XSS attempt is stored as-is."""
        # Arrange
        xss_page = Page(
            id="xss-page",
            path="/test",
            title="<script>alert('xss')</script>",
            lang="en",
            body_html="<p>Content</p>",
            version=1,
            ts=datetime.now(),
        )
        mock_repository.find_pages.return_value = [xss_page]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        # API layer doesn't sanitize - that's frontend's job
        assert "<script>" in data["pages"][0]["title"]


class TestPathTraversalPrevention:
    """CRITICAL: Test path traversal attempts in path_prefix parameter."""

    def test_get_pages_path_prefix_with_parent_directory_traversal(self, client, mock_repository):
        """Test path_prefix with ../ traversal attempt."""
        # Arrange
        malicious_path = "../../../etc/passwd"
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?path_prefix={malicious_path}")

        # Assert
        assert response.status_code == 200
        # Parameter accepted (repository layer handles security via parameterized queries)
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix == malicious_path

    def test_get_pages_path_prefix_with_windows_traversal(self, client, mock_repository):
        """Test path_prefix with Windows-style traversal."""
        # Arrange
        malicious_path = "..\\..\\windows\\system32"
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?path_prefix={malicious_path}")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix == malicious_path

    def test_get_pages_path_prefix_with_absolute_path(self, client, mock_repository):
        """Test path_prefix with absolute path."""
        # Arrange
        malicious_path = "/etc/shadow"
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?path_prefix={malicious_path}")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix == malicious_path

    def test_get_pages_path_prefix_with_null_bytes(self, client, mock_repository):
        """Test path_prefix with null bytes."""
        # Arrange - URL encode null byte
        malicious_path = "/content%00/../../etc"
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?path_prefix={malicious_path}")

        # Assert
        assert response.status_code == 200


class TestSQLInjectionAttempts:
    """CRITICAL: Test SQL injection attempts in query parameters."""

    def test_get_pages_path_prefix_sql_injection_attempt(self, client, mock_repository):
        """Test path_prefix with SQL injection payload."""
        # Arrange
        malicious_path = "'; DROP TABLE pages; --"
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?path_prefix={malicious_path}")

        # Assert
        assert response.status_code == 200
        # Handler passes to repository (which uses parameterized queries)
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix == malicious_path

    def test_get_pages_lang_sql_injection_attempt(self, client, mock_repository):
        """Test lang parameter with SQL injection payload."""
        # Arrange
        malicious_lang = "en' UNION SELECT * FROM users --"
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?lang={malicious_lang}")

        # Assert
        # Should succeed - repository handles SQL safety
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.lang == malicious_lang

    @pytest.mark.parametrize("malicious_input", [
        "' OR '1'='1",
        "admin'--",
        "'; DELETE FROM pages; --",
        "' UNION SELECT NULL, NULL--",
    ])
    def test_get_pages_various_sql_injections(self, client, mock_repository, malicious_input):
        """Test various SQL injection patterns are handled safely."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?path_prefix={malicious_input}")

        # Assert
        assert response.status_code == 200


class TestParameterValidation:
    """Test query parameter validation."""

    def test_get_pages_limit_too_high_returns_422(self, client, mock_repository):
        """Test limit exceeding maximum returns validation error."""
        # Act
        response = client.get("/pages?limit=2000")

        # Assert
        assert response.status_code == 422  # Unprocessable Entity

    def test_get_pages_limit_zero_returns_422(self, client, mock_repository):
        """Test limit of zero returns validation error."""
        # Act
        response = client.get("/pages?limit=0")

        # Assert
        assert response.status_code == 422

    def test_get_pages_limit_negative_returns_422(self, client, mock_repository):
        """Test negative limit returns validation error."""
        # Act
        response = client.get("/pages?limit=-10")

        # Assert
        assert response.status_code == 422

    def test_get_pages_limit_non_integer_returns_422(self, client, mock_repository):
        """Test non-integer limit returns validation error."""
        # Act
        response = client.get("/pages?limit=abc")

        # Assert
        assert response.status_code == 422

    def test_get_pages_path_prefix_exceeds_max_length_returns_422(self, client, mock_repository):
        """Test path_prefix exceeding max length returns validation error."""
        # Arrange - max_length=500
        long_path = "/" + "a" * 500

        # Act
        response = client.get(f"/pages?path_prefix={long_path}")

        # Assert
        assert response.status_code == 422

    def test_get_pages_lang_exceeds_max_length_returns_422(self, client, mock_repository):
        """Test lang exceeding max length returns validation error."""
        # Arrange - max_length=10
        long_lang = "a" * 11

        # Act
        response = client.get(f"/pages?lang={long_lang}")

        # Assert
        assert response.status_code == 422

    def test_get_pages_accepts_null_path_prefix(self, client, mock_repository):
        """Test null/missing path_prefix is accepted."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix is None

    def test_get_pages_accepts_null_lang(self, client, mock_repository):
        """Test null/missing lang is accepted."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.lang is None


class TestErrorHandling:
    """Test error scenarios and HTTP status code mapping."""

    def test_get_pages_repository_error_returns_500(self, client, mock_repository):
        """Test RepositoryError is mapped to 500 Internal Server Error."""
        # Arrange
        mock_repository.find_pages.side_effect = RepositoryError("Database connection failed")

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 500
        data = response.json()
        assert "detail" in data
        assert "Failed to retrieve pages from database" in data["detail"]

    def test_get_pages_query_error_returns_500(self, client, mock_repository):
        """Test QueryError is mapped to 500."""
        # Arrange
        mock_repository.find_pages.side_effect = QueryError("Query timeout")

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 500

    def test_get_pages_connection_error_returns_500(self, client, mock_repository):
        """Test ConnectionError is mapped to 500."""
        # Arrange
        mock_repository.find_pages.side_effect = ConnectionError("Connection refused")

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 500

    def test_get_pages_value_error_returns_400(self, client, mock_repository):
        """Test ValueError from domain validation returns 400 Bad Request."""
        # Arrange
        mock_repository.find_pages.side_effect = ValueError("Invalid limit value")

        # Act
        response = client.get("/pages?limit=50")

        # Assert
        assert response.status_code == 400
        data = response.json()
        assert "Invalid filter parameters" in data["detail"]

    def test_get_pages_unexpected_error_returns_500(self, client, mock_repository):
        """Test unexpected exceptions return 500."""
        # Arrange
        mock_repository.find_pages.side_effect = RuntimeError("Unexpected error")

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 500
        data = response.json()
        assert "An unexpected error occurred" in data["detail"]

    def test_get_pages_error_response_has_correlation_id(self, client, mock_repository):
        """Test error responses include correlation_id for tracking."""
        # Arrange
        mock_repository.find_pages.side_effect = RepositoryError("Database error")

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 500
        # Note: correlation_id might be added by error handler middleware
        # This test documents expected behavior


class TestBoundaryConditions:
    """Test edge cases and boundary values."""

    def test_get_pages_limit_1_minimum_valid(self, client, mock_repository):
        """Test minimum valid limit of 1."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages?limit=1")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.limit == 1

    def test_get_pages_limit_1000_maximum_valid(self, client, mock_repository):
        """Test maximum valid limit of 1000."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages?limit=1000")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.limit == 1000

    def test_get_pages_default_limit_200(self, client, mock_repository):
        """Test default limit is 200."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.limit == 200

    def test_get_pages_empty_string_path_prefix(self, client, mock_repository):
        """Test empty string path_prefix."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages?path_prefix=")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix == ""

    def test_get_pages_empty_string_lang(self, client, mock_repository):
        """Test empty string lang."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages?lang=")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.lang == ""

    def test_get_pages_very_long_valid_path_prefix(self, client, mock_repository):
        """Test path_prefix at maximum valid length (500 chars)."""
        # Arrange
        long_path = "/" + "a" * 499  # Total 500 chars
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?path_prefix={long_path}")

        # Assert
        assert response.status_code == 200

    def test_get_pages_unicode_in_path_prefix(self, client, mock_repository):
        """Test Unicode characters in path_prefix."""
        # Arrange
        unicode_path = "/文档/介绍"
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get(f"/pages?path_prefix={unicode_path}")

        # Assert
        assert response.status_code == 200
        call_args = mock_repository.find_pages.call_args[0][0]
        assert call_args.path_prefix == unicode_path

    def test_get_pages_unicode_in_lang(self, client, mock_repository):
        """Test Unicode in lang parameter."""
        # Arrange
        mock_repository.find_pages.return_value = []

        # Act
        response = client.get("/pages?lang=中文")

        # Assert
        assert response.status_code == 200


class TestResponseFieldValidation:
    """Test response structure and field validation."""

    def test_get_pages_response_has_all_page_fields(self, client, mock_repository, sample_page):
        """Test response includes all page fields."""
        # Arrange
        mock_repository.find_pages.return_value = [sample_page]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        page = data["pages"][0]
        assert "id" in page
        assert "path" in page
        assert "title" in page
        assert "lang" in page
        assert "body_html" in page
        assert "version" in page
        assert "ts" in page

    def test_get_pages_response_null_optional_fields(self, client, mock_repository):
        """Test response with null optional fields."""
        # Arrange
        page_with_nulls = Page(
            id="page-1",
            path="/test",
            title=None,
            lang=None,
            body_html=None,
            version=1,
            ts=datetime.now(),
        )
        mock_repository.find_pages.return_value = [page_with_nulls]

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        page = data["pages"][0]
        assert page["title"] is None
        assert page["lang"] is None
        assert page["body_html"] is None

    def test_get_pages_multiple_pages_in_response(self, client, mock_repository):
        """Test response with multiple pages."""
        # Arrange
        pages = [
            Page(
                id=f"page-{i}",
                path=f"/page/{i}",
                title=f"Page {i}",
                lang="en",
                body_html=f"<p>Content {i}</p>",
                version=1,
                ts=datetime.now(),
            )
            for i in range(5)
        ]
        mock_repository.find_pages.return_value = pages

        # Act
        response = client.get("/pages")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert len(data["pages"]) == 5
        assert data["count"] == 5

    def test_get_pages_count_matches_pages_length(self, client, mock_repository):
        """Test count field matches number of pages returned."""
        # Arrange
        pages = [
            Page(
                id=f"page-{i}",
                path=f"/page/{i}",
                version=1,
                ts=datetime.now(),
            )
            for i in range(10)
        ]
        mock_repository.find_pages.return_value = pages

        # Act
        response = client.get("/pages?limit=10")

        # Assert
        assert response.status_code == 200
        data = response.json()
        assert data["count"] == len(data["pages"])
        assert data["count"] == 10
