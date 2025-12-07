# RAG Service - Clean Architecture Design Document

## Executive Summary

This document describes the architecture and design decisions for the RAG (Retrieval-Augmented Generation) service built following Clean Architecture principles, Hexagonal Architecture patterns, and SOLID principles.

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         FastAPI Layer (app.py)                   │
│                    DTOs (Pydantic) - Boundary                    │
└─────────────────────┬───────────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Service Layer (Application Logic)            │
│  ┌──────────────────┐  ┌──────────────────┐  ┌───────────────┐ │
│  │ RAGOrchestrator  │  │ RetrievalService │  │ GenerationSvc │ │
│  │  (Facade)        │◄─┤  (CQRS Query)    │  │ (Composition) │ │
│  └──────────────────┘  └──────────────────┘  └───────────────┘ │
└─────────────────────┬───────────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Ports (Abstract Interfaces)                   │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────┐  ┌─────────┐ │
│  │ ItemRepository│ │ VectorStore  │  │LLMClient │  │Embedder │ │
│  │   (Protocol)  │ │  (Protocol)  │  │(Protocol)│  │(Protocol)│ │
│  └──────────────┘  └──────────────┘  └──────────┘  └─────────┘ │
└─────────────────────┬───────────────────────────────────────────┘
                      │ (Dependency Inversion Principle)
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                  Adapters (Concrete Implementations)             │
│  ┌─────────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │ Materialize     │  │ Qdrant       │  │ Ollama          │   │
│  │ Repository      │  │ VectorStore  │  │ Client          │   │
│  │ + Resilience    │  │ + Filtering  │  │ + CircuitBreaker│   │
│  └─────────────────┘  └──────────────┘  └──────────────────┘   │
└─────────────────────────────────────────────────────────────────┘
                      │
                      ▼
┌─────────────────────────────────────────────────────────────────┐
│                  Domain Layer (Pure Business Logic)              │
│  ┌──────────┐  ┌──────────┐  ┌──────┐  ┌──────────────┐        │
│  │  Query   │  │DocumentChk│ │Source│  │ RAGResponse  │        │
│  │(Value Obj)│ │(Value Obj)│ │(VO)  │  │ (Entity)     │        │
│  └──────────┘  └──────────┘  └──────┘  └──────────────┘        │
│                                                                  │
│  ┌────────────────────────────────────────────────────┐         │
│  │ Domain Errors (ValidationError, RetrievalError...) │         │
│  └────────────────────────────────────────────────────┘         │
└─────────────────────────────────────────────────────────────────┘

