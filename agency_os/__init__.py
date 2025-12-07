"""
Agency OS CLI - A comprehensive command-line interface for Stream Lakehouse RAG.

This CLI wraps Makefile commands with a user-friendly interface, providing:
- Organized command groups
- Rich formatted output
- Error handling
- Interactive prompts
- Shell completion support
"""

__version__ = "2.0.0"
__author__ = "Stream Lakehouse RAG Team"

from agency_os.__main__ import cli

__all__ = ["cli"]
