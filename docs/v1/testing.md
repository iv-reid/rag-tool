# Testing Strategy and Guide

## Overview

Stream-Lakehouse-RAG follows Test-Driven Development (TDD) practices and emphasizes comprehensive testing across all architectural layers. This guide covers unit, integration, and end-to-end testing strategies aligned with SOLID principles, Clean Architecture, and the system's event-driven design.

## Testing Philosophy

### Core Principles

1. **Test-First Development**: Write tests before implementation (Red-Green-Refactor)
2. **Fast Feedback**: Unit tests should run in milliseconds
3. **Isolation**: Tests should be independent and not affect each other
4. **Repeatability**: Tests should produce the same results every time
5. **Maintainability**: Tests should be readable and easy to update
6. **Coverage**: Aim for >80% code coverage, 100% for critical paths

### Testing Pyramid

```
           /\
          /  \         E2E Tests (Few)
         /____\        - Full workflows
        /      \       - Real infrastructure
       /________\      Integration Tests (Some)
      /          \     - Component interactions
     /____________\    - Mocked external services
    /              \   Unit Tests (Many)
   /________________\  - Pure functions
                       - Domain logic
                       - No I/O
```

## Unit Testing Approach

### What to Unit Test

Unit tests focus on **pure domain logic** with no external dependencies:

- Domain models and value objects
- Business rules and validation
- Pure transformation functions
- Chunking algorithms
- Prompt building logic
- Filter construction

### Unit Test Characteristics

- **Fast**: Run in <10ms per test
- **Isolated**: No database, no network, no file system
- **Deterministic**: No random values, no time dependencies
- **Focused**: Test one thing per test

### Unit Testing Example: Domain Models

```python
# File: api/tests/test_domain_models.py
import pytest
from datetime import datetime
from api.domain.models import Item, Page, ItemFilter

def test_item_creation_valid():
    """Test valid item creation follows business rules."""
    item = Item(
        id="test-item",
        parent_id=None,
        path="/content/test",
        kind="page",
        metadata={"title": "Test"},
        payload={"body": "Content"},
        version=1,
        ts=datetime.utcnow()
    )
    assert item.id == "test-item"
    assert item.path == "/content/test"

def test_item_path_must_start_with_slash():
    """Test item path validation enforces leading slash."""
    with pytest.raises(ValueError, match="path must start with '/'"):
        Item(
            id="test",
            parent_id=None,
            path="invalid/path",  # Missing leading /
            kind="page",
            metadata={},
            payload={},
            version=1,
            ts=datetime.utcnow()
        )

def test_item_version_must_be_positive():
    """Test version validation enforces positive integers."""
    with pytest.raises(ValueError, match="version must be positive"):
        Item(
            id="test",
            parent_id=None,
            path="/content/test",
            kind="page",
            metadata={},
            payload={},
            version=0,  # Invalid version
            ts=datetime.utcnow()
        )

def test_item_filter_limits():
    """Test filter validation enforces reasonable limits."""
    with pytest.raises(ValueError, match="between 1 and 1000"):
        ItemFilter(kind="page", limit=5000)  # Exceeds max
```

### Unit Testing Example: Pure Functions

```python
# File: embedder/tests/unit/test_chunker.py
import pytest
from embedder.domain.chunker import chunk_text
from embedder.domain.models import ChunkingConfig

def test_chunk_text_basic():
    """Test basic text chunking with overlap."""
    text = "This is a test. " * 100  # Long text
    config = ChunkingConfig(chunk_size=100, overlap=20)

    chunks = chunk_text(text, config)

    assert len(chunks) > 1
    assert all(len(c) <= 100 for c in chunks)

def test_chunk_text_overlap():
    """Test that chunks overlap correctly."""
    text = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    config = ChunkingConfig(chunk_size=10, overlap=3)

    chunks = chunk_text(text, config)

    # Verify overlap: end of chunk N should match start of chunk N+1
    for i in range(len(chunks) - 1):
        overlap_text = chunks[i][-3:]
        next_start = chunks[i + 1][:3]
        assert overlap_text == next_start

def test_chunk_text_empty():
    """Test chunking empty text returns empty list."""
    config = ChunkingConfig()
    chunks = chunk_text("", config)
    assert chunks == []

def test_chunk_text_shorter_than_chunk_size():
    """Test text shorter than chunk_size returns single chunk."""
    text = "Short text"
    config = ChunkingConfig(chunk_size=1000, overlap=100)

    chunks = chunk_text(text, config)

    assert len(chunks) == 1
    assert chunks[0] == text
```