External Dependencies: Materialize, Qdrant, Ollama, PostgreSQL Wire Protocol
```

## Layer Responsibilities

### 1. Domain Layer (`domain/`)

**Characteristics:**
- **ZERO external dependencies** (no I/O, no frameworks)
- Pure Python with dataclasses
- Immutable value objects (frozen=True)
- Business rule validation in `__post_init__`
- Type-safe with strict mypy

**Files:**
- `models.py`: Value objects (Query, DocumentChunk, RAGResponse, Source, ItemMetadata)
- `errors.py`: Domain exceptions hierarchy

**Key Design Decisions:**
- Used `dataclasses` instead of Pydantic to keep domain pure
- Frozen dataclasses enforce immutability
- Validation at construction time (fail-fast)
- Rich domain models with behavior (e.g., `citation()`, `with_score()`)

### 2. Ports Layer (`ports/`)

**Characteristics:**
- Abstract interfaces using `Protocol` (structural typing)
- Define contracts for external dependencies
- Enable Dependency Inversion Principle
- No implementation details

**Files:**
- `repository.py`: ItemRepository protocol for data access
- `vector_store.py`: VectorStore protocol for similarity search
- `llm_client.py`: LLMClient protocol for text generation
- `embedder.py`: Embedder protocol for text embedding

**Key Design Decisions:**
- Used Protocol instead of ABC for more flexible duck typing
- Async-first signatures for all I/O operations
- Minimal interface surface (Interface Segregation)

### 3. Adapters Layer (`adapters/`)

**Characteristics:**
- Concrete implementations of ports
- All I/O operations reside here
- Resilience patterns (retry, circuit breaker)
- Thread-safe for concurrent access

**Files:**
- `materialize_repository.py`: PostgreSQL wire protocol adapter
- `qdrant_vector_store.py`: Qdrant async client wrapper
- `ollama_client.py`: HTTP client with resilience patterns
- `sentence_transformer_embedder.py`: Embedding model wrapper
- `resilience.py`: Circuit breaker and retry utilities

**Key Design Decisions:**
- Async psycopg wrapped with `asyncio.to_thread()` for compatibility
- Circuit breaker with configurable thresholds (5 failures, 60s timeout)
- Exponential backoff retry (3 attempts, 1s→10s delay)
- Bulkhead pattern with semaphore (max 5 concurrent LLM calls)
- ACL filtering at repository layer for security

### 4. Service Layer (`services/`)

**Characteristics:**
- Application business logic
- Orchestrates domain and adapters
- Transaction boundaries
- Use case implementations

**Files:**
- `retrieval_service.py`: Two-stage retrieval (ACL + vector search)
- `generation_service.py`: Prompt composition and LLM orchestration
- `rag_orchestrator.py`: Facade coordinating full RAG pipeline

**Key Design Decisions:**
- Two-stage retrieval: DB ACL filter → Vector search → Post-filtering
- Context-aware prompt composition with citations
- Reranking by score (optional, configurable)
- Structured logging at key decision points

### 5. API Layer (`app.py`)

**Characteristics:**
- FastAPI application with lifecycle management
- Pydantic DTOs at boundary
- HTTP error mapping from domain errors
- Dependency injection on startup

**Key Design Decisions:**
- Lifespan context manager for clean initialization/shutdown
- Map domain errors to appropriate HTTP status codes
- Pydantic only at API boundary (not in domain)
- Global state initialized once on startup

## SOLID Principles Application

### Single Responsibility Principle (SRP)
- Each service has one reason to change
- `RetrievalService`: Only changes if retrieval logic changes
- `GenerationService`: Only changes if prompt/generation logic changes
- `RAGOrchestrator`: Only changes if pipeline flow changes

### Open/Closed Principle (OCP)
- Open for extension: Add new adapters without changing services
- Closed for modification: Port interfaces are stable
- Example: Can swap Qdrant → pgvector by implementing VectorStore protocol

### Liskov Substitution Principle (LSP)
- Any implementation of a port can replace another
- OllamaClient can be swapped for OpenAIClient without changing services
- Contract defined by Protocol ensures compatibility

### Interface Segregation Principle (ISP)
- Focused interfaces: ItemRepository only has `get_accessible_item_ids()`
- VectorStore only has `search()`
- Clients don't depend on methods they don't use

### Dependency Inversion Principle (DIP)
- High-level services depend on abstract ports
- Low-level adapters implement ports
- Dependency arrows point inward (toward domain)

## Additional Patterns

### Hexagonal Architecture (Ports & Adapters)
- Core domain is pure and isolated
- All external dependencies accessed via ports
- Adapters translate between external systems and domain
- Testable in isolation with mock adapters

### CQRS (Command Query Responsibility Segregation)
- Reads: Materialize views (optimized for queries)
- Writes: Event log (not in this service, but upstream)
- Clear separation of read models

### Facade Pattern
- `RAGOrchestrator` provides simple interface
- Hides complexity of retrieval + generation coordination
- Single entry point for RAG pipeline

### Repository Pattern
- `ItemRepository` abstracts data access
- Domain doesn't know about SQL or PostgreSQL
- Can swap implementations (Materialize → PostgreSQL → MongoDB)

### Strategy Pattern
- Pluggable embedders (sentence-transformers, OpenAI, etc.)
- Pluggable LLM clients (Ollama, OpenAI, Anthropic)
- Configured at runtime via dependency injection

## Reliability Patterns

### Circuit Breaker
**Problem:** Cascading failures when LLM service is down
**Solution:** Open circuit after 5 failures, wait 60s before retry
**Implementation:** `adapters/resilience.py` CircuitBreaker class

### Retry with Exponential Backoff
**Problem:** Transient network failures
**Solution:** Retry 3 times with increasing delays (1s, 2s, 4s)
**Implementation:** `retry_with_backoff()` async function

### Bulkhead (Concurrency Limiting)
**Problem:** Too many concurrent LLM requests overwhelm service
**Solution:** Semaphore limits to 5 concurrent requests
**Implementation:** `asyncio.Semaphore` in OllamaClient

### Timeout
**Problem:** Hanging requests
**Solution:** All HTTP calls have 120s timeout
**Implementation:** httpx AsyncClient timeout parameter

## Type Safety Strategy

### Strict mypy Configuration
```ini
[mypy]
strict = True

[mypy-rag.domain.*]
disallow_untyped_defs = True
disallow_any_explicit = True  # No Any types allowed!

[mypy-rag.services.*]
disallow_untyped_defs = True
warn_return_any = True
```

### Type Coverage
- Domain: 100% typed, no `Any` allowed
- Services: 100% typed, warnings on `Any`
- Adapters: Typed, lenient on external libs
- Tests: Typed with pytest type stubs

## Testing Strategy

### Unit Tests
- **Domain**: Pure tests, no mocks needed
- **Services**: Mocked ports (dependency injection)
- **Coverage Target**: ≥85% for domain/services

### Integration Tests
- **Adapters**: Test against real services (Docker)
- **Contract Tests**: Verify port implementations

### Property-Based Tests
- **Hypothesis**: Generate edge cases
- Example: Test Query validation with random inputs

### Test Structure
```
tests/
├── unit/
│   ├── test_domain_models.py   # Pure domain tests
│   └── test_services.py        # Service tests with mocks
└── integration/
    ├── test_materialize.py     # Real DB tests
    ├── test_qdrant.py          # Real vector store tests
    └── test_ollama.py          # Real LLM tests
