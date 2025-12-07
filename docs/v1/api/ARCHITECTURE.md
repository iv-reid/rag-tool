# API Service Architecture

## Clean Architecture Implementation

This service implements Clean Architecture (also known as Hexagonal Architecture or Ports and Adapters) with strict adherence to SOLID principles and Functional Core/Imperative Shell patterns.

## Architectural Layers

### Layer 1: Domain (Innermost - Pure Business Logic)

**Location:** `domain/models.py`

**Responsibilities:**
- Define core business entities (Item, Page)
- Define value objects (ItemFilter, PageFilter)
- Enforce business invariants and validation rules
- NO external dependencies
- NO I/O operations
- 100% pure functions

**Key Characteristics:**
- Immutable dataclasses (frozen=True)
- Validation in `__post_init__`
- Type-safe with strict mypy compliance
- Zero dependencies on frameworks or libraries

**Example:**
```python
@dataclass(frozen=True)
class Item:
    id: str
    path: str
    kind: str
    # ...

    def __post_init__(self) -> None:
        if not self.path.startswith('/'):
            raise ValueError("Item path must start with '/'")
```

### Layer 2: Ports (Interfaces)

**Location:** `ports/repository.py`

**Responsibilities:**
- Define abstract interfaces (Protocols)
- Define domain-level exceptions
- Establish contracts between layers
- NO concrete implementations

**Key Characteristics:**
- Uses Protocol for structural typing
- Defines clear method signatures
- Exception hierarchy for error handling

**Example:**
```python
class ItemRepository(Protocol):
    def find_items(self, filter_criteria: ItemFilter) -> list[Item]:
        ...

    def health_check(self) -> bool:
        ...
```

### Layer 3: Adapters (Infrastructure)

**Location:** `adapters/materialize_repository.py`

**Responsibilities:**
- Implement port interfaces
- Handle database connections
- Translate between database rows and domain models
- Implement resilience patterns (connection pooling, retries)

**Key Characteristics:**
- Concrete implementation of repository protocols
- Connection pooling with psycopg-pool
- Error handling and translation to domain exceptions
- Database-specific logic isolated here

**Design Patterns Used:**
- Adapter Pattern: Adapts PostgreSQL to domain interface
- Repository Pattern: Abstracts data access
- Connection Pool: Performance optimization

### Layer 4: Handlers (Application Layer)

**Location:** `handlers/*.py`

**Responsibilities:**
- Handle HTTP requests/responses
- Validate query parameters
- Map domain models to API responses
- Orchestrate use cases

**Key Characteristics:**
- FastAPI route handlers
- Request validation with Pydantic
- Error handling with proper HTTP status codes
- Single Responsibility: One endpoint per file

**Example:**
```python
@router.get("/items")
async def get_items(
    kind: str | None = Query(None),
    repository: MaterializeRepository = Depends(),
) -> dict[str, Any]:
    filter_criteria = ItemFilter(kind=kind)
    items = repository.find_items(filter_criteria)
    return {"items": [_item_to_response(item) for item in items]}
```

### Layer 5: Application Entry Point

**Location:** `app.py`

**Responsibilities:**
- Initialize FastAPI application
- Configure dependency injection
- Setup middleware (logging, correlation IDs)
- Manage application lifecycle (startup/shutdown)
- Register routes

**Key Characteristics:**
- Lifespan context manager for resource management
- Global exception handlers
- Middleware for cross-cutting concerns
- Configuration from environment variables

## Dependency Flow

```
Handlers → Ports ← Adapters
   ↓         ↓
   └──> Domain ←──┘
```

**Rule:** Dependencies point inward. Domain has zero dependencies.

## SOLID Principles Applied

### 1. Single Responsibility Principle (SRP)

Each component has one reason to change:

- **Domain models:** Business logic changes
- **Repository:** Data access strategy changes
- **Handlers:** API contract changes
- **App:** Infrastructure configuration changes

### 2. Open/Closed Principle (OCP)

System is open for extension, closed for modification:

- Add new repositories without changing domain
- Add new endpoints without changing existing handlers
- Extend filters without breaking existing code

### 3. Liskov Substitution Principle (LSP)

Any implementation can replace the interface:

- Mock repositories in tests
- Swap MaterializeRepository for PostgresRepository
- Replace with in-memory repository for testing

### 4. Interface Segregation Principle (ISP)

Clients depend only on methods they use:

- Separate `ItemRepository` and `PageRepository` protocols
- Health check as separate concern
- Handlers import only what they need

### 5. Dependency Inversion Principle (DIP)

High-level modules don't depend on low-level modules:

- Handlers depend on Repository protocol (abstraction)
- Domain is completely independent
- FastAPI dependency injection inverts control

## Functional Core / Imperative Shell

### Functional Core (domain/ + ports/)

**Characteristics:**
- Pure functions only
- Immutable data structures
- No I/O operations
- Deterministic behavior
- Easy to test (no mocks needed)

**Strict Type Checking:**
```ini
[mypy-api.domain.*]
disallow_any_unimported = True
disallow_any_generics = True
```

### Imperative Shell (adapters/ + handlers/ + app.py)

**Characteristics:**
- All I/O operations happen here
- Side effects isolated
- Error handling and retries
- Coordinates functional core
- Tests use mocks/stubs

## Data Flow

### Request Flow (Read Path)

```
1. HTTP Request → Handler
2. Handler creates Filter (domain model)
3. Handler calls Repository.find_items(filter)
4. Repository queries database
5. Repository maps rows → Domain models
6. Handler maps Domain models → Response DTOs
7. FastAPI serializes to JSON
8. HTTP Response ← Client
```