### Running Unit Tests

```bash
# Run all unit tests
pytest api/tests/test_*.py -v

# Run specific test file
pytest api/tests/test_domain_models.py -v

# Run with coverage
pytest api/tests/ --cov=api --cov-report=html

# Run tests matching pattern
pytest -k "test_item" -v

# Run with detailed output
pytest -vv --tb=short
```

## Integration Testing Approach

### What to Integration Test

Integration tests verify **component interactions** with infrastructure:

- Database queries (Materialize repositories)
- Event consumption (Kafka consumers)
- Vector operations (Qdrant client)
- LLM calls (Ollama client)
- API endpoint handlers

### Integration Test Characteristics

- **Medium Speed**: Run in 100ms-1s per test
- **Real Infrastructure**: Use Docker containers (testcontainers pattern)
- **Isolated State**: Reset database/topics between tests
- **Mocked Externals**: Mock slow/expensive services (LLM)

### Integration Testing Example: Repository

```python
# File: api/tests/test_items.py
import pytest
from datetime import datetime
from api.adapters.materialize_repository import MaterializeRepository
from api.domain.models import ItemFilter

@pytest.fixture
def repository():
    """Provide repository connected to test database."""
    # Assumes Materialize is running via docker-compose
    repo = MaterializeRepository(
        connection_string="postgresql://materialize@localhost:6875/materialize"
    )
    yield repo
    # Cleanup: truncate test data
    repo.cleanup()

@pytest.fixture
def seed_test_data(repository):
    """Seed test data into Materialize."""
    # Publish test events to Redpanda
    # Wait for Materialize views to update
    pass

def test_get_items_no_filter(repository, seed_test_data):
    """Test retrieving all items without filters."""
    items = repository.get_items(ItemFilter())

    assert len(items) > 0
    assert all(item.version >= 1 for item in items)

def test_get_items_filter_by_kind(repository, seed_test_data):
    """Test filtering items by kind."""
    filter = ItemFilter(kind="page")
    items = repository.get_items(filter)

    assert all(item.kind == "page" for item in items)

def test_get_items_filter_by_path_prefix(repository, seed_test_data):
    """Test filtering items by path prefix."""
    filter = ItemFilter(path_prefix="/content/docs")
    items = repository.get_items(filter)

    assert all(item.path.startswith("/content/docs") for item in items)

def test_get_items_respects_limit(repository, seed_test_data):
    """Test that limit is enforced."""
    filter = ItemFilter(limit=10)
    items = repository.get_items(filter)

    assert len(items) <= 10
```

### Integration Testing Example: Event Processing

```python
# File: embedder/tests/integration/test_process_event_usecase.py
import pytest
from unittest.mock import Mock
from embedder.usecases.process_event import ProcessEventUseCase
from embedder.domain.models import ItemEvent, ChunkingConfig

@pytest.fixture
def mock_embedder():
    """Mock embedder that returns fake vectors."""
    embedder = Mock()
    embedder.embed_batch.return_value = [[0.1] * 384 for _ in range(5)]
    return embedder

@pytest.fixture
def mock_vector_store():
    """Mock vector store."""
    store = Mock()
    store.upsert.return_value = None
    return store

@pytest.fixture
def mock_dlq_producer():
    """Mock DLQ producer."""
    dlq = Mock()
    dlq.send.return_value = None
    return dlq

def test_process_page_event_success(mock_embedder, mock_vector_store, mock_dlq_producer):
    """Test successful processing of page event."""
    usecase = ProcessEventUseCase(
        embedder=mock_embedder,
        vector_store=mock_vector_store,
        dlq_producer=mock_dlq_producer,
        chunking_config=ChunkingConfig(chunk_size=100, overlap=20)
    )

    event = ItemEvent(
        event_type="ItemCreated",
        id="test-page",
        path="/content/test",
        kind="page",
        version=1,
        ts=datetime.utcnow(),
        metadata={"title": "Test", "lang": "en"},
        data={"body": "Test content " * 100}
    )

    # Execute
    usecase.process(event)

    # Verify embedder was called
    mock_embedder.embed_batch.assert_called_once()

    # Verify vector store was called
    mock_vector_store.upsert.assert_called_once()

    # Verify DLQ was NOT called (no errors)
    mock_dlq_producer.send.assert_not_called()

def test_process_event_with_embedding_failure(mock_embedder, mock_vector_store, mock_dlq_producer):
    """Test that embedding failures route to DLQ."""
    usecase = ProcessEventUseCase(
        embedder=mock_embedder,
        vector_store=mock_vector_store,
        dlq_producer=mock_dlq_producer,
        chunking_config=ChunkingConfig()
    )

    # Simulate embedding failure
    mock_embedder.embed_batch.side_effect = Exception("Embedding service down")

    event = ItemEvent(
        event_type="ItemCreated",
        id="test-page",
        path="/content/test",
        kind="page",
        version=1,
        ts=datetime.utcnow(),
        metadata={"title": "Test"},
        data={"body": "Content"}
    )

    # Execute (should not raise)
    usecase.process(event)

    # Verify DLQ was called
    mock_dlq_producer.send.assert_called_once()
    assert "Embedding service down" in str(mock_dlq_producer.send.call_args)
```

