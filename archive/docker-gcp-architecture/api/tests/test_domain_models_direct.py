"""
Comprehensive tests for API domain models following Clean Architecture.

Tests verify:
- Domain invariants
- Immutability
- Value object behavior
- Business rules
- Type safety

NO infrastructure dependencies - pure domain testing.
"""

import pytest
from datetime import datetime
from api.domain.models import Item, Page, ItemFilter, PageFilter


class TestItemDomainModel:
    """Test Item entity invariants and business rules."""

    def test_valid_item_creation(self) -> None:
        """Test creating a valid item with all required fields."""
        item = Item(
            id="item-123",
            parent_id=None,
            path="/root/child",
            kind="document",
            metadata={"title": "Test Doc"},
            payload={"content": "Hello"},
            version=1,
            ts=datetime(2025, 1, 15, 10, 0, 0),
        )

        assert item.id == "item-123"
        assert item.parent_id is None
        assert item.path == "/root/child"
        assert item.kind == "document"
        assert item.version == 1
        assert item.metadata["title"] == "Test Doc"

    def test_item_with_parent(self) -> None:
        """Test item with parent_id relationship."""
        item = Item(
            id="child-1",
            parent_id="parent-1",
            path="/parent/child",
            kind="page",
            metadata={},
            payload={},
            version=1,
            ts=datetime.utcnow(),
        )

        assert item.parent_id == "parent-1"

    def test_item_id_cannot_be_empty(self) -> None:
        """Test domain invariant: id must be non-empty."""
        with pytest.raises(ValueError, match="Item ID cannot be empty"):
            Item(
                id="",
                parent_id=None,
                path="/valid",
                kind="document",
                metadata={},
                payload={},
                version=1,
                ts=datetime.utcnow(),
            )

    def test_item_path_must_start_with_slash(self) -> None:
        """Test domain invariant: path must start with '/'."""
        with pytest.raises(ValueError, match="Item path must start with '/'"):
            Item(
                id="item-1",
                parent_id=None,
                path="invalid/path",
                kind="document",
                metadata={},
                payload={},
                version=1,
                ts=datetime.utcnow(),
            )

    def test_item_version_must_be_positive(self) -> None:
        """Test domain invariant: version must be >= 1."""
        with pytest.raises(ValueError, match="Item version must be positive"):
            Item(
                id="item-1",
                parent_id=None,
                path="/valid",
                kind="document",
                metadata={},
                payload={},
                version=0,
                ts=datetime.utcnow(),
            )

    def test_item_negative_version_rejected(self) -> None:
        """Test domain invariant: negative versions are invalid."""
        with pytest.raises(ValueError, match="Item version must be positive"):
            Item(
                id="item-1",
                parent_id=None,
                path="/valid",
                kind="document",
                metadata={},
                payload={},
                version=-5,
                ts=datetime.utcnow(),
            )

    def test_item_immutability(self) -> None:
        """Test that Item is immutable (frozen dataclass)."""
        item = Item(
            id="item-1",
            parent_id=None,
            path="/test",
            kind="doc",
            metadata={},
            payload={},
            version=1,
            ts=datetime.utcnow(),
        )

        with pytest.raises(AttributeError):
            item.id = "new-id"  # type: ignore

        with pytest.raises(AttributeError):
            item.version = 2  # type: ignore

    def test_item_complex_metadata(self) -> None:
        """Test item with nested metadata structure."""
        item = Item(
            id="item-complex",
            parent_id=None,
            path="/complex",
            kind="report",
            metadata={
                "title": "Q4 Report",
                "author": "John Doe",
                "tags": ["finance", "quarterly"],
                "nested": {"key": "value"},
            },
            payload={"data": [1, 2, 3]},
            version=3,
            ts=datetime(2025, 10, 20, 12, 0, 0),
        )

        assert item.metadata["title"] == "Q4 Report"
        assert "finance" in item.metadata["tags"]
        assert item.metadata["nested"]["key"] == "value"


