"""
Embedder Service - Vector embedding pipeline with Clean Architecture.

This service consumes item events from Kafka, extracts and chunks text,
generates embeddings using sentence-transformers, and stores vectors in Qdrant.

Architecture:
- Domain: Pure business logic (chunking, text extraction)
- Ports: Abstract interfaces for external dependencies
- Adapters: Concrete implementations (Kafka, Qdrant, Sentence-Transformers)
- Use Cases: Application orchestration with retry logic
- Infrastructure: Configuration and initialization
"""

__version__ = "0.1.0"