### Running Integration Tests

```bash
# Ensure services are running
make up

# Run integration tests
pytest api/tests/test_items.py -v
pytest embedder/tests/integration/ -v

# Run with real infrastructure
pytest --integration -v
```

## End-to-End Testing Approach

### What to E2E Test

E2E tests verify **complete workflows** with all services running:

- Event production → consumption → indexing → querying
- API request → Materialize query → response
- RAG request → retrieval → LLM generation → response
- Update workflows (version handling)
- Failure scenarios (retry, DLQ)

### E2E Test Characteristics

- **Slow**: Run in 1-10s per test
- **Full Stack**: All services running (docker-compose)
- **Real Infrastructure**: Redpanda, Materialize, Qdrant, Ollama
- **End-User Perspective**: Test as users would interact

### E2E Testing Example: Complete Workflow

```python
# File: tests/e2e/test_complete_workflow.py
import pytest
import requests
import time
from kafka import KafkaProducer
import json
from datetime import datetime

@pytest.fixture(scope="module")
def services():
    """Ensure all services are running."""
    # Assumes docker-compose up has been run
    # Could use testcontainers to start services programmatically

    # Wait for services to be healthy
    for _ in range(30):
        try:
            api_health = requests.get("http://localhost:8000/health")
            rag_health = requests.get("http://localhost:9000/health")
            if api_health.status_code == 200 and rag_health.status_code == 200:
                break
        except:
            pass
        time.sleep(1)
    else:
        pytest.fail("Services did not become healthy")

    yield

    # Cleanup: could reset topics/collections

def test_complete_item_lifecycle(services):
    """
    Test: Create item → Embed → Query via API → Query via RAG

    This test validates:
    1. Event is accepted by Redpanda
    2. Materialize view updates
    3. Embedder processes event
    4. Qdrant contains vectors
    5. API returns item
    6. RAG can answer questions about item
    """
    # Step 1: Produce event
    producer = KafkaProducer(
        bootstrap_servers="localhost:19092",
        value_serializer=lambda v: json.dumps(v).encode('utf-8')
    )

    event = {
        "event_type": "ItemCreated",
        "id": "e2e-test-page",
        "parent_id": None,
        "path": "/content/e2e-test",
        "kind": "page",
        "metadata": {
            "title": "E2E Test Page",
            "lang": "en"
        },
        "data": {
            "body": "<h1>E2E Test</h1><p>This is a test page for end-to-end validation. It contains information about the test system.</p>"
        },
        "version": 1,
        "ts": datetime.utcnow().isoformat() + "Z"
    }

    producer.send("items", value=event)
    producer.flush()

    # Step 2: Wait for processing (Materialize + Embedder)
    time.sleep(5)  # Allow time for async processing

    # Step 3: Query via API
    response = requests.get("http://localhost:8000/items?kind=page")
    assert response.status_code == 200

    items = response.json()["items"]
    test_item = next((i for i in items if i["id"] == "e2e-test-page"), None)
    assert test_item is not None
    assert test_item["metadata"]["title"] == "E2E Test Page"

    # Step 4: Query via RAG
    rag_response = requests.post(
        "http://localhost:9000/ask",
        json={
            "qtext": "What is the E2E test page about?",
            "kind": "page",
            "lang": "en"
        }
    )
    assert rag_response.status_code == 200

    result = rag_response.json()
    assert "answer" in result
    assert len(result["sources"]) > 0
    assert any("e2e-test-page" in src["id"] for src in result["sources"])

def test_item_update_version_handling(services):
    """Test that item updates increment versions correctly."""
    producer = KafkaProducer(
        bootstrap_servers="localhost:19092",
        value_serializer=lambda v: json.dumps(v).encode('utf-8')
    )

    item_id = "version-test-page"

    # Create initial version
    event_v1 = {
        "event_type": "ItemCreated",
        "id": item_id,
        "path": "/content/version-test",
        "kind": "page",
        "metadata": {"title": "Version 1"},
        "data": {"body": "Original content"},
        "version": 1,
        "ts": datetime.utcnow().isoformat() + "Z"
    }
    producer.send("items", value=event_v1)
    producer.flush()
    time.sleep(3)

    # Update to version 2
    event_v2 = {
        "event_type": "ItemUpdated",
        "id": item_id,
        "path": "/content/version-test",
        "kind": "page",
        "metadata": {"title": "Version 2"},
        "data": {"body": "Updated content"},
        "version": 2,
        "ts": datetime.utcnow().isoformat() + "Z"
    }
    producer.send("items", value=event_v2)
    producer.flush()
    time.sleep(3)

    # Verify API returns latest version
    response = requests.get(f"http://localhost:8000/items")
    items = response.json()["items"]
    test_item = next((i for i in items if i["id"] == item_id), None)

    assert test_item is not None
    assert test_item["version"] == 2
    assert test_item["metadata"]["title"] == "Version 2"
```

