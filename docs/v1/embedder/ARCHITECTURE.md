# Embedder Service Architecture

## Overview

The Embedder service is built using **Clean Architecture** principles with **Hexagonal Architecture** (Ports and Adapters) pattern. It processes item events from Kafka, generates vector embeddings, and stores them in Qdrant.

## Architectural Layers

### 1. Domain Layer (Innermost - Pure Business Logic)

**Location**: `embedder/domain/`

**Purpose**: Contains pure business logic with ZERO external dependencies or I/O operations.

**Components**:
- `models.py`: Immutable domain models with invariant validation
  - `ItemEvent`: Event domain model
  - `TextChunk`: Chunked text with metadata
  - `EmbeddedChunk`: Chunk with vector embedding
  - `ChunkingConfig`: Value object for chunking configuration

- `chunker.py`: Pure functions for text processing
  - `chunk_text()`: Deterministic text chunking with overlap
  - `extract_text_from_event()`: Extract searchable text from events

**Design Principles**:
- All functions are PURE (deterministic, no side effects)
- All models are IMMUTABLE (frozen dataclasses)
- Validation enforced at construction time
- NO imports from adapters, ports, or infrastructure

**Example**:
```python
# Pure function - same input always produces same output
def chunk_text(text: str, config: ChunkingConfig) -> list[str]:
    normalized = re.sub(r"\s+", " ", text).strip()
    # ... pure transformation logic
    return chunks
```

### 2. Ports Layer (Abstract Interfaces)

**Location**: `embedder/ports/`

**Purpose**: Define abstract interfaces for external dependencies (Dependency Inversion Principle).

**Components**:
- `event_consumer.py`: `EventConsumer` protocol - message consumption
- `embedder.py`: `Embedder` protocol - embedding generation
- `vector_store.py`: `VectorStore` protocol - vector operations
- `dlq_producer.py`: `DLQProducer` protocol - dead letter queue

**Design Principles**:
- Define contracts, not implementations
- Use ABC (Abstract Base Class) for enforcement
- Domain/use cases depend ONLY on ports, never on adapters
- Each port has focused responsibility (Interface Segregation Principle)

**Example**:
```python
class VectorStore(ABC):
    @abstractmethod
    def upsert_chunks(self, collection_name: str, chunks: list[EmbeddedChunk]) -> None:
        """Upsert embedded chunks (idempotent)."""
        ...
```

### 3. Use Cases Layer (Application Logic)

**Location**: `embedder/usecases/`

**Purpose**: Orchestrate domain logic with infrastructure concerns via ports.

**Components**:
- `process_event.py`: `ProcessEventUseCase` - event processing orchestrator
- `retry.py`: Exponential backoff retry decorator

**Design Principles**:
- Coordinates domain functions with port operations
- Implements cross-cutting concerns (retry, error handling)
- No direct dependency on adapters (only ports)
- Single Responsibility: each use case does ONE thing

**Flow**:
```
Event → Extract Text (domain) → Chunk Text (domain) →
Embed (port) → Upsert (port) → DLQ on error (port)
```

**Example**:
```python
class ProcessEventUseCase:
    def __init__(
        self,
        embedder: Embedder,  # Port, not concrete adapter
        vector_store: VectorStore,  # Port
        dlq_producer: DLQProducer,  # Port
        chunking_config: ChunkingConfig,
    ):
        self._embedder = embedder
        # ... dependencies injected
```

### 4. Adapters Layer (Concrete Implementations)

**Location**: `embedder/adapters/`

**Purpose**: Implement ports for specific external systems.

**Components**:
- `kafka_consumer.py`: Kafka implementation of `EventConsumer`
- `sentence_transformer_embedder.py`: Sentence-Transformers implementation of `Embedder`
- `qdrant_vector_store.py`: Qdrant implementation of `VectorStore`
- `kafka_dlq_producer.py`: Kafka implementation of `DLQProducer`

