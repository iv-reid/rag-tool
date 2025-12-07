# RAG Service - Clean Architecture Implementation

A production-ready Retrieval-Augmented Generation (RAG) service built with Clean Architecture principles, following Hexagonal Architecture and SOLID principles.

## Architecture Overview

```
rag/
├── domain/              # Pure business logic (NO I/O)
│   ├── models.py       # Value objects and entities
│   └── errors.py       # Domain exceptions
├── ports/               # Abstract interfaces (Dependency Inversion)
│   ├── repository.py   # Data access port
│   ├── vector_store.py # Vector search port
│   ├── llm_client.py   # LLM generation port
│   └── embedder.py     # Embedding port
├── adapters/            # Concrete implementations
│   ├── materialize_repository.py
│   ├── qdrant_vector_store.py
│   ├── ollama_client.py
│   ├── sentence_transformer_embedder.py
│   └── resilience.py   # Circuit breaker, retry logic
├── services/            # Application logic
│   ├── retrieval_service.py    # Document retrieval + ACL
│   ├── generation_service.py   # Prompt composition + LLM
│   └── rag_orchestrator.py     # Facade coordinating pipeline
├── app.py              # FastAPI entry point
├── config.py           # Environment configuration
└── tests/              # Comprehensive test suite
    ├── unit/
    └── integration/
```

## Design Principles Applied

### SOLID Principles

1. **Single Responsibility (SRP)**
   - Each service has one clear purpose
   - `RetrievalService`: Document retrieval and filtering
   - `GenerationService`: Prompt composition and LLM interaction
   - `RAGOrchestrator`: Pipeline coordination

2. **Open/Closed (OCP)**
   - Services are open for extension via new adapters
   - Closed for modification via stable interfaces

3. **Liskov Substitution (LSP)**
   - Swap adapters (Qdrant → pgvector, Ollama → OpenAI) without changing services

4. **Interface Segregation (ISP)**
   - Focused port interfaces with minimal methods
   - Clients depend only on what they need

5. **Dependency Inversion (DIP)**
   - Services depend on abstract ports, not concrete adapters
   - Adapters implement port interfaces

### Architectural Patterns

- **Hexagonal Architecture**: Core logic isolated from external concerns
- **CQRS**: Read models (Materialize views) separated from write models
- **Facade Pattern**: `RAGOrchestrator` provides simple interface to complex subsystems
- **Repository Pattern**: Abstract data access via `ItemRepository` port
- **Strategy Pattern**: Pluggable adapters for different implementations

### Reliability Patterns

- **Retry with Exponential Backoff**: Automatic retry for transient failures
- **Circuit Breaker**: Prevents cascading failures to LLM service
- **Bulkhead**: Concurrency limiting with semaphore (max 5 concurrent LLM calls)
- **Timeout**: All external calls have configurable timeouts

## API Endpoints

### GET /health
Health check endpoint.

**Response:**
```json
{
  "ok": true
}
```

### POST /ask
Ask a question using RAG.

**Request:**
```json
{
  "qtext": "What is the purpose of this system?",
  "kind": "page",        // Optional: filter by item kind
  "lang": "en",          // Optional: filter by language
  "k": 8                 // Optional: number of results (default: 8)
}
```

**Response:**
```json
{
  "answer": "This system is designed for... [item1:0]",
  "sources": [
    {
      "id": "item1:0",
      "item_id": "item1",
      "chunk_id": 0,
      "path": "/content/page",
      "title": "Introduction",
      "lang": "en"
    }
  ]
}
```

## RAG Pipeline

1. **Query Embedding**: Convert query text to vector using sentence-transformers
2. **ACL Filtering**: Retrieve accessible item IDs from Materialize
3. **Vector Search**: Query Qdrant with filters (kind, lang) and ACL post-filtering
4. **Reranking**: Sort results by relevance score (optional)
5. **Prompt Composition**: Build context with citations
6. **LLM Generation**: Call Ollama with retry and circuit breaker
7. **Response Formatting**: Return answer with source citations

## Configuration

All configuration via environment variables (12-factor app):

```bash
# Required
DATABASE_URL=postgresql://materialize@materialize:6875/materialize

# Optional (with defaults)
QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=item_chunks
OLLAMA_URL=http://ollama:11434
LLM=llama3.1
EMB_MODEL=sentence-transformers/all-MiniLM-L6-v2
TOPK=8
USE_RERANK=true
MAX_CONCURRENT_LLM=5
```

## Development

### Install Dependencies
```bash
pip install -r requirements.txt
```

### Run Tests
```bash
# Unit tests
pytest tests/unit/

# With coverage
pytest --cov=rag --cov-report=html

# All tests
pytest
```

### Type Checking
```bash
# Strict checking for domain and services
mypy rag/domain rag/services

# Check all
mypy rag/
```

### Code Quality
```bash
# Format code
black rag/
isort rag/

# Lint
ruff check rag/

# Security scan
bandit -r rag/
pip-audit
```

### Run Locally
```bash
# Set environment variables
export DATABASE_URL=postgresql://materialize@localhost:6875/materialize
export QDRANT_URL=http://localhost:6333
export OLLAMA_URL=http://localhost:11434

# Run server
uvicorn app:app --host 0.0.0.0 --port 9000 --reload
```

## Docker Build

```bash
docker build -t rag-service:latest .
docker run -p 9000:9000 \
  -e DATABASE_URL=... \
  -e QDRANT_URL=... \
  -e OLLAMA_URL=... \
  rag-service:latest
```

## Testing Strategy

- **Domain Layer**: Pure unit tests with no mocks (85%+ coverage required)
- **Service Layer**: Unit tests with mocked adapters
- **Adapter Layer**: Integration tests with real external services
- **API Layer**: Contract tests using FastAPI TestClient
- **Property-Based Testing**: Hypothesis for edge cases

## Type Safety

- **Strict mypy** configured for domain and service layers
- Zero tolerance for `Any` types in domain layer
- All functions have type annotations
- Protocol-based interfaces (structural typing)

## Key Design Decisions

1. **Dataclasses over Pydantic in Domain**: Keep domain layer pure, use Pydantic only at API boundary
2. **Async Throughout**: All I/O operations are async for better concurrency
3. **Immutable Value Objects**: Domain models are frozen dataclasses
4. **Explicit Error Handling**: Domain errors mapped to HTTP status codes
5. **ACL at Repository**: Security filtering at data access layer
6. **Citations in Prompts**: Context includes `[item:chunk]` markers for provenance
7. **Concurrency Limiting**: Semaphore prevents LLM service overload

## Monitoring & Observability

The service includes structured logging with:
- Request/response logging
- Performance metrics (latency tracking)
- Error tracking with stack traces
- Correlation IDs (future: X-Request-ID middleware)

Ready for integration with:
- OpenTelemetry for distributed tracing
- Prometheus for metrics
- ELK/Loki for log aggregation

## Future Enhancements

- [ ] Add caching layer for repeated queries
- [ ] Implement streaming responses for long-running LLM calls
- [ ] Add query expansion and reformulation
- [ ] Support multiple embedding models
- [ ] Add semantic caching with vector similarity
- [ ] Implement rate limiting per user/tenant
- [ ] Add A/B testing framework for prompt variants
- [ ] Support hybrid search (vector + keyword)

## License

MIT