### Running E2E Tests

```bash
# Start all services
make up

# Wait for services to be ready
make health

# Run E2E tests
pytest tests/e2e/ -v -s

# Run specific E2E test
pytest tests/e2e/test_complete_workflow.py::test_complete_item_lifecycle -v
```

## Coverage Requirements

### Target Coverage Levels

| Component | Target Coverage | Critical Paths Coverage |
|-----------|----------------|------------------------|
| Domain Models | 100% | 100% |
| Business Logic | >90% | 100% |
| Adapters | >80% | >90% |
| Handlers | >80% | >90% |
| Overall | >80% | >95% |

### Measuring Coverage

```bash
# Generate HTML coverage report
pytest --cov=api --cov=embedder --cov=rag --cov-report=html

# View report
open htmlcov/index.html

# Terminal coverage report
pytest --cov=api --cov-report=term-missing

# Fail build if coverage below threshold
pytest --cov=api --cov-fail-under=80
```

### Coverage Best Practices

1. **Don't chase 100%**: Focus on critical paths, not trivial code
2. **Test behavior, not coverage**: High coverage doesn't mean good tests
3. **Exclude infrastructure**: Don't count generated code, config files
4. **Review uncovered lines**: Understand why code isn't tested
5. **Use coverage as guide**: Identify missing test cases

## TDD Workflow

### Red-Green-Refactor Cycle

```
┌─────────────┐
│  1. Write   │
│  Failing    │──┐
│    Test     │  │
└─────────────┘  │
                 ▼
┌─────────────┐  ┌─────────────┐
│  3. Refactor│  │  2. Write   │
│     Code    │◄─┤  Minimum    │
│             │  │    Code     │
└─────────────┘  └─────────────┘
```

### Step-by-Step TDD Process

#### 1. Write a Failing Test (Red)

```python
# embedder/tests/unit/test_chunker.py
def test_chunk_text_with_overlap():
    """Test text chunking with overlap."""
    text = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    config = ChunkingConfig(chunk_size=10, overlap=3)

    chunks = chunk_text(text, config)

    # Expected: ['ABCDEFGHIJ', 'HIJKLMNOPQ', 'PQRSTUVWXY', 'XYZ']
    assert len(chunks) == 4
    assert chunks[0] == "ABCDEFGHIJ"
```

Run test:
```bash
pytest embedder/tests/unit/test_chunker.py::test_chunk_text_with_overlap -v
# FAILED - NameError: name 'chunk_text' is not defined
```

#### 2. Write Minimum Code to Pass (Green)

```python
# embedder/domain/chunker.py
from embedder.domain.models import ChunkingConfig

def chunk_text(text: str, config: ChunkingConfig) -> list[str]:
    """Chunk text with overlap."""
    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):
        end = min(start + config.chunk_size, len(text))
        chunks.append(text[start:end])
        start = end - config.overlap if end < len(text) else end

    return chunks
```

Run test:
```bash
pytest embedder/tests/unit/test_chunker.py::test_chunk_text_with_overlap -v
# PASSED
```

#### 3. Refactor (Clean)

