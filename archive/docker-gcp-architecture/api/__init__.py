"""
Stream Lakehouse RAG API Service.

Clean Architecture implementation following Hexagonal pattern:
- domain/: Pure business logic (no I/O)
- ports/: Abstract interfaces (protocols)
- adapters/: Concrete implementations (database, external services)
- handlers/: HTTP request handlers (FastAPI routes)
"""

__version__ = "1.0.0"
