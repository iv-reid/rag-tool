# Clean Architecture - Layer Boundaries

## Dependency Rule Visualization

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                       │
│   OUTER LAYER - Infrastructure & Frameworks                          │
│   ├── FastAPI (app.py)                                              │
│   ├── Pydantic DTOs (AskRequest, AskResponse)                       │
│   ├── Docker, uvicorn                                               │
│   └── HTTP, JSON serialization                                      │
│                                                                       │
│   ┌───────────────────────────────────────────────────────────────┐ │
│   │                                                                 │ │
│   │  ADAPTER LAYER - External System Implementations               │ │
│   │  ├── MaterializeRepository (PostgreSQL wire)                   │ │
│   │  ├── QdrantVectorStore (HTTP REST API)                         │ │
│   │  ├── OllamaClient (HTTP + resilience)                          │ │
│   │  ├── SentenceTransformerEmbedder (ML model)                    │ │
│   │  └── Resilience utilities (CircuitBreaker, Retry)              │ │
│   │                                                                 │ │
│   │  ┌──────────────────────────────────────────────────────────┐ │ │
│   │  │                                                            │ │ │
│   │  │  PORT LAYER - Abstract Interfaces (Protocols)             │ │ │
│   │  │  ├── ItemRepository (Protocol)                            │ │ │
│   │  │  ├── VectorStore (Protocol)                               │ │ │
│   │  │  ├── LLMClient (Protocol)                                 │ │ │
│   │  │  └── Embedder (Protocol)                                  │ │ │
│   │  │                                                            │ │ │
│   │  │  ┌────────────────────────────────────────────────────┐  │ │ │
│   │  │  │                                                      │  │ │ │
│   │  │  │  SERVICE LAYER - Application Business Logic         │  │ │ │
│   │  │  │  ├── RetrievalService                               │  │ │ │
│   │  │  │  │   └── Coordinates retrieval + ACL filtering      │  │ │ │
│   │  │  │  ├── GenerationService                              │  │ │ │
│   │  │  │  │   └── Composes prompts + calls LLM               │  │ │ │
│   │  │  │  └── RAGOrchestrator (Facade)                       │  │ │ │
│   │  │  │      └── Coordinates full RAG pipeline              │  │ │ │
│   │  │  │                                                      │  │ │ │
│   │  │  │  ┌──────────────────────────────────────────────┐  │  │ │ │
│   │  │  │  │                                                │  │  │ │ │
│   │  │  │  │  DOMAIN LAYER - Pure Business Logic           │  │  │ │ │
│   │  │  │  │  ├── Query (Value Object)                     │  │  │ │ │
│   │  │  │  │  ├── DocumentChunk (Value Object)             │  │  │ │ │
│   │  │  │  │  ├── ItemMetadata (Value Object)              │  │  │ │ │
│   │  │  │  │  ├── Source (Value Object)                    │  │  │ │ │
│   │  │  │  │  ├── RAGResponse (Entity)                     │  │  │ │ │
│   │  │  │  │  └── Domain Errors (Exceptions)               │  │  │ │ │
│   │  │  │  │                                                │  │  │ │ │
│   │  │  │  │  🚫 NO EXTERNAL DEPENDENCIES                  │  │  │ │ │
│   │  │  │  │  ✅ Pure Python + dataclasses                 │  │  │ │ │
│   │  │  │  │  ✅ Frozen (immutable)                        │  │  │ │ │
│   │  │  │  │  ✅ 100% typed (strict mypy)                  │  │  │ │ │
│   │  │  │  │                                                │  │  │ │ │
│   │  │  │  └────────────────────────────────────────────────┘  │  │ │ │
│   │  │  │                                                      │  │ │ │
│   │  │  └──────────────────────────────────────────────────────┘  │ │ │
│   │  │                                                            │ │ │
│   │  └────────────────────────────────────────────────────────────┘ │ │
│   │                                                                 │ │
│   └─────────────────────────────────────────────────────────────────┘ │
│                                                                       │
└───────────────────────────────────────────────────────────────────────┘

           ← Dependencies point INWARD (Dependency Inversion) ←
```

## Forbidden Imports in Domain Layer

```python
# ❌ FORBIDDEN in domain/
import fastapi           # Framework dependency
import psycopg          # Database driver
import qdrant_client    # Vector store
import httpx            # HTTP client
import asyncio          # I/O library (use in adapters only)
from pydantic import *  # Framework (use at boundary only)

# ✅ ALLOWED in domain/
from dataclasses import dataclass, field
from typing import Protocol, Any
from enum import Enum
```

## Import Policy Enforcement

### Domain Layer (domain/)
```python
# ✅ Good - Pure Python
from dataclasses import dataclass
from typing import Optional, List

@dataclass(frozen=True)
class Query:
    text: str
    kind: Optional[str] = None
```

### Port Layer (ports/)
```python
# ✅ Good - Only typing imports
from typing import Protocol

class VectorStore(Protocol):
    async def search(...) -> list[DocumentChunk]: ...
```

### Service Layer (services/)
```python
# ✅ Good - Imports from domain and ports
from rag.domain.models import Query, DocumentChunk
from rag.ports.vector_store import VectorStore
from rag.ports.repository import ItemRepository

class RetrievalService:
    def __init__(
        self,
        vector_store: VectorStore,  # Depends on port, not adapter
        repository: ItemRepository,
    ) -> None:
        self._vector_store = vector_store
        self._repository = repository
```

### Adapter Layer (adapters/)
```python
# ✅ Good - Imports external libs + implements ports
import httpx
from qdrant_client import AsyncQdrantClient

