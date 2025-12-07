# Embedder Service

Vector embedding service for the Stream-Lakehouse-RAG project, built with Clean Architecture principles.

## Architecture

This service follows **Clean Architecture** with strict separation of concerns:

```
embedder/
├── domain/              # Pure business logic (NO I/O)
│   ├── models.py       # Domain models (immutable dataclasses)
│   └── chunker.py      # Pure text chunking functions
├── ports/              # Abstract interfaces (Dependency Inversion)
│   ├── event_consumer.py
│   ├── embedder.py
│   ├── vector_store.py
│   └── dlq_producer.py
├── adapters/           # Concrete implementations
│   ├── kafka_consumer.py
│   ├── sentence_transformer_embedder.py
│   ├── qdrant_vector_store.py
│   └── kafka_dlq_producer.py
├── usecases/           # Application orchestration
│   ├── retry.py        # Exponential backoff retry
│   └── process_event.py # Event processing orchestrator
├── infra/              # Infrastructure concerns
│   ├── config.py       # Environment configuration
│   └── logging_config.py
└── worker.py           # Main entry point
```

## Design Principles

### SOLID Principles Applied

1. **Single Responsibility Principle (SRP)**
   - Each class has one reason to change
   - Chunker: text chunking
   - Embedder adapter: embedding generation
   - Vector store adapter: vector operations

2. **Open/Closed Principle (OCP)**
   - Extensible via ports (interfaces)
   - Can swap Qdrant for pgvector by implementing VectorStore port
   - Can swap sentence-transformers for OpenAI by implementing Embedder port

3. **Liskov Substitution Principle (LSP)**
   - All adapters are interchangeable through their ports
   - Mock implementations for testing

4. **Interface Segregation Principle (ISP)**
   - Focused ports (EventConsumer, Embedder, VectorStore, DLQProducer)
   - No fat interfaces

5. **Dependency Inversion Principle (DIP)**
   - Domain/usecases depend on ports (abstractions)
   - Adapters implement ports
   - Dependencies injected at runtime

### Clean Architecture Layers

1. **Domain Layer** (innermost)
   - Pure business logic
   - Zero external dependencies
   - All functions are pure (deterministic, no side effects)
   - Domain models enforce invariants

2. **Ports Layer**
   - Abstract interfaces for external systems
   - Define contracts for adapters

3. **Use Cases Layer**
   - Application orchestration
   - Coordinates domain logic with ports
   - Implements retry logic and error handling

4. **Adapters Layer**
   - Concrete implementations of ports
   - Translate between external APIs and domain models

5. **Infrastructure Layer** (outermost)
   - Configuration management
   - Logging setup
   - Main entry point

## Features

- **Idempotent Processing**: Version-based deduplication using deterministic IDs
- **Retry with Exponential Backoff**: Resilient to transient failures
- **Dead Letter Queue**: Failed events routed to DLQ after retry exhaustion
- **Strict Type Safety**: mypy strict mode enforced
- **Comprehensive Testing**: Unit + integration tests, >85% coverage target
- **Graceful Shutdown**: Signal handling for clean shutdown

## Development

### Setup

```bash
# Install dependencies
pip install -r requirements.txt

# Run type checking
mypy embedder/

# Run linting
ruff check embedder/
black --check embedder/
isort --check embedder/

# Run tests
pytest

# Run tests with coverage
pytest --cov=embedder --cov-report=term-missing
```

### Type Safety

This project enforces **strict typing** with mypy:

- Domain and usecases layers: ZERO type errors tolerated
- All function signatures must have type hints
- Use Protocol for structural typing where appropriate

### Testing

- **Unit tests**: Test domain logic (pure functions) in isolation
- **Integration tests**: Test use cases with mocked adapters
- **Contract tests**: Verify adapter implementations match port contracts

Run tests:
```bash
pytest tests/unit/              # Unit tests only
pytest tests/integration/       # Integration tests only
pytest                          # All tests
```

### Code Quality

```bash
# Format code
black embedder/
isort embedder/

# Lint
ruff check embedder/ --fix

# Security scan
bandit -r embedder/
pip-audit
```

## Configuration

Environment variables:

- `KAFKA_BROKERS`: Kafka broker addresses (default: `redpanda:9092`)
- `TOPIC`: Kafka topic to consume (default: `items`)
- `KAFKA_GROUP_ID`: Consumer group ID (default: `embedder-worker`)
- `DLQ_TOPIC`: Dead letter queue topic (default: `items-dlq`)
- `QDRANT_URL`: Qdrant server URL (default: `http://qdrant:6333`)
- `COLLECTION_NAME`: Vector collection name (default: `item_chunks`)
- `EMB_MODEL`: Embedding model (default: `sentence-transformers/all-MiniLM-L6-v2`)
- `CHUNK_SIZE`: Text chunk size in characters (default: `800`)
- `CHUNK_OVERLAP`: Overlap between chunks (default: `100`)

## Running

### Local Development

```bash
python -m embedder.worker
```

### Docker

```bash
docker build -t embedder:latest .
docker run --env-file .env embedder:latest
```

### With Docker Compose

See root `docker-compose.yml`

## Monitoring

The service logs structured messages with the following levels:

- **INFO**: Normal operation (event processing, startup/shutdown)
- **WARNING**: Retryable errors, invalid events
- **ERROR**: Unrecoverable errors, DLQ routing
- **CRITICAL**: Fatal errors causing shutdown

## Architecture Decisions

### Why Clean Architecture?

1. **Testability**: Pure domain logic is trivial to test
2. **Maintainability**: Clear boundaries between layers
3. **Flexibility**: Easy to swap adapters (e.g., Qdrant → pgvector)
4. **Understandability**: Business logic separate from infrastructure

### Why Ports and Adapters?

1. **Dependency Inversion**: Domain doesn't know about Kafka or Qdrant
2. **Testing**: Easy to mock external dependencies
3. **Evolution**: Can change infrastructure without touching domain

### Why Immutable Domain Models?

1. **Thread Safety**: Safe to pass between layers
2. **Predictability**: Cannot be modified after creation
3. **Validation**: Invariants enforced at construction time

## License

MIT