```

## Configuration Management

### 12-Factor App Principles
- All config via environment variables
- No secrets in code
- Defaults for development
- Required vars validated on startup

### Config Class
```python
@dataclass(frozen=True)
class Config:
    database_url: str        # Required
    qdrant_url: str          # Default: http://qdrant:6333
    ollama_url: str          # Default: http://ollama:11434
    llm_model: str           # Default: llama3.1
    embedding_model: str     # Default: all-MiniLM-L6-v2
    top_k: int               # Default: 8
    use_reranking: bool      # Default: true
    max_concurrent_llm: int  # Default: 5
```

## Error Handling Strategy

### Domain Errors
- `ValidationError`: Invalid input
- `RetrievalError`: Failed to fetch documents
- `GenerationError`: LLM failure
- `RateLimitError`: Rate limit exceeded

### HTTP Mapping
- `ValidationError` → 400 Bad Request
- `RetrievalError` → 500 Internal Server Error
- `RateLimitError` → 429 Too Many Requests
- `GenerationError` → 503 Service Unavailable

### Structured Logging
```python
logger.info(f"Retrieving documents for query: '{query.text[:50]}'")
logger.warning("No relevant documents found")
logger.error(f"Retrieval error: {e}", exc_info=True)
```

## Security Considerations

### ACL Filtering
- Two-stage filtering: DB + post-filtering
- Repository layer enforces item-level access
- Never expose unauthorized items in vector search

### Input Validation
- Pydantic validates all API inputs
- Domain models validate business rules
- SQL injection prevented by parameterized queries

### Rate Limiting
- Concurrency limiting via semaphore
- Future: Per-user rate limiting with Redis

### Dependency Scanning
- `pip-audit`: Check for vulnerable dependencies
- `bandit`: Static security analysis
- Run in CI pipeline

## Performance Characteristics

### Expected Latency (p95)
- `/health`: <10ms
- `/ask` (without LLM): <200ms
- `/ask` (with LLM): <5s (LLM-dominated)

### Throughput
- Concurrent requests: Limited by `max_concurrent_llm`
- Vector search: ~100ms for 10k vectors
- LLM generation: 2-5s depending on model

### Optimization Strategies
- Async everywhere (no blocking I/O)
- Connection pooling (psycopg)
- Batch vector search (fetch 2x, post-filter)
- Reranking by score (optional)

## Deployment

### Docker Multi-Stage Build
1. Builder stage: Install dependencies with gcc
2. Production stage: Copy installed packages, run as non-root user
3. Health check: Ping /health endpoint

### Health Check
```dockerfile
HEALTHCHECK --interval=30s --timeout=10s \
    CMD python -c "import httpx; httpx.get('http://localhost:9000/health')"
```

### Environment Variables
- Required: `DATABASE_URL`
- Optional: See config section above

## Future Enhancements

### Short-Term
1. Add correlation ID middleware (X-Request-ID)
2. Add OpenTelemetry distributed tracing
3. Implement query result caching
4. Add Prometheus metrics

### Medium-Term
1. Streaming LLM responses (SSE)
2. Hybrid search (vector + keyword)
3. Query expansion and reformulation
4. Multi-model ensemble

### Long-Term
1. Semantic caching with vector similarity
2. A/B testing framework for prompts
3. User feedback loop for relevance
4. Multi-tenant isolation

## Key Architectural Decisions Summary

| Decision | Rationale |
|----------|-----------|
| **Dataclasses over Pydantic in domain** | Keep domain pure, no framework dependencies |
| **Protocol over ABC** | More flexible, duck typing, better for testing |
| **Async throughout** | Better concurrency, required for FastAPI |
| **Two-stage retrieval** | Security (ACL) + relevance (vector) |
| **Circuit breaker on LLM** | Prevent cascading failures |
| **Semaphore for concurrency** | Protect LLM service from overload |
| **Strict mypy in domain** | Catch errors at compile time, not runtime |
| **Frozen dataclasses** | Immutability prevents bugs |
| **Ports as Protocols** | Dependency inversion, testability |
| **Config from env** | 12-factor app, cloud-ready |

## References

- Clean Architecture (Robert C. Martin)
- Hexagonal Architecture (Alistair Cockburn)
- SOLID Principles
- Functional Core, Imperative Shell
- Domain-Driven Design (Eric Evans)
- Release It! (Michael Nygard) - Resilience patterns

---

**Version:** 1.0
**Last Updated:** 2025-10-19
**Authors:** Dev Python Guardian