### Dependency Injection Flow

```
1. App startup: Initialize MaterializeRepository
2. Store in global variable
3. FastAPI Depends() calls get_repository()
4. get_repository() returns singleton
5. FastAPI injects into handler parameter
6. Handler uses repository interface
```

## Error Handling Strategy

### Layer-Specific Errors

**Domain Layer:**
- Raises `ValueError` for validation failures
- Caught at handler layer → 400 Bad Request

**Repository Layer:**
- Raises `RepositoryError` hierarchy
- `ConnectionError`: Database unreachable
- `QueryError`: SQL execution failed
- `DataMappingError`: Invalid data format

**Handler Layer:**
- Catches domain exceptions → 400
- Catches repository exceptions → 500
- Global exception handler catches all → 500

### Error Translation

```python
# Repository translates infrastructure errors to domain errors
try:
    cursor.execute(sql)
except psycopg.Error as e:
    raise QueryError(f"Query failed: {e}", cause=e)

# Handler translates domain errors to HTTP errors
try:
    items = repository.find_items(filter)
except RepositoryError:
    raise HTTPException(status_code=500)
```

## Observability

### Correlation IDs

Every request gets a unique ID:
- Extracted from `X-Request-ID` header
- Generated if not provided
- Added to all log messages
- Included in error responses
- Propagated to database queries (future)

### Structured Logging

```json
{
  "timestamp": "2025-10-19T12:00:00",
  "level": "INFO",
  "logger": "api.handlers.items",
  "message": "Fetching items: kind=page, limit=200",
  "correlation_id": "abc-123"
}
```

### Health Checks

- Application health: Service is running
- Database health: Connection pool has connections
- Used by load balancers and orchestrators

## Testing Strategy

### Unit Tests (domain/)

Test pure business logic:
- No mocks needed
- Fast execution
- High coverage requirement (>90%)

```python
def test_item_validates_path():
    with pytest.raises(ValueError):
        Item(id="1", path="invalid", ...)
```

### Integration Tests (adapters/)

Test with real database:
- Docker container for Materialize
- Actual SQL queries
- Connection pool behavior

### Contract Tests (handlers/)

Test HTTP interface:
- Mock repository
- Test request/response formats
- Test error scenarios

## Design Decisions

### Q: Why Protocols instead of Abstract Base Classes?

**A:** Structural typing advantages:
- More Pythonic (duck typing)
- Easier test doubles
- No inheritance required
- Better for gradual typing

### Q: Why immutable domain models?

**A:** Safety and clarity:
- Thread-safe by default
- Prevents accidental mutations
- Clear data flow (no hidden state changes)
- Easier to reason about

### Q: Why separate Item and Page repositories?

**A:** Interface Segregation Principle:
- Handlers that only need pages don't depend on item methods
- Easier to maintain and test
- More flexible for future changes

### Q: Why connection pooling?

**A:** Performance and reliability:
- Reduces connection overhead
- Handles concurrent requests
- Graceful degradation under load
- Resource limits

### Q: Why dependency injection over singletons?

**A:** Testability and flexibility:
- Easy to inject mocks in tests
- No global state
- Clear dependencies
- Inversion of control

## Performance Considerations

### Connection Pooling

- Min connections: 2 (always ready)
- Max connections: 10 (prevent overload)
- Timeout: 30s (fail fast)
- Reuse: Connections returned to pool

### Query Optimization

- Parameterized queries (no SQL injection)
- LIMIT clause prevents unbounded results
- Indexes on path, kind columns (database level)
- Timestamp ordering with LIMIT

### Async/Await

- Handlers are `async def` for future async operations
- Repository is synchronous (psycopg3 connection pool)
- Can be converted to async with `asyncpg` if needed

## Security

### SQL Injection Prevention

- All queries use parameterized statements
- Never string concatenation
- psycopg handles escaping

### Input Validation

- Pydantic validates query parameters
- Domain models validate business rules
- Type hints catch errors at development time

### Least Privilege

- Docker container runs as non-root user
- Database user has minimal permissions
- No sensitive data in logs

## Future Enhancements

### Caching Layer

```python
class CachedRepository:
    def __init__(self, inner: ItemRepository, cache: Cache):
        self._inner = inner
        self._cache = cache

    def find_items(self, filter: ItemFilter) -> list[Item]:
        key = hash(filter)
        if cached := self._cache.get(key):
            return cached
        items = self._inner.find_items(filter)
        self._cache.set(key, items)
        return items
```

### Circuit Breaker

```python
@circuit_breaker(failure_threshold=5, timeout=60)
def find_items(self, filter: ItemFilter) -> list[Item]:
    # Existing implementation
```

### Distributed Tracing

- OpenTelemetry already in requirements
- Add instrumentation to all layers
- Trace queries to database
- Trace handler execution

### Read Replicas

```python
class ReplicatedRepository:
    def __init__(self, primary: str, replicas: list[str]):
        self._primary_pool = ConnectionPool(primary)
        self._replica_pools = [ConnectionPool(r) for r in replicas]

    def find_items(self, filter: ItemFilter) -> list[Item]:
        # Use random replica for reads
        pool = random.choice(self._replica_pools)
        # Implementation using replica pool
```

## References

- [Clean Architecture (Robert C. Martin)](https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html)
- [Hexagonal Architecture (Alistair Cockburn)](https://alistair.cockburn.us/hexagonal-architecture/)
- [Functional Core, Imperative Shell (Gary Bernhardt)](https://www.destroyallsoftware.com/screencasts/catalog/functional-core-imperative-shell)
- [SOLID Principles](https://en.wikipedia.org/wiki/SOLID)
