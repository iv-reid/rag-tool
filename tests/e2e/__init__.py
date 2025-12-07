"""
End-to-End Test Suite for Stream Lakehouse RAG System.

This module contains comprehensive E2E tests covering:
- Full RAG pipeline (ingestion -> embedding -> retrieval -> generation)
- Saga workflows (contract signing, deliverable approval)
- Multi-service integration (API, RAG, Embedder)
- Authentication and authorization flows
- Event bus communication across services
"""

__all__ = [
    "test_rag_pipeline_complete",
    "test_saga_workflows",
    "test_api_integration",
    "test_multi_service",
]
