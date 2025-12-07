"""
Tests for artifact downloader functionality.
"""

import pytest
from pathlib import Path
import tempfile
from unittest.mock import AsyncMock, MagicMock, patch
import aiohttp

from services.embedder_enhanced.artifact_downloader import ArtifactDownloader


@pytest.fixture
def downloader():
    """Create an artifact downloader instance."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield ArtifactDownloader(download_dir=tmpdir, max_file_size_mb=10, timeout_seconds=30)


@pytest.fixture
def test_file():
    """Create a temporary test file."""
    with tempfile.NamedTemporaryFile(mode="w", delete=False, suffix=".txt") as f:
        f.write("Test content for artifact downloader")
        f.flush()
        yield Path(f.name)
    Path(f.name).unlink(missing_ok=True)


class TestArtifactDownloader:
    """Tests for ArtifactDownloader."""

    def test_initialization(self, downloader):
        """Test downloader initialization."""
        assert downloader.download_dir.exists()
        assert downloader.max_file_size_bytes == 10 * 1024 * 1024
        assert downloader.timeout.total == 30

    def test_handle_local_file(self, downloader, test_file):
        """Test handling local file:// URIs."""
        file_uri = f"file://{test_file}"
        result = downloader._handle_local_file(file_uri)

        assert result is not None
        assert result.exists()
        assert result == test_file

    def test_handle_local_file_not_found(self, downloader):
        """Test handling non-existent local file."""
        result = downloader._handle_local_file("file:///nonexistent/file.txt")
        assert result is None

    def test_handle_local_file_too_large(self, downloader):
        """Test handling file that exceeds size limit."""
        # Create a file larger than the limit
        with tempfile.NamedTemporaryFile(mode="wb", delete=False) as f:
            # Write 11 MB (larger than 10 MB limit)
            f.write(b"0" * (11 * 1024 * 1024))
            large_file = Path(f.name)

        try:
            result = downloader._handle_local_file(f"file://{large_file}")
            assert result is None  # Should reject file that's too large
        finally:
            large_file.unlink()

    @pytest.mark.asyncio
    async def test_download_from_url_success(self, downloader):
        """Test successful download from HTTP URL."""
        test_url = "http://example.com/test.txt"
        test_content = b"Test content from URL"

        # Mock aiohttp response
        mock_response = AsyncMock()
        mock_response.status = 200
        mock_response.headers = {"Content-Length": str(len(test_content))}
        mock_response.content.iter_chunked = AsyncMock(return_value=[test_content])
        mock_response.raise_for_status = MagicMock()

        with patch("aiohttp.ClientSession") as mock_session:
            mock_session.return_value.__aenter__.return_value.get.return_value.__aenter__.return_value = (
                mock_response
            )

            result = await downloader._download_from_url(test_url)

            assert result is not None
            assert result.exists()
            assert result.name == "test.txt"
            # Clean up
            result.unlink()

    @pytest.mark.asyncio
    async def test_download_from_url_too_large(self, downloader):
        """Test download rejection for files exceeding size limit."""
        test_url = "http://example.com/large.txt"

        # Mock response with large Content-Length
        mock_response = AsyncMock()
        mock_response.headers = {"Content-Length": str(100 * 1024 * 1024)}  # 100 MB
        mock_response.raise_for_status = MagicMock()

        with patch("aiohttp.ClientSession") as mock_session:
            mock_session.return_value.__aenter__.return_value.get.return_value.__aenter__.return_value = (
                mock_response
            )

            result = await downloader._download_from_url(test_url)
            assert result is None  # Should reject large file

    @pytest.mark.asyncio
    async def test_download_from_url_http_error(self, downloader):
        """Test handling of HTTP errors."""
        test_url = "http://example.com/notfound.txt"

        # Mock 404 response
        mock_response = AsyncMock()
        mock_response.raise_for_status.side_effect = aiohttp.ClientResponseError(
            request_info=MagicMock(), history=()
        )

        with patch("aiohttp.ClientSession") as mock_session:
            mock_session.return_value.__aenter__.return_value.get.return_value.__aenter__.return_value = (
                mock_response
            )

            result = await downloader._download_from_url(test_url)
            assert result is None

    @pytest.mark.asyncio
    async def test_download_unsupported_scheme(self, downloader):
        """Test error for unsupported URI scheme."""
        with pytest.raises(ValueError, match="Unsupported URI scheme"):
            await downloader.download("ftp://example.com/file.txt")

    @pytest.mark.asyncio
    async def test_cleanup(self, downloader, test_file):
        """Test file cleanup."""
        # Copy test file to download directory
        target = downloader.download_dir / "test_cleanup.txt"
        target.write_text(test_file.read_text())

        assert target.exists()
        await downloader.cleanup(target)
        assert not target.exists()

    @pytest.mark.asyncio
    async def test_cleanup_outside_download_dir(self, downloader, test_file):
        """Test cleanup only works for files in download directory."""
        # test_file is outside download_dir
        await downloader.cleanup(test_file)
        # File should still exist (not cleaned up)
        assert test_file.exists()

    @pytest.mark.asyncio
    async def test_download_and_parse_success(self, downloader, test_file):
        """Test combined download and parse operation."""
        from services.embedder_enhanced.document_parser import DocumentParserFactory

        parser_factory = DocumentParserFactory()

        # Create a markdown file to test parsing
        md_file = test_file.parent / "test.md"
        md_file.write_text("# Test\n\nContent here.")

        file_uri = f"file://{md_file}"

        result = await downloader.download_and_parse(file_uri, parser_factory)

        assert result is not None
        parsed_doc, local_path = result
        assert "Test" in parsed_doc.text
        assert "Content here" in parsed_doc.text
        assert local_path == md_file

        # Cleanup
        md_file.unlink()

    @pytest.mark.asyncio
    async def test_download_and_parse_failure(self, downloader):
        """Test download_and_parse handles failures gracefully."""
        from services.embedder_enhanced.document_parser import DocumentParserFactory

        parser_factory = DocumentParserFactory()

        # Non-existent file
        result = await downloader.download_and_parse(
            "file:///nonexistent/file.md", parser_factory
        )
        assert result is None


# S3 download tests (require aioboto3)

@pytest.mark.skipif(True, reason="Requires aioboto3 and AWS credentials")
@pytest.mark.asyncio
class TestS3Download:
    """Tests for S3 downloads (skipped if aioboto3 not available)."""

    async def test_download_from_s3_success(self, downloader):
        """Test successful S3 download."""
        s3_uri = "s3://test-bucket/test-file.txt"

        # Would need to mock aioboto3 session and S3 client
        # Skipped for now as it requires AWS setup
        pass
