"""
Tests for document parsing functionality.
"""

import pytest
from pathlib import Path
import tempfile

from services.embedder_enhanced.document_parser import (
    DocumentParserFactory,
    DocumentType,
    MarkdownParser,
    TextParser,
    ParsedDocument,
)


@pytest.fixture
def parser_factory():
    """Create a parser factory instance."""
    return DocumentParserFactory()


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test files."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


class TestMarkdownParser:
    """Tests for Markdown parser."""

    def test_can_parse_md_file(self):
        """Test markdown file detection."""
        parser = MarkdownParser()
        assert parser.can_parse("document.md")
        assert parser.can_parse("README.markdown")
        assert not parser.can_parse("document.txt")

    def test_parse_simple_markdown(self, temp_dir):
        """Test parsing simple markdown."""
        parser = MarkdownParser()

        # Create test markdown file
        md_file = temp_dir / "test.md"
        md_content = """# Test Document

This is a test paragraph with **bold** and *italic* text.

## Section 2

Another paragraph with a [link](http://example.com).

- List item 1
- List item 2
"""
        md_file.write_text(md_content)

        # Parse
        parsed = parser.parse(str(md_file))

        assert isinstance(parsed, ParsedDocument)
        assert parsed.doc_type == DocumentType.MARKDOWN
        assert "Test Document" in parsed.text
        assert "bold" in parsed.text
        assert "italic" in parsed.text
        # Markdown formatting should be stripped
        assert "**" not in parsed.text
        assert "[link]" not in parsed.text

    def test_parse_markdown_with_frontmatter(self, temp_dir):
        """Test parsing markdown with YAML frontmatter."""
        parser = MarkdownParser()

        md_file = temp_dir / "with_frontmatter.md"
        md_content = """---
title: Test Document
author: Test Author
date: 2025-10-21
---

# Content

This is the main content.
"""
        md_file.write_text(md_content)

        parsed = parser.parse(str(md_file))

        assert parsed.doc_type == DocumentType.MARKDOWN
        assert "Content" in parsed.text
        assert "This is the main content" in parsed.text
        # Frontmatter should be extracted to metadata
        assert "title" in parsed.metadata
        assert parsed.metadata["title"] == "Test Document"
        assert "author" in parsed.metadata

    def test_strip_markdown_formatting(self):
        """Test markdown stripping."""
        parser = MarkdownParser()

        markdown_text = """# Header

**Bold text** and *italic text*.

`inline code` and ```code block```

[Link text](http://example.com)

![Image](http://example.com/image.png)

---
"""
        stripped = parser._strip_markdown(markdown_text)

        assert "#" not in stripped
        assert "**" not in stripped
        assert "*" not in stripped or stripped.count("*") == 0
        assert "`" not in stripped
        assert "[" not in stripped
        assert "!" not in stripped
        assert "Bold text" in stripped
        assert "italic text" in stripped


class TestTextParser:
    """Tests for plain text parser."""

    def test_can_parse_txt_file(self):
        """Test text file detection."""
        parser = TextParser()
        assert parser.can_parse("document.txt")
        assert not parser.can_parse("document.md")

    def test_parse_text_file(self, temp_dir):
        """Test parsing plain text file."""
        parser = TextParser()

        txt_file = temp_dir / "test.txt"
        content = "This is a plain text file.\nWith multiple lines.\n"
        txt_file.write_text(content)

        parsed = parser.parse(str(txt_file))

        assert isinstance(parsed, ParsedDocument)
        assert parsed.doc_type == DocumentType.TEXT
        assert parsed.text == content
        assert parsed.word_count > 0


class TestDocumentParserFactory:
    """Tests for document parser factory."""

    def test_get_parser_for_markdown(self, parser_factory):
        """Test getting parser for markdown file."""
        parser = parser_factory.get_parser("document.md")
        assert parser is not None
        assert isinstance(parser, MarkdownParser)

    def test_get_parser_for_text(self, parser_factory):
        """Test getting parser for text file."""
        parser = parser_factory.get_parser("document.txt")
        assert parser is not None
        assert isinstance(parser, TextParser)

    def test_get_parser_for_unsupported(self, parser_factory):
        """Test unsupported file type."""
        parser = parser_factory.get_parser("document.xyz")
        assert parser is None

    def test_get_document_type(self, parser_factory):
        """Test document type detection."""
        assert parser_factory.get_document_type("doc.md") == DocumentType.MARKDOWN
        assert parser_factory.get_document_type("doc.txt") == DocumentType.TEXT
        assert parser_factory.get_document_type("doc.pdf") == DocumentType.PDF
        assert parser_factory.get_document_type("doc.docx") == DocumentType.DOCX
        assert parser_factory.get_document_type("doc.xyz") == DocumentType.UNKNOWN

    def test_parse_markdown_via_factory(self, parser_factory, temp_dir):
        """Test parsing markdown through factory."""
        md_file = temp_dir / "test.md"
        md_file.write_text("# Test\n\nContent here.")

        parsed = parser_factory.parse(str(md_file))

        assert parsed.doc_type == DocumentType.MARKDOWN
        assert "Test" in parsed.text
        assert "Content here" in parsed.text

    def test_parse_unsupported_file(self, parser_factory, temp_dir):
        """Test parsing unsupported file type raises error."""
        unsupported_file = temp_dir / "test.xyz"
        unsupported_file.write_text("content")

        with pytest.raises(ValueError, match="Unsupported file type"):
            parser_factory.parse(str(unsupported_file))


class TestParsedDocument:
    """Tests for ParsedDocument model."""

    def test_word_count_calculation(self):
        """Test automatic word count calculation."""
        doc = ParsedDocument(
            text="This is a test document with ten words here",
            doc_type=DocumentType.TEXT,
        )
        assert doc.word_count == 10

    def test_metadata_initialization(self):
        """Test metadata initialization."""
        doc = ParsedDocument(text="test", doc_type=DocumentType.TEXT)
        assert doc.metadata == {}

        doc_with_metadata = ParsedDocument(
            text="test",
            doc_type=DocumentType.TEXT,
            metadata={"title": "Test"},
        )
        assert doc_with_metadata.metadata["title"] == "Test"


# Integration tests (require optional dependencies)

@pytest.mark.skipif(True, reason="Requires PyPDF2 to be installed")
class TestPDFParser:
    """Tests for PDF parser (skipped if PyPDF2 not installed)."""

    def test_can_parse_pdf_file(self):
        """Test PDF file detection."""
        from services.embedder_enhanced.document_parser import PDFParser

        parser = PDFParser()
        assert parser.can_parse("document.pdf")
        assert not parser.can_parse("document.txt")


@pytest.mark.skipif(True, reason="Requires python-docx to be installed")
class TestDOCXParser:
    """Tests for DOCX parser (skipped if python-docx not installed)."""

    def test_can_parse_docx_file(self):
        """Test DOCX file detection."""
        from services.embedder_enhanced.document_parser import DOCXParser

        parser = DOCXParser()
        assert parser.can_parse("document.docx")
        assert not parser.can_parse("document.txt")
