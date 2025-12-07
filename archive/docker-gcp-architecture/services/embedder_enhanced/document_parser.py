"""
Document Parser for Agency OS Embedder

Supports parsing PDF, DOCX, and Markdown files for text extraction.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional
import re

import structlog


logger = structlog.get_logger(__name__)


class DocumentType(str, Enum):
    """Supported document types."""

    PDF = "pdf"
    DOCX = "docx"
    MARKDOWN = "md"
    TEXT = "txt"
    UNKNOWN = "unknown"


@dataclass
class ParsedDocument:
    """Parsed document with extracted text and metadata."""

    text: str
    doc_type: DocumentType
    page_count: Optional[int] = None
    word_count: Optional[int] = None
    metadata: dict = None

    def __post_init__(self):
        """Calculate word count and initialize metadata."""
        if self.word_count is None:
            self.word_count = len(self.text.split())
        if self.metadata is None:
            self.metadata = {}


class DocumentParser(ABC):
    """Abstract base parser for documents."""

    @abstractmethod
    def can_parse(self, file_path: str) -> bool:
        """Check if this parser can handle the given file."""
        pass

    @abstractmethod
    def parse(self, file_path: str) -> ParsedDocument:
        """Parse the document and extract text."""
        pass


class PDFParser(DocumentParser):
    """Parser for PDF documents using PyPDF2."""

    def can_parse(self, file_path: str) -> bool:
        """Check if file is a PDF."""
        return file_path.lower().endswith(".pdf")

    def parse(self, file_path: str) -> ParsedDocument:
        """
        Extract text from PDF.

        Uses PyPDF2 for text extraction. For production, consider:
        - pdfplumber for better table extraction
        - OCR with pytesseract for scanned PDFs
        """
        try:
            import PyPDF2
        except ImportError:
            logger.error("pypdf2_not_installed", file_path=file_path)
            raise ImportError(
                "PyPDF2 is required for PDF parsing. "
                "Install with: pip install PyPDF2"
            )

        try:
            with open(file_path, "rb") as file:
                pdf_reader = PyPDF2.PdfReader(file)
                page_count = len(pdf_reader.pages)

                text_parts = []
                for page_num in range(page_count):
                    page = pdf_reader.pages[page_num]
                    page_text = page.extract_text()
                    if page_text:
                        text_parts.append(page_text)

                full_text = "\n\n".join(text_parts)

                # Extract metadata
                metadata = {}
                if pdf_reader.metadata:
                    metadata = {
                        "title": pdf_reader.metadata.get("/Title"),
                        "author": pdf_reader.metadata.get("/Author"),
                        "subject": pdf_reader.metadata.get("/Subject"),
                        "creator": pdf_reader.metadata.get("/Creator"),
                    }
                    # Filter out None values
                    metadata = {k: v for k, v in metadata.items() if v is not None}

                logger.info(
                    "pdf_parsed",
                    file_path=file_path,
                    page_count=page_count,
                    text_length=len(full_text),
                )

                return ParsedDocument(
                    text=full_text,
                    doc_type=DocumentType.PDF,
                    page_count=page_count,
                    metadata=metadata,
                )

        except Exception as e:
            logger.error("pdf_parse_failed", file_path=file_path, error=str(e))
            raise


class DOCXParser(DocumentParser):
    """Parser for DOCX documents using python-docx."""

    def can_parse(self, file_path: str) -> bool:
        """Check if file is a DOCX."""
        return file_path.lower().endswith(".docx")

    def parse(self, file_path: str) -> ParsedDocument:
        """
        Extract text from DOCX.

        Uses python-docx for text extraction.
        """
        try:
            from docx import Document
        except ImportError:
            logger.error("python_docx_not_installed", file_path=file_path)
            raise ImportError(
                "python-docx is required for DOCX parsing. "
                "Install with: pip install python-docx"
            )

        try:
            doc = Document(file_path)

            # Extract all paragraphs
            paragraphs = [p.text for p in doc.paragraphs if p.text.strip()]
            full_text = "\n\n".join(paragraphs)

            # Extract metadata from core properties
            metadata = {}
            if doc.core_properties:
                metadata = {
                    "title": doc.core_properties.title,
                    "author": doc.core_properties.author,
                    "subject": doc.core_properties.subject,
                    "keywords": doc.core_properties.keywords,
                    "created": str(doc.core_properties.created) if doc.core_properties.created else None,
                    "modified": str(doc.core_properties.modified) if doc.core_properties.modified else None,
                }
                # Filter out None values
                metadata = {k: v for k, v in metadata.items() if v is not None}

            logger.info(
                "docx_parsed",
                file_path=file_path,
                paragraph_count=len(paragraphs),
                text_length=len(full_text),
            )

            return ParsedDocument(
                text=full_text,
                doc_type=DocumentType.DOCX,
                metadata=metadata,
            )

        except Exception as e:
            logger.error("docx_parse_failed", file_path=file_path, error=str(e))
            raise


class MarkdownParser(DocumentParser):
    """Parser for Markdown documents."""

    def can_parse(self, file_path: str) -> bool:
        """Check if file is Markdown."""
        return file_path.lower().endswith((".md", ".markdown"))

    def parse(self, file_path: str) -> ParsedDocument:
        """
        Extract text from Markdown.

        Removes markdown formatting for cleaner text extraction.
        """
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                markdown_text = file.read()

            # Remove markdown syntax for cleaner embedding
            text = self._strip_markdown(markdown_text)

            # Extract metadata from frontmatter if present
            metadata = self._extract_frontmatter(markdown_text)

            logger.info(
                "markdown_parsed",
                file_path=file_path,
                text_length=len(text),
            )

            return ParsedDocument(
                text=text,
                doc_type=DocumentType.MARKDOWN,
                metadata=metadata,
            )

        except Exception as e:
            logger.error("markdown_parse_failed", file_path=file_path, error=str(e))
            raise

    def _strip_markdown(self, text: str) -> str:
        """
        Strip markdown formatting for cleaner text.

        Removes:
        - Headers (#, ##, ###)
        - Bold (**text** or __text__)
        - Italic (*text* or _text_)
        - Links ([text](url))
        - Images (![alt](url))
        - Code blocks (```code```)
        - Inline code (`code`)
        """
        # Remove frontmatter
        text = re.sub(r"^---\n.*?\n---\n", "", text, flags=re.DOTALL)

        # Remove code blocks
        text = re.sub(r"```[\s\S]*?```", "", text)

        # Remove inline code
        text = re.sub(r"`([^`]+)`", r"\1", text)

        # Remove headers (keep text, remove #)
        text = re.sub(r"^#{1,6}\s+", "", text, flags=re.MULTILINE)

        # Remove bold/italic
        text = re.sub(r"\*\*([^\*]+)\*\*", r"\1", text)
        text = re.sub(r"__([^_]+)__", r"\1", text)
        text = re.sub(r"\*([^\*]+)\*", r"\1", text)
        text = re.sub(r"_([^_]+)_", r"\1", text)

        # Remove links (keep text)
        text = re.sub(r"\[([^\]]+)\]\([^\)]+\)", r"\1", text)

        # Remove images
        text = re.sub(r"!\[([^\]]*)\]\([^\)]+\)", "", text)

        # Remove horizontal rules
        text = re.sub(r"^[-*_]{3,}\s*$", "", text, flags=re.MULTILINE)

        # Clean up multiple blank lines
        text = re.sub(r"\n{3,}", "\n\n", text)

        return text.strip()

    def _extract_frontmatter(self, text: str) -> dict:
        """Extract YAML frontmatter metadata from markdown."""
        import re

        match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
        if not match:
            return {}

        frontmatter = match.group(1)
        metadata = {}

        # Simple key-value parsing (not full YAML)
        for line in frontmatter.split("\n"):
            if ":" in line:
                key, value = line.split(":", 1)
                metadata[key.strip()] = value.strip()

        return metadata


class TextParser(DocumentParser):
    """Parser for plain text documents."""

    def can_parse(self, file_path: str) -> bool:
        """Check if file is plain text."""
        return file_path.lower().endswith(".txt")

    def parse(self, file_path: str) -> ParsedDocument:
        """Extract text from plain text file."""
        try:
            with open(file_path, "r", encoding="utf-8") as file:
                text = file.read()

            logger.info(
                "text_parsed",
                file_path=file_path,
                text_length=len(text),
            )

            return ParsedDocument(
                text=text,
                doc_type=DocumentType.TEXT,
            )

        except Exception as e:
            logger.error("text_parse_failed", file_path=file_path, error=str(e))
            raise


class DocumentParserFactory:
    """Factory for creating appropriate document parsers."""

    def __init__(self):
        self.parsers = [
            PDFParser(),
            DOCXParser(),
            MarkdownParser(),
            TextParser(),
        ]

    def get_parser(self, file_path: str) -> Optional[DocumentParser]:
        """Get appropriate parser for the given file."""
        for parser in self.parsers:
            if parser.can_parse(file_path):
                return parser
        return None

    def parse(self, file_path: str) -> ParsedDocument:
        """
        Parse document using appropriate parser.

        Args:
            file_path: Path to the document file

        Returns:
            ParsedDocument with extracted text

        Raises:
            ValueError: If no parser can handle the file type
            Exception: If parsing fails
        """
        parser = self.get_parser(file_path)
        if not parser:
            file_type = Path(file_path).suffix
            logger.error("unsupported_file_type", file_path=file_path, file_type=file_type)
            raise ValueError(f"Unsupported file type: {file_type}")

        return parser.parse(file_path)

    def get_document_type(self, file_path: str) -> DocumentType:
        """Determine document type from file extension."""
        parser = self.get_parser(file_path)
        if not parser:
            return DocumentType.UNKNOWN

        if isinstance(parser, PDFParser):
            return DocumentType.PDF
        elif isinstance(parser, DOCXParser):
            return DocumentType.DOCX
        elif isinstance(parser, MarkdownParser):
            return DocumentType.MARKDOWN
        elif isinstance(parser, TextParser):
            return DocumentType.TEXT
        else:
            return DocumentType.UNKNOWN
