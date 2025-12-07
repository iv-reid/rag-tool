"""Version information for Stream Lakehouse RAG."""

from pathlib import Path

__version__ = "2.0.0"
__version_info__ = (2, 0, 0)

# Release information
MAJOR_VERSION = 2
MINOR_VERSION = 0
PATCH_VERSION = 0
RELEASE_TYPE = "stable"  # stable, beta, alpha
BUILD_DATE = "2025-10-20"


def get_version() -> str:
    """Get the current version string."""
    return __version__


def get_version_info() -> tuple[int, int, int]:
    """Get version as tuple of (major, minor, patch)."""
    return __version_info__


def get_full_version() -> str:
    """Get full version string with release type."""
    if RELEASE_TYPE != "stable":
        return f"{__version__}-{RELEASE_TYPE}"
    return __version__


def read_version_file() -> str:
    """Read version from VERSION file."""
    version_file = Path(__file__).parent.parent / "VERSION"
    if version_file.exists():
        return version_file.read_text().strip()
    return __version__


# Ensure version consistency
assert read_version_file() == __version__, "Version mismatch between VERSION file and code"