class TestPageDomainModel:
    """Test Page entity (specialized item projection)."""

    def test_valid_page_creation(self) -> None:
        """Test creating a valid page."""
        page = Page(
            id="page-123",
            path="/docs/guide",
            title="User Guide",
            lang="en",
            body_html="<p>Content</p>",
            version=1,
            ts=datetime.utcnow(),
        )

        assert page.id == "page-123"
        assert page.path == "/docs/guide"
        assert page.title == "User Guide"
        assert page.lang == "en"
        assert page.body_html == "<p>Content</p>"

    def test_page_path_must_start_with_slash(self) -> None:
        """Test domain invariant: page path must start with '/'."""
        with pytest.raises(ValueError, match="Page path must start with '/'"):
            Page(
                id="page-1",
                path="invalid",
                title="Test",
                lang="en",
                body_html="<p>Test</p>",
                version=1,
                ts=datetime.utcnow(),
            )

    def test_page_language_code_length_validation(self) -> None:
        """Test domain rule: language code cannot be excessively long."""
        with pytest.raises(ValueError, match="Language code is too long"):
            Page(
                id="page-1",
                path="/test",
                title="Test",
                lang="this-is-way-too-long-language-code",
                body_html="<p>Test</p>",
                version=1,
                ts=datetime.utcnow(),
            )

    def test_page_optional_fields(self) -> None:
        """Test page with optional None values."""
        page = Page(
            id="page-minimal",
            path="/minimal",
            title=None,
            lang=None,
            body_html=None,
            version=1,
            ts=datetime.utcnow(),
        )

        assert page.title is None
        assert page.lang is None
        assert page.body_html is None

    def test_page_immutability(self) -> None:
        """Test that Page is immutable."""
        page = Page(
            id="page-1",
            path="/test",
            title="Test",
            lang="en",
            body_html="<p>Test</p>",
            version=1,
            ts=datetime.utcnow(),
        )

        with pytest.raises(AttributeError):
            page.title = "New Title"  # type: ignore

        with pytest.raises(AttributeError):
            page.path = "/new-path"  # type: ignore

    def test_page_valid_language_codes(self) -> None:
        """Test pages with valid ISO 639-1 language codes."""
        for lang_code in ["en", "fr", "de", "es", "ja", "zh"]:
            page = Page(
                id=f"page-{lang_code}",
                path=f"/{lang_code}/doc",
                title="Document",
                lang=lang_code,
                body_html="<p>Content</p>",
                version=1,
                ts=datetime.utcnow(),
            )
            assert page.lang == lang_code

    def test_page_html_content_preserved(self) -> None:
        """Test that HTML content is preserved as-is."""
        html_content = """
        <article>
            <h1>Title</h1>
            <p>Paragraph with <strong>bold</strong> text.</p>
            <ul><li>Item 1</li><li>Item 2</li></ul>
        </article>
        """
        page = Page(
            id="page-html",
            path="/article",
            title="Article",
            lang="en",
            body_html=html_content,
            version=1,
            ts=datetime.utcnow(),
        )

        assert page.body_html == html_content


class TestItemFilterValueObject:
    """Test ItemFilter value object behavior."""

    def test_default_filter_creation(self) -> None:
        """Test creating filter with default values."""
        filter_obj = ItemFilter()

        assert filter_obj.kind is None
        assert filter_obj.path_prefix is None
        assert filter_obj.limit == 200

    def test_filter_with_kind(self) -> None:
        """Test filter specifying kind."""
        filter_obj = ItemFilter(kind="document")

        assert filter_obj.kind == "document"

    def test_filter_with_path_prefix(self) -> None:
        """Test filter with path prefix."""
        filter_obj = ItemFilter(path_prefix="/docs")

        assert filter_obj.path_prefix == "/docs"

    def test_filter_with_custom_limit(self) -> None:
        """Test filter with custom limit."""
        filter_obj = ItemFilter(limit=50)

        assert filter_obj.limit == 50

    def test_filter_limit_minimum_validation(self) -> None:
        """Test domain rule: limit must be >= 1."""
        with pytest.raises(ValueError, match="Limit must be between 1 and 1000"):
            ItemFilter(limit=0)

    def test_filter_limit_below_minimum(self) -> None:
        """Test negative limit is rejected."""
        with pytest.raises(ValueError, match="Limit must be between 1 and 1000"):
            ItemFilter(limit=-10)

    def test_filter_limit_maximum_validation(self) -> None:
        """Test domain rule: limit cannot exceed 1000."""
        with pytest.raises(ValueError, match="Limit must be between 1 and 1000"):
            ItemFilter(limit=1001)

    def test_filter_limit_exactly_at_boundaries(self) -> None:
        """Test limits at exact boundary values."""
        # Minimum boundary
        filter_min = ItemFilter(limit=1)
        assert filter_min.limit == 1

        # Maximum boundary
        filter_max = ItemFilter(limit=1000)
        assert filter_max.limit == 1000

    def test_filter_immutability(self) -> None:
        """Test that ItemFilter is immutable."""
        filter_obj = ItemFilter(kind="document", limit=100)

        with pytest.raises(AttributeError):
            filter_obj.limit = 200  # type: ignore

        with pytest.raises(AttributeError):
            filter_obj.kind = "page"  # type: ignore

    def test_filter_complete_specification(self) -> None:
        """Test filter with all fields specified."""
        filter_obj = ItemFilter(
            kind="report",
            path_prefix="/analytics",
            limit=150,
        )

        assert filter_obj.kind == "report"
        assert filter_obj.path_prefix == "/analytics"
        assert filter_obj.limit == 150


