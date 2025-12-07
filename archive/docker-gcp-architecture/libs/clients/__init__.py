"""
API Clients Library

Provides HTTP client wrappers for inter-service communication in Agency OS.
"""

from libs.clients.base import BaseClient, ClientConfig
from libs.clients.command_api import CommandAPIClient
from libs.clients.query_api import QueryAPIClient
from libs.clients.rag_api import RAGAPIClient

__all__ = [
    "BaseClient",
    "ClientConfig",
    "CommandAPIClient",
    "QueryAPIClient",
    "RAGAPIClient",
]

__version__ = "2.0.0"