from rag.ports.llm_client import LLMClient  # Implements port
from rag.domain.errors import GenerationError

class OllamaClient:  # Implements LLMClient protocol
    def __init__(self, base_url: str) -> None:
        self._client = httpx.AsyncClient()
```

## Dependency Flow

```
┌──────────┐
│   API    │  Depends on: Services
└────┬─────┘
     │
     ▼
┌──────────┐
│ Adapters │  Depends on: Ports, Domain
└────┬─────┘
     │
     ▼
┌──────────┐
│  Ports   │  Depends on: Domain (types only)
└────┬─────┘
     │
     ▼
┌──────────┐
│ Services │  Depends on: Ports, Domain
└────┬─────┘
     │
     ▼
┌──────────┐
│  Domain  │  Depends on: NOTHING (pure)
└──────────┘
```

## Layer Characteristics

### Domain Layer ⚫
- **Purpose**: Business rules and entities
- **Dependencies**: ZERO external
- **Testing**: Pure unit tests, no mocks
- **Type Safety**: 100%, strict mypy
- **Mutability**: Immutable (frozen dataclasses)
- **Example**: `Query`, `DocumentChunk`, `RAGResponse`

### Port Layer 🔵
- **Purpose**: Define contracts for external dependencies
- **Dependencies**: Domain types only
- **Testing**: Contract tests
- **Type Safety**: 100%, strict mypy
- **Pattern**: Protocol (structural typing)
- **Example**: `VectorStore`, `LLMClient`

### Service Layer 🟢
- **Purpose**: Application business logic
- **Dependencies**: Domain, Ports
- **Testing**: Unit tests with mocked ports
- **Type Safety**: 100%, strict mypy
- **Pattern**: Dependency Injection
- **Example**: `RetrievalService`, `GenerationService`

### Adapter Layer 🟡
- **Purpose**: Implement ports for external systems
- **Dependencies**: Domain, Ports, External libs
- **Testing**: Integration tests
- **Type Safety**: Typed, lenient on external libs
- **Pattern**: Adapter pattern
- **Example**: `QdrantVectorStore`, `OllamaClient`

### API Layer 🔴
- **Purpose**: HTTP interface
- **Dependencies**: Services, Domain (for mapping)
- **Testing**: Contract/E2E tests
- **Type Safety**: Pydantic DTOs
- **Pattern**: Facade, DTO mapping
- **Example**: `app.py`, `AskRequest`, `AskResponse`

## SOLID Principles Mapping

### Single Responsibility (SRP)
```
RetrievalService    → Only responsible for document retrieval
GenerationService   → Only responsible for answer generation
RAGOrchestrator     → Only responsible for pipeline coordination
```

### Open/Closed (OCP)
```
Services are CLOSED for modification (stable interfaces)
Services are OPEN for extension (new adapters)

Example: Add OpenAIClient without changing GenerationService
```

### Liskov Substitution (LSP)
```
OllamaClient can be replaced with OpenAIClient
QdrantVectorStore can be replaced with PgVectorStore
Both implement the same protocol → Services work unchanged
```

### Interface Segregation (ISP)
```
VectorStore has only search() method
LLMClient has only generate() method
ItemRepository has only get_accessible_item_ids() method

Clients don't depend on methods they don't use
```

### Dependency Inversion (DIP)
```
High-level: RetrievalService
Low-level: QdrantVectorStore

RetrievalService depends on VectorStore (abstraction)
QdrantVectorStore implements VectorStore
Dependency points from low-level to high-level
```

## Test Strategy by Layer

### Domain Tests
```python
# Pure tests - No mocks needed
def test_query_validation():
    with pytest.raises(ValueError):
        Query(text="")  # Should fail

def test_chunk_citation():
    chunk = DocumentChunk(...)
    assert chunk.citation() == "[item:0]"
```

### Service Tests
```python
# Mock ports using unittest.mock
@pytest.mark.asyncio
async def test_retrieval_with_acl():
    mock_vector_store = Mock()
    mock_repository = Mock()

    service = RetrievalService(
        vector_store=mock_vector_store,
        repository=mock_repository,
        embedder=mock_embedder
    )

    results = await service.retrieve(query)
    assert len(results) == 5
```

### Adapter Tests
```python
# Integration tests with real services
@pytest.mark.integration
async def test_qdrant_search():
    vector_store = QdrantVectorStore(url="http://localhost:6333")
    results = await vector_store.search(vector=[0.1]*384, top_k=5)
    assert all(isinstance(r, DocumentChunk) for r in results)
```

### API Tests
```python
# Contract tests with TestClient
def test_ask_endpoint():
    response = client.post("/ask", json={
        "qtext": "test",
        "kind": "page",
        "k": 5
    })
    assert response.status_code == 200
    assert "answer" in response.json()
```

## Benefits of This Architecture

### 1. Testability
- Domain: Pure unit tests
- Services: Mockable dependencies
- Adapters: Swappable implementations

### 2. Maintainability
- Clear boundaries
- Single responsibility
- Easy to locate bugs

### 3. Flexibility
- Swap adapters without changing services
- Add new features by extending, not modifying

### 4. Type Safety
- Compile-time error detection
- IDE autocomplete
- Refactoring safety

### 5. Independent Deployment
- Services can be extracted to microservices
- Adapters can be replaced independently
- Domain remains stable

---

**Key Takeaway**: Dependencies point INWARD. The domain is pure and stable. Everything else is a plugin.
