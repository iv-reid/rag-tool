# Architectural Patterns Reference

Quick reference guide for the patterns implemented in this API service.

## Table of Contents
1. [Clean Architecture](#clean-architecture)
2. [Hexagonal Architecture (Ports & Adapters)](#hexagonal-architecture)
3. [Functional Core / Imperative Shell](#functional-core--imperative-shell)
4. [SOLID Principles](#solid-principles)
5. [Design Patterns](#design-patterns)
6. [Resilience Patterns](#resilience-patterns)

---

### Canonical project patterns and ops docs

This repository central patterns are in `docs/patterns/` and include:
- `solid.md` — SOLID principles applied to the project
- `tdd.md` — recommended testing approach
- `additional-patterns.md` — higher-level patterns (CQRS, event sourcing)
- `ops-and-reliability.md` — operational patterns for reliability, retries, DLQ, tracing (recommended)

Shared helper utilities are under `shared/` for cross-service reuse (e.g., `shared/retry.py`, `shared/tracing.py`).

---

## Clean Architecture

### Concept
Separate concerns into concentric layers with dependencies pointing inward.

### Implementation

```
┌─────────────────────────────────────┐
│     Frameworks & Drivers            │  app.py, FastAPI
│  ┌───────────────────────────────┐  │
│  │   Interface Adapters          │  │  handlers/, adapters/
│  │  ┌─────────────────────────┐  │  │
│  │  │   Application Logic     │  │  │  Use cases (future)
│  │  │  ┌───────────────────┐  │  │  │
│  │  │  │   Entities        │  │  │  │  domain/models.py
│  │  │  └───────────────────┘  │  │  │
│  │  └─────────────────────────┘  │  │
│  └───────────────────────────────┘  │
└─────────────────────────────────────┘
```

### Code Examples

**Domain (Innermost):**
```python
# domain/models.py - ZERO dependencies
@dataclass(frozen=True)
class Item:
    id: str
    path: str
    # Pure business logic only
```

**Ports (Interfaces):**
```python
# ports/repository.py
class ItemRepository(Protocol):
    def find_items(self, filter: ItemFilter) -> list[Item]:
        ...
```

**Adapters (Infrastructure):**
```python
# adapters/materialize_repository.py
class MaterializeRepository:
    def find_items(self, filter: ItemFilter) -> list[Item]:
        # Database-specific implementation
```

**Handlers (Interface Layer):**
```python
# handlers/items.py
@router.get("/items")
async def get_items(repository: ItemRepository = Depends()):
    # Orchestrate domain logic
```

---

## Hexagonal Architecture

### Concept
Core business logic surrounded by adapters for external systems.

### Diagram

```
         ┌─────────────────┐
         │   HTTP Client   │
         └────────┬────────┘
                  │
         ┌────────▼────────┐
         │  Handler (Port) │ ← Interface
         └────────┬────────┘
                  │
    ┌─────────────▼─────────────┐
    │    Domain Logic (Core)    │
    │   - Items                 │
    │   - Pages                 │
    │   - Filters               │
    └─────────────┬─────────────┘
                  │
         ┌────────▼────────┐
         │Repository (Port)│ ← Interface
         └────────┬────────┘
                  │
         ┌────────▼────────┐
         │ Materialize     │ ← Adapter
         │ (PostgreSQL)    │
         └─────────────────┘
```

### Benefits
- Testable: Replace adapters with mocks
- Flexible: Swap databases without changing core
- Clear boundaries: Know where to put code

---

## Functional Core / Imperative Shell

### Concept
Separate pure logic (functional) from I/O operations (imperative).

### Functional Core

**Location:** `domain/`, `ports/`

**Characteristics:**
- Pure functions
- Immutable data
- No I/O
- Deterministic
- Easy to test

**Example:**
```python
@dataclass(frozen=True)
class ItemFilter:
    kind: str | None = None
    limit: int = 200

    def __post_init__(self) -> None:
        if self.limit < 1 or self.limit > 1000:
            raise ValueError("Limit must be between 1 and 1000")
```

### Imperative Shell

**Location:** `adapters/`, `handlers/`, `app.py`

**Characteristics:**
- All I/O operations
- Side effects
- Error handling
- Coordinates pure logic

**Example:**
```python
def find_items(self, filter: ItemFilter) -> list[Item]:
    # I/O: Database query
    rows = self._execute_query(sql, params)
    # Call pure function: mapping
    return [self._map_to_item(row) for row in rows]
```

### Benefits
- Core logic is 100% testable without mocks
- Side effects isolated and controlled
- Clear separation of concerns

---

## SOLID Principles

### Single Responsibility Principle (SRP)

**Definition:** A class should have one reason to change.

**Example:**
```python
# Good: Single responsibility
class MaterializeRepository:
    """ONLY handles data access"""
    def find_items(self, filter: ItemFilter) -> list[Item]:
        pass

# Bad: Multiple responsibilities
class ItemService:
    """Handles data access AND business logic AND HTTP"""
    def get_items_as_json(self, kind: str) -> dict:
        pass  # Too many responsibilities
```

### Open/Closed Principle (OCP)

**Definition:** Open for extension, closed for modification.

**Example:**
```python
# Good: Extend through new implementations
class PostgresRepository:
    def find_items(self, filter: ItemFilter) -> list[Item]:
        # PostgreSQL implementation

class MaterializeRepository:
    def find_items(self, filter: ItemFilter) -> list[Item]:
        # Materialize implementation

# No need to modify existing code!
```

### Liskov Substitution Principle (LSP)

**Definition:** Subtypes must be substitutable for their base types.

**Example:**
```python
# Any repository implementation works the same
def get_items(repository: ItemRepository):
    items = repository.find_items(ItemFilter(kind="page"))
    # Works with MaterializeRepository, PostgresRepository, MockRepository
```

### Interface Segregation Principle (ISP)

**Definition:** Clients shouldn't depend on interfaces they don't use.

**Example:**
```python
# Good: Separate interfaces
class ItemRepository(Protocol):
    def find_items(self, filter: ItemFilter) -> list[Item]: ...

class PageRepository(Protocol):
    def find_pages(self, filter: PageFilter) -> list[Page]: ...

# Clients use only what they need
def get_pages(repo: PageRepository):  # Doesn't need ItemRepository
    return repo.find_pages(PageFilter())
```

### Dependency Inversion Principle (DIP)

**Definition:** Depend on abstractions, not concretions.

**Example:**
```python
# Good: Depend on abstraction
async def get_items(
    repository: ItemRepository = Depends()  # Protocol (abstraction)
):
    return repository.find_items(filter)

# Bad: Depend on concrete class
async def get_items(
    repository: MaterializeRepository = Depends()  # Concrete
):
    return repository.find_items(filter)
```

---

## Design Patterns

### Repository Pattern

**Purpose:** Encapsulate data access logic.

**Implementation:**
```python
class MaterializeRepository:
    def find_items(self, filter: ItemFilter) -> list[Item]:
        sql = "SELECT * FROM items_latest WHERE ..."
        rows = self._execute_query(sql)
        return [self._map_to_item(row) for row in rows]
```

**Benefits:**
- Isolate database logic
- Easy to swap data sources
- Testable with mocks

### Adapter Pattern

**Purpose:** Adapt one interface to another.

**Implementation:**
```python
# PostgreSQL API → Domain interface
class MaterializeRepository:
    """Adapts psycopg (PostgreSQL) to ItemRepository protocol"""

    def find_items(self, filter: ItemFilter) -> list[Item]:
        # Convert filter → SQL
        # Execute SQL → rows
        # Convert rows → domain models
```

### Strategy Pattern

**Purpose:** Encapsulate algorithms and make them interchangeable.

**Implementation:**
```python
# Different filtering strategies
filter1 = ItemFilter(kind="page")
filter2 = ItemFilter(path_prefix="/content")

# Same repository, different strategies
items1 = repository.find_items(filter1)
items2 = repository.find_items(filter2)
```

### Dependency Injection Pattern

**Purpose:** Provide dependencies from outside.

**Implementation:**
```python
# FastAPI dependency injection
def get_repository() -> MaterializeRepository:
    return _repository

@router.get("/items")
async def get_items(
    repository: MaterializeRepository = Depends(get_repository)
):
    # Repository injected by FastAPI
```

### Middleware Pattern

**Purpose:** Add cross-cutting concerns.

**Implementation:**
```python
class CorrelationIDMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        correlation_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        request.state.correlation_id = correlation_id
        response = await call_next(request)
        response.headers["X-Request-ID"] = correlation_id
        return response

app.add_middleware(CorrelationIDMiddleware)
```

---

## Resilience Patterns

### Connection Pool

**Purpose:** Reuse database connections for better performance.

**Implementation:**
```python
self._pool = ConnectionPool(
    conninfo=connection_string,
    min_size=2,
    max_size=10,
    timeout=30.0,
)

with self._pool.getconn() as conn:
    # Use connection
    pass
# Automatically returned to pool
```

**Benefits:**
- Reduced connection overhead
- Better resource utilization
- Handles concurrent requests

### Error Translation

**Purpose:** Translate infrastructure errors to domain errors.

**Implementation:**
```python
try:
    cursor.execute(sql)
except psycopg.OperationalError as e:
    raise ConnectionError(f"Database unreachable: {e}", cause=e)
except psycopg.Error as e:
    raise QueryError(f"Query failed: {e}", cause=e)
```

**Benefits:**
- Domain stays independent of infrastructure
- Consistent error handling
- Easier to test

### Correlation IDs

**Purpose:** Track requests across systems.

**Implementation:**
```python
# Middleware adds correlation ID
correlation_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
request.state.correlation_id = correlation_id

# Used in logging
logger.info("Request started", extra={"correlation_id": correlation_id})

# Returned in response
response.headers["X-Request-ID"] = correlation_id
```

**Benefits:**
- Trace requests across microservices
- Debug distributed systems
- Correlate logs

### Health Checks

**Purpose:** Verify service health for orchestrators.

**Implementation:**
```python
@router.get("/health")
async def health_check(repository: MaterializeRepository):
    db_healthy = repository.health_check()
    if not db_healthy:
        raise HTTPException(status_code=503, detail="Database unhealthy")
    return {"status": "healthy"}
```

**Benefits:**
- Load balancers know when to route traffic
- Kubernetes knows when pod is ready
- Early failure detection

---

## Pattern Selection Guide

### When to Use Each Pattern

**Repository Pattern:**
- ✅ Need to abstract data access
- ✅ Want to swap data sources
- ✅ Need testability

**Adapter Pattern:**
- ✅ Integrating external systems
- ✅ Need to adapt interfaces
- ✅ Want to isolate infrastructure

**Dependency Injection:**
- ✅ Need testability
- ✅ Want loose coupling
- ✅ Multiple implementations

**Connection Pool:**
- ✅ Database access
- ✅ High concurrency
- ✅ Resource limits

**Middleware:**
- ✅ Cross-cutting concerns (logging, auth)
- ✅ Apply to all requests
- ✅ Modify request/response

### Anti-Patterns to Avoid

**God Object:**
```python
# Bad: Does everything
class ItemService:
    def get_items_from_db_and_return_json(self): ...
```

**Tight Coupling:**
```python
# Bad: Directly depends on concrete class
def handler():
    repo = MaterializeRepository(...)
    # Handler tightly coupled to Materialize
```

**Leaky Abstractions:**
```python
# Bad: Domain knows about database
@dataclass
class Item:
    id: str
    _db_connection: psycopg.Connection  # Database leaking into domain!
```

---

## References

- [Clean Architecture (Robert C. Martin)](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [Hexagonal Architecture (Alistair Cockburn)](https://alistair.cockburn.us/hexagonal-architecture/)
- [SOLID Principles](https://en.wikipedia.org/wiki/SOLID)
- [Functional Core, Imperative Shell](https://www.destroyallsoftware.com/screencasts/catalog/functional-core-imperative-shell)
- [Repository Pattern](https://martinfowler.com/eaaCatalog/repository.html)
