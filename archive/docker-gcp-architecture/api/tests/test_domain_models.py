"""
Unit tests for domain models.

Tests pure business logic with no external dependencies.
Demonstrates testing domain invariants and validation rules.
"""

import pytest
from datetime import datetime

from api.domain.models import Item, Page, ItemFilter, PageFilter


class TestItem:
    """Test Item domain model."""

    def test_create_valid_item(self):
        """Test creating a valid item."""
        # Arrange & Act
        item = Item(
            id="test-1",
            parent_id="root",
            path="/content/test",
            kind="page",
            metadata={"title": "Test"},
            payload={"body": "Content"},
            version=1,
            ts=datetime.now(),
        )

        # Assert
        assert item.id == "test-1"
        assert item.path == "/content/test"
        assert item.version == 1

    def test_item_immutability(self):
        """Test that Item is immutable (frozen dataclass)."""
        # Arrange
        item = Item(
            id="test-1",
            parent_id=None,
            path="/test",
            kind="page",
            metadata={},
            payload={},
            version=1,
            ts=datetime.now(),
        )

        # Act & Assert
        with pytest.raises(AttributeError):
            item.id = "new-id"  # type: ignore

    def test_item_validates_empty_id(self):
        """Test that empty ID is rejected."""
        # Act & Assert
        with pytest.raises(ValueError, match="ID cannot be empty"):
            Item(
                id="",
                parent_id=None,
                path="/test",
                kind="page",
                metadata={},
                payload={},
                version=1,
                ts=datetime.now(),
            )

    def test_item_validates_path_format(self):
        """Test that path must start with /."""
        # Act & Assert
        with pytest.raises(ValueError, match="path must start with"):
            Item(
                id="test-1",
                parent_id=None,
                path="invalid-path",
                kind="page",
                metadata={},
                payload={},
                version=1,
                ts=datetime.now(),
            )

    def test_item_validates_version(self):
        """Test that version must be positive."""
        # Act & Assert
        with pytest.raises(ValueError, match="version must be positive"):
            Item(
                id="test-1",
                parent_id=None,
                path="/test",
                kind="page",
                metadata={},
                payload={},
                version=0,
                ts=datetime.now(),
            )


class TestPage:
    """Test Page domain model."""

    def test_create_valid_page(self):
        """Test creating a valid page."""
        # Arrange & Act
        page = Page(
            id="page-1",
            path="/content/home",
            title="Home Page",
            lang="en",
            body_html="<h1>Home</h1>",
            version=1,
            ts=datetime.now(),
        )

        # Assert
        assert page.id == "page-1"
        assert page.title == "Home Page"
        assert page.lang == "en"

    def test_page_with_optional_fields_none(self):
        """Test page with optional fields as None."""
        # Arrange & Act
        page = Page(
            id="page-1",
            path="/test",
            title=None,
            lang=None,
            body_html=None,
            version=1,
            ts=datetime.now(),
        )

        # Assert
        assert page.title is None
        assert page.lang is None
        assert page.body_html is None

    def test_page_validates_path_format(self):
        """Test that page path must start with /."""
        # Act & Assert
        with pytest.raises(ValueError, match="path must start with"):
            Page(
                id="page-1",
                path="invalid",
                title="Test",
                lang="en",
                body_html="",
                version=1,
                ts=datetime.now(),
            )

    def test_page_validates_lang_length(self):
        """Test that language code length is validated."""
        # Act & Assert
        with pytest.raises(ValueError, match="Language code is too long"):
            Page(
                id="page-1",
                path="/test",
                title="Test",
                lang="this-is-way-too-long-to-be-valid",
                body_html="",
                version=1,
                ts=datetime.now(),
            )


class TestItemFilter:
    """Test ItemFilter value object."""

    def test_create_valid_filter(self):
        """Test creating a valid filter."""
        # Arrange & Act
        filter_obj = ItemFilter(kind="page", path_prefix="/content", limit=100)

        # Assert
        assert filter_obj.kind == "page"
        assert filter_obj.path_prefix == "/content"
        assert filter_obj.limit == 100

    def test_filter_default_limit(self):
        """Test filter has default limit."""
        # Arrange & Act
        filter_obj = ItemFilter()

        # Assert
        assert filter_obj.limit == 200

    def test_filter_validates_limit_too_low(self):
        """Test limit validation rejects values below 1."""
        # Act & Assert
        with pytest.raises(ValueError, match="Limit must be between"):
            ItemFilter(limit=0)

    def test_filter_validates_limit_too_high(self):
        """Test limit validation rejects values above 1000."""
        # Act & Assert
        with pytest.raises(ValueError, match="Limit must be between"):
            ItemFilter(limit=2000)


class TestPageFilter:
    """Test PageFilter value object."""

    def test_create_valid_filter(self):
        """Test creating a valid page filter."""
        # Arrange & Act
        filter_obj = PageFilter(path_prefix="/docs", lang="en", limit=50)

        # Assert
        assert filter_obj.path_prefix == "/docs"
        assert filter_obj.lang == "en"
        assert filter_obj.limit == 50

    def test_filter_validates_limit_range(self):
        """Test limit validation."""
        # Act & Assert
        with pytest.raises(ValueError, match="Limit must be between"):
            PageFilter(limit=5000)
