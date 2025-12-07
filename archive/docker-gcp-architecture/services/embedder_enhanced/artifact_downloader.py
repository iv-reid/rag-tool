"""
Artifact Downloader for Agency OS Embedder

Downloads artifacts from S3 or signed URLs for document processing.
"""

import aiohttp
import asyncio
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse
import tempfile
import structlog


logger = structlog.get_logger(__name__)


class ArtifactDownloader:
    """
    Downloads artifacts from various sources.

    Supports:
    - S3 URLs (s3://bucket/key)
    - Signed URLs (https://...)
    - Local file paths (file://...)
    """

    def __init__(
        self,
        download_dir: Optional[str] = None,
        max_file_size_mb: int = 50,
        timeout_seconds: int = 60,
    ):
        """
        Initialize artifact downloader.

        Args:
            download_dir: Directory to save downloaded files (default: temp dir)
            max_file_size_mb: Maximum file size to download in MB
            timeout_seconds: Download timeout in seconds
        """
        self.download_dir = Path(download_dir) if download_dir else Path(tempfile.gettempdir())
        self.download_dir.mkdir(parents=True, exist_ok=True)

        self.max_file_size_bytes = max_file_size_mb * 1024 * 1024
        self.timeout = aiohttp.ClientTimeout(total=timeout_seconds)

        logger.info(
            "artifact_downloader_initialized",
            download_dir=str(self.download_dir),
            max_file_size_mb=max_file_size_mb,
            timeout_seconds=timeout_seconds,
        )

    async def download(self, artifact_uri: str, filename: Optional[str] = None) -> Optional[Path]:
        """
        Download artifact from URI.

        Args:
            artifact_uri: URI to download from (s3://, https://, file://)
            filename: Optional filename to save as (default: generated from URI)

        Returns:
            Path to downloaded file, or None if download failed

        Raises:
            ValueError: If URI scheme is not supported
            Exception: If download fails
        """
        parsed = urlparse(artifact_uri)
        scheme = parsed.scheme.lower()

        logger.info("downloading_artifact", uri=artifact_uri, scheme=scheme)

        if scheme == "s3":
            return await self._download_from_s3(artifact_uri, filename)
        elif scheme in ("http", "https"):
            return await self._download_from_url(artifact_uri, filename)
        elif scheme == "file":
            return self._handle_local_file(artifact_uri)
        else:
            logger.error("unsupported_uri_scheme", uri=artifact_uri, scheme=scheme)
            raise ValueError(f"Unsupported URI scheme: {scheme}")

    async def _download_from_s3(self, s3_uri: str, filename: Optional[str] = None) -> Optional[Path]:
        """
        Download artifact from S3.

        Uses boto3 async for S3 downloads.
        """
        try:
            import aioboto3
        except ImportError:
            logger.error("aioboto3_not_installed")
            raise ImportError(
                "aioboto3 is required for S3 downloads. "
                "Install with: pip install aioboto3"
            )

        # Parse S3 URI: s3://bucket/key/path
        parsed = urlparse(s3_uri)
        bucket = parsed.netloc
        key = parsed.path.lstrip("/")

        if not filename:
            filename = Path(key).name

        local_path = self.download_dir / filename

        try:
            session = aioboto3.Session()
            async with session.client("s3") as s3_client:
                # Check file size
                response = await s3_client.head_object(Bucket=bucket, Key=key)
                file_size = response["ContentLength"]

                if file_size > self.max_file_size_bytes:
                    logger.warning(
                        "file_too_large",
                        s3_uri=s3_uri,
                        file_size_mb=file_size / (1024 * 1024),
                        max_size_mb=self.max_file_size_bytes / (1024 * 1024),
                    )
                    return None

                # Download file
                await s3_client.download_file(bucket, key, str(local_path))

                logger.info(
                    "s3_download_complete",
                    s3_uri=s3_uri,
                    local_path=str(local_path),
                    file_size_bytes=file_size,
                )

                return local_path

        except Exception as e:
            logger.error("s3_download_failed", s3_uri=s3_uri, error=str(e))
            raise

    async def _download_from_url(self, url: str, filename: Optional[str] = None) -> Optional[Path]:
        """
        Download artifact from HTTP/HTTPS URL.

        Supports signed URLs and direct downloads.
        """
        if not filename:
            # Extract filename from URL
            parsed = urlparse(url)
            filename = Path(parsed.path).name or "artifact"

        local_path = self.download_dir / filename

        try:
            async with aiohttp.ClientSession(timeout=self.timeout) as session:
                async with session.get(url) as response:
                    response.raise_for_status()

                    # Check file size
                    content_length = response.headers.get("Content-Length")
                    if content_length:
                        file_size = int(content_length)
                        if file_size > self.max_file_size_bytes:
                            logger.warning(
                                "file_too_large",
                                url=url,
                                file_size_mb=file_size / (1024 * 1024),
                                max_size_mb=self.max_file_size_bytes / (1024 * 1024),
                            )
                            return None

                    # Download file in chunks
                    with open(local_path, "wb") as file:
                        downloaded_bytes = 0
                        async for chunk in response.content.iter_chunked(8192):
                            downloaded_bytes += len(chunk)

                            # Check size during download
                            if downloaded_bytes > self.max_file_size_bytes:
                                logger.warning(
                                    "file_too_large_during_download",
                                    url=url,
                                    downloaded_mb=downloaded_bytes / (1024 * 1024),
                                )
                                local_path.unlink()  # Delete partial file
                                return None

                            file.write(chunk)

                    logger.info(
                        "url_download_complete",
                        url=url,
                        local_path=str(local_path),
                        file_size_bytes=downloaded_bytes,
                    )

                    return local_path

        except aiohttp.ClientError as e:
            logger.error("url_download_failed", url=url, error=str(e))
            return None
        except Exception as e:
            logger.error("url_download_error", url=url, error=str(e))
            raise

    def _handle_local_file(self, file_uri: str) -> Optional[Path]:
        """
        Handle local file:// URIs.

        Returns the local path if file exists.
        """
        # Remove file:// scheme
        local_path = Path(file_uri.replace("file://", ""))

        if not local_path.exists():
            logger.error("local_file_not_found", path=str(local_path))
            return None

        # Check file size
        file_size = local_path.stat().st_size
        if file_size > self.max_file_size_bytes:
            logger.warning(
                "local_file_too_large",
                path=str(local_path),
                file_size_mb=file_size / (1024 * 1024),
                max_size_mb=self.max_file_size_bytes / (1024 * 1024),
            )
            return None

        logger.info("local_file_found", path=str(local_path), file_size_bytes=file_size)
        return local_path

    async def cleanup(self, file_path: Path) -> None:
        """
        Clean up downloaded file.

        Args:
            file_path: Path to file to delete
        """
        try:
            if file_path.exists() and file_path.parent == self.download_dir:
                file_path.unlink()
                logger.debug("cleaned_up_file", path=str(file_path))
        except Exception as e:
            logger.warning("cleanup_failed", path=str(file_path), error=str(e))

    async def download_and_parse(self, artifact_uri: str, parser_factory) -> Optional[tuple]:
        """
        Download artifact and parse it in one operation.

        Args:
            artifact_uri: URI to download
            parser_factory: DocumentParserFactory instance

        Returns:
            Tuple of (ParsedDocument, local_path) or None if failed

        This is a convenience method that:
        1. Downloads the artifact
        2. Parses it using the appropriate parser
        3. Returns both the parsed document and local path (for cleanup)
        """
        local_path = None
        try:
            local_path = await self.download(artifact_uri)
            if not local_path:
                return None

            parsed_doc = parser_factory.parse(str(local_path))
            return (parsed_doc, local_path)

        except Exception as e:
            logger.error(
                "download_and_parse_failed",
                uri=artifact_uri,
                error=str(e),
            )
            if local_path:
                await self.cleanup(local_path)
            return None