**Design Principles**:
- Translate between external APIs and domain models
- Handle external library specifics (error handling, serialization)
- Implement retry logic at adapter level
- Swappable implementations (e.g., can replace Qdrant with pgvector)

**Example**:
```python
class QdrantVectorStore(VectorStore):
    def __init__(self, url: str):
        self._client = QdrantClient(url=url)

    def upsert_chunks(self, collection_name: str, chunks: list[EmbeddedChunk]) -> None:
        # Translate domain model to Qdrant API
        points = [self._to_point(chunk) for chunk in chunks]
        self._client.upsert(collection_name, points)
```

### 5. Infrastructure Layer (Outermost)

**Location**: `embedder/infra/` and `embedder/worker.py`

**Purpose**: Configuration, initialization, and application entry point.

**Components**:
- `config.py`: Environment variable configuration
- `logging_config.py`: Structured logging setup
- `worker.py`: Main entry point with dependency wiring

**Design Principles**:
- Load configuration from environment
- Wire dependencies (Dependency Injection)
- Handle application lifecycle (startup, shutdown)
- No business logic

## Dependency Flow

```
┌─────────────────────────────────────────────────────────────┐
│                    Infrastructure Layer                     │
│  (worker.py, config.py, logging_config.py)                  │
│  • Loads configuration                                       │
│  • Wires dependencies                                        │
│  • Handles lifecycle                                         │
└────────────────┬────────────────────────────────────────────┘
                 │
                 ▼
┌─────────────────────────────────────────────────────────────┐
│                      Adapters Layer                          │
│  (Concrete implementations of ports)                         │
│  • KafkaEventConsumer                                        │
│  • SentenceTransformerEmbedder                               │
│  • QdrantVectorStore                                         │
│  • KafkaDLQProducer                                          │
└────────────────┬────────────────────────────────────────────┘
                 │ implements
                 ▼
┌─────────────────────────────────────────────────────────────┐
│                       Ports Layer                            │
│  (Abstract interfaces)                                       │
│  • EventConsumer                                             │
│  • Embedder                                                  │
│  • VectorStore                                               │
│  • DLQProducer                                               │
└────────────────┬────────────────────────────────────────────┘
                 │ depends on
                 ▼
┌─────────────────────────────────────────────────────────────┐
│                     Use Cases Layer                          │
│  (Application orchestration)                                 │
│  • ProcessEventUseCase                                       │
│  • Retry decorator                                           │
└────────────────┬────────────────────────────────────────────┘
                 │ uses
                 ▼
┌─────────────────────────────────────────────────────────────┐
│                      Domain Layer                            │
│  (Pure business logic - NO I/O)                              │
│  • chunk_text()                                              │
│  • extract_text_from_event()                                 │
│  • Domain models (ItemEvent, TextChunk, EmbeddedChunk)       │
└─────────────────────────────────────────────────────────────┘
```

**Key Rule**: Dependencies point INWARD. Outer layers depend on inner layers, never the reverse.

## Data Flow

### Event Processing Pipeline

```
1. Kafka → EventConsumer (adapter)
           ↓
2. Raw JSON → ItemEvent (domain model)
           ↓
3. extract_text_from_event() → full_text (domain function)
           ↓
4. chunk_text() → text_chunks (domain function)
           ↓
5. TextChunk models created (domain)
           ↓
6. Embedder.embed() → vectors (port → adapter)
           ↓
7. EmbeddedChunk models created (domain)
           ↓
8. VectorStore.upsert_chunks() → Qdrant (port → adapter)
           ↓
9. Consumer.commit() → Kafka offset (adapter)
```

### Error Flow

```
Exception in processing
    ↓
Retry with exponential backoff (3 attempts)
    ↓
Still failing?
    ↓
DLQProducer.send() → items-dlq topic
    ↓
Skip offset (don't commit)
```

## SOLID Principles Applied

### Single Responsibility Principle (SRP)
- `chunker.py`: Only text chunking
- `KafkaEventConsumer`: Only Kafka consumption
- `QdrantVectorStore`: Only vector operations
- Each class/module has ONE reason to change