class TestPageFilterValueObject:
    """Test PageFilter value object behavior."""

    def test_default_page_filter(self) -> None:
        """Test default page filter values."""
        filter_obj = PageFilter()

        assert filter_obj.path_prefix is None
        assert filter_obj.lang is None
        assert filter_obj.limit == 200

    def test_page_filter_with_language(self) -> None:
        """Test page filter with language specification."""
        filter_obj = PageFilter(lang="fr")

        assert filter_obj.lang == "fr"

    def test_page_filter_with_path_prefix(self) -> None:
        """Test page filter with path prefix."""
        filter_obj = PageFilter(path_prefix="/docs/api")

        assert filter_obj.path_prefix == "/docs/api"

    def test_page_filter_limit_validation(self) -> None:
        """Test page filter limit validation."""
        with pytest.raises(ValueError, match="Limit must be between 1 and 1000"):
            PageFilter(limit=0)

        with pytest.raises(ValueError, match="Limit must be between 1 and 1000"):
            PageFilter(limit=2000)

    def test_page_filter_immutability(self) -> None:
        """Test that PageFilter is immutable."""
        filter_obj = PageFilter(lang="en", limit=100)

        with pytest.raises(AttributeError):
            filter_obj.lang = "fr"  # type: ignore

    def test_page_filter_complete_specification(self) -> None:
        """Test page filter with all fields."""
        filter_obj = PageFilter(
            path_prefix="/help",
            lang="de",
            limit=75,
        )

        assert filter_obj.path_prefix == "/help"
        assert filter_obj.lang == "de"
        assert filter_obj.limit == 75


class TestDomainModelTypeHints:
    """Test type safety and type hints compliance."""

    def test_item_type_hints(self) -> None:
        """Verify Item has proper type hints for mypy."""
        item = Item(
            id="test",
            parent_id="parent",
            path="/test",
            kind="doc",
            metadata={"key": "value"},
            payload={"data": 123},
            version=1,
            ts=datetime.utcnow(),
        )

        # Type checker should validate these
        id_value: str = item.id
        parent: str | None = item.parent_id
        version_num: int = item.version

        assert isinstance(id_value, str)
        assert parent is not None
        assert isinstance(version_num, int)

    def test_page_type_hints(self) -> None:
        """Verify Page has proper type hints."""
        page = Page(
            id="page-1",
            path="/test",
            title="Test",
            lang="en",
            body_html="<p>Test</p>",
            version=1,
            ts=datetime.utcnow(),
        )

        title: str | None = page.title
        lang: str | None = page.lang
        html: str | None = page.body_html

        assert title is not None
        assert lang is not None
        assert html is not None


class TestDomainModelEquality:
    """Test value equality behavior of domain models."""

    def test_item_equality(self) -> None:
        """Test that items with same values are equal."""
        ts = datetime(2025, 1, 15, 10, 0, 0)

        item1 = Item(
            id="item-1",
            parent_id=None,
            path="/test",
            kind="doc",
            metadata={"title": "Test"},
            payload={},
            version=1,
            ts=ts,
        )

        item2 = Item(
            id="item-1",
            parent_id=None,
            path="/test",
            kind="doc",
            metadata={"title": "Test"},
            payload={},
            version=1,
            ts=ts,
        )

        assert item1 == item2

    def test_item_inequality(self) -> None:
        """Test that items with different values are not equal."""
        ts = datetime.utcnow()

        item1 = Item(
            id="item-1",
            parent_id=None,
            path="/test",
            kind="doc",
            metadata={},
            payload={},
            version=1,
            ts=ts,
        )

        item2 = Item(
            id="item-2",
            parent_id=None,
            path="/test",
            kind="doc",
            metadata={},
            payload={},
            version=1,
            ts=ts,
        )

        assert item1 != item2

    def test_filter_equality(self) -> None:
        """Test filter value object equality."""
        filter1 = ItemFilter(kind="doc", limit=100)
        filter2 = ItemFilter(kind="doc", limit=100)

        assert filter1 == filter2

        filter3 = ItemFilter(kind="page", limit=100)
        assert filter1 != filter3