```python
# embedder/domain/chunker.py
from embedder.domain.models import ChunkingConfig

def chunk_text(text: str, config: ChunkingConfig) -> list[str]:
    """
    Chunk text into overlapping segments.

    Args:
        text: Input text to chunk
        config: Chunking configuration (size and overlap)

    Returns:
        List of text chunks with specified overlap

    Example:
        >>> config = ChunkingConfig(chunk_size=10, overlap=2)
        >>> chunk_text("Hello World!", config)
        ['Hello Worl', 'rld!']
    """
    if not text:
        return []

    chunks = []
    position = 0

    while position < len(text):
        chunk_end = min(position + config.chunk_size, len(text))
        chunks.append(text[position:chunk_end])

        # Move to next position with overlap
        # Don't overlap if we reached the end
        if chunk_end < len(text):
            position = chunk_end - config.overlap
        else:
            break

    return chunks
```

Run tests again to ensure refactoring didn't break anything:
```bash
pytest embedder/tests/unit/test_chunker.py -v
# All tests PASSED
```

### TDD Best Practices

1. **Test First**: Always write test before implementation
2. **Small Steps**: One test at a time, small increments
3. **Run Frequently**: Run tests after every change
4. **Keep Tests Green**: Don't move forward with failing tests
5. **Refactor Confidently**: Tests provide safety net
6. **Test Names**: Use descriptive names that explain behavior

## How to Run Tests

### Quick Reference

```bash
# Run all tests
make test

# Run unit tests only
pytest api/tests/test_*.py embedder/tests/unit/ rag/tests/unit/ -v

# Run integration tests
pytest api/tests/test_items.py embedder/tests/integration/ -v

# Run E2E tests
pytest tests/e2e/ -v

# Run specific test file
pytest api/tests/test_domain_models.py -v

# Run specific test
pytest api/tests/test_domain_models.py::test_item_creation_valid -v

# Run tests matching pattern
pytest -k "test_filter" -v

# Run with coverage
pytest --cov=api --cov-report=html

# Run in parallel (faster)
pytest -n auto

# Run with detailed output
pytest -vv --tb=short

# Stop on first failure
pytest -x

# Show print statements
pytest -s

# Run last failed tests
pytest --lf
```

### Test Organization

```
stream-lakehouse-rag/
├── api/
│   └── tests/
│       ├── __init__.py
│       ├── test_health.py          # Unit: handler tests
│       ├── test_items.py           # Integration: repository tests
│       └── test_domain_models.py   # Unit: domain tests
├── embedder/
│   └── tests/
│       ├── unit/
│       │   ├── test_chunker.py
│       │   ├── test_models.py
│       │   └── test_retry.py
│       └── integration/
│           └── test_process_event_usecase.py
├── rag/
│   └── tests/
│       └── unit/
│           ├── test_domain_models.py
│           └── test_services.py
└── tests/
    └── e2e/
        └── test_complete_workflow.py
```

## Testing Tools and Libraries

### Core Testing Stack

- **pytest**: Test framework
- **pytest-cov**: Coverage reporting
- **pytest-asyncio**: Async test support
- **pytest-mock**: Mocking utilities

### Additional Tools

- **faker**: Generate test data
- **freezegun**: Mock time/dates
- **responses**: Mock HTTP requests
- **testcontainers**: Manage Docker containers in tests
- **hypothesis**: Property-based testing

### Installation

```bash
# Development dependencies
pip install pytest pytest-cov pytest-asyncio pytest-mock
pip install faker freezegun responses testcontainers hypothesis
```

## Continuous Integration

### CI Pipeline

```yaml
# .github/workflows/test.yml (example)
name: Tests

on: [push, pull_request]

jobs:
  test:
    runs-on: ubuntu-latest

    steps:
      - uses: actions/checkout@v3

      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'

      - name: Install dependencies
        run: |
          pip install -r api/requirements.txt
          pip install pytest pytest-cov

      - name: Run unit tests
        run: pytest api/tests/ embedder/tests/unit/ --cov --cov-report=xml

      - name: Start services
        run: docker-compose up -d

      - name: Wait for services
        run: make health

      - name: Run integration tests
        run: pytest embedder/tests/integration/ -v

      - name: Run E2E tests
        run: pytest tests/e2e/ -v

      - name: Upload coverage
        uses: codecov/codecov-action@v3
```

## Related Documentation

- [TDD Pattern](./patterns/tdd.md) - Test-Driven Development principles
- [Architecture](./architecture.md) - System architecture overview
- [SOLID Principles](./patterns/solid.md) - Code design principles
- [Troubleshooting](./troubleshooting.md) - Debugging test failures
- [Contributing](../CONTRIBUTING.md) - Development workflow

---

**Version**: 1.0.0
**Last Updated**: 2025-10-19
**Maintained By**: Documentation Team