### Open/Closed Principle (OCP)
- Extensible via ports without modifying existing code
- Can add new adapters (e.g., OpenAI embedder) without touching domain
- Can add new event types without changing infrastructure

### Liskov Substitution Principle (LSP)
- Any `VectorStore` implementation can replace another
- Mock implementations for testing
- Production/test adapters are interchangeable

### Interface Segregation Principle (ISP)
- Focused ports: `Embedder`, `VectorStore`, `EventConsumer`, `DLQProducer`
- Clients depend only on methods they use
- No "fat" interfaces

### Dependency Inversion Principle (DIP)
- Domain and use cases depend on ports (abstractions)
- Adapters implement ports (concrete implementations)
- High-level modules don't depend on low-level modules

## Key Design Patterns

1. **Hexagonal Architecture (Ports and Adapters)**
   - Domain isolated from external concerns
   - All I/O through ports

2. **Dependency Injection**
   - Dependencies injected at runtime
   - Easy to test with mocks

3. **Immutable Value Objects**
   - Domain models are frozen dataclasses
   - Thread-safe, predictable

4. **Retry Pattern**
   - Exponential backoff for transient failures
   - Decorator pattern for cross-cutting concern

5. **Dead Letter Queue Pattern**
   - Failed events routed to DLQ
   - Manual inspection and replay

6. **Idempotency Pattern**
   - Deterministic IDs (item_id:chunk_id)
   - Same event processed multiple times = same result

## Testing Strategy

### Unit Tests
- **Domain layer**: Test pure functions in isolation
- **Use cases**: Test with mocked ports
- **No I/O**: All tests are fast and deterministic

### Integration Tests
- **Adapters**: Test with real external systems (or testcontainers)
- **Use cases**: Test with real adapters

### Test Coverage
- Target: >85% for domain and use cases
- 100% for critical paths (event processing)

## Type Safety

### mypy Strict Mode
- Enabled for all layers
- ZERO type errors tolerated in domain/use cases
- All function signatures require type hints

### Benefits
- Catch errors at development time
- Self-documenting code
- Refactoring confidence

## Resilience Features

1. **Exponential Backoff Retry**
   - Retries: 3 attempts
   - Initial delay: 1s
   - Backoff factor: 2.0
   - Max delay: 60s

2. **Dead Letter Queue**
   - Failed events sent to `items-dlq` topic
   - Includes error message and retry count
   - Manual inspection and replay

3. **Idempotent Processing**
   - Deterministic IDs prevent duplicates
   - Safe to replay events

4. **Graceful Shutdown**
   - SIGTERM/SIGINT handling
   - Clean resource cleanup
   - In-flight events committed

## Performance Considerations

1. **Batch Processing**
   - Embeddings generated in batches
   - Reduced model inference overhead

2. **Connection Pooling**
   - Qdrant client reused across requests
   - Kafka consumer persistent connection

3. **Chunking Strategy**
   - Configurable chunk size and overlap
   - Word boundary breaking
   - Deterministic for replayability

## Security

1. **Input Validation**
   - Domain models validate invariants
   - Event schema validation

2. **Least Privilege**
   - Docker runs as non-root user
   - Minimal dependencies

3. **Security Scanning**
   - `bandit` for code vulnerabilities
   - `pip-audit` for dependency vulnerabilities

## Future Enhancements

1. **Observability**
   - OpenTelemetry tracing
   - Prometheus metrics
   - Structured JSON logging

2. **Advanced Retry**
   - Circuit breaker pattern
   - Bulkhead pattern for resource isolation

3. **Schema Evolution**
   - Schema registry integration
   - Backward/forward compatibility

4. **Performance**
   - GPU acceleration for embeddings
   - Async I/O for concurrent processing

## References

- Clean Architecture: Robert C. Martin
- Hexagonal Architecture: Alistair Cockburn
- SOLID Principles: Robert C. Martin
- Domain-Driven Design: Eric Evans
