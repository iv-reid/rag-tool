# API Service - Clean Architecture Implementation

Production-ready REST API service for querying materialized views from the stream lakehouse, following Clean Architecture and Hexagonal Architecture patterns.

## Architecture Overview

### Layered Structure (Onion Architecture)

```
┌─────────────────────────────────────────┐
│          Handlers (HTTP Layer)          │  ← FastAPI routes
├─────────────────────────────────────────┤
│     Adapters (Infrastructure Layer)     │  ← Database, External Services
├─────────────────────────────────────────┤
│        Ports (Interface Layer)          │  ← Abstract contracts (Protocols)
├─────────────────────────────────────────┤
│        Domain (Business Logic)          │  ← Pure business entities
└─────────────────────────────────────────┘
```

### Directory Structure

```
api/
├── domain/                 # Pure business logic (NO I/O)
│   └── models.py          # Domain entities: Item, Page, Filters
├── ports/                 # Abstract interfaces
│   └── repository.py      # Repository protocols & exceptions
├── adapters/              # Concrete implementations
│   └── materialize_repository.py  # PostgreSQL/Materialize adapter
├── handlers/              # HTTP request handlers
│   ├── health.py          # Health check endpoint
│   ├── items.py           # Items endpoint
│   └── pages.py           # Pages endpoint
├── tests/                 # Comprehensive test suite
│   ├── test_domain_models.py
│   ├── test_health.py
│   └── test_items.py
├── app.py                 # FastAPI application with DI
├── requirements.txt       # Dependencies
├── Dockerfile             # Multi-stage production build
├── mypy.ini              # Strict type checking config
└── pyproject.toml        # Tool configuration
```

## SOLID Principles Applied

### Single Responsibility Principle (SRP)
- Each handler manages one endpoint concern
- Repository handles only data access
- Domain models contain only business logic

### Open/Closed Principle (OCP)
- New repositories can be added without modifying existing code
- Filters are extensible through composition

### Liskov Substitution Principle (LSP)
- Any repository implementation can replace MaterializeRepository
- Mock repositories in tests are fully substitutable

### Interface Segregation Principle (ISP)
- Separate protocols for ItemRepository and PageRepository
- Clients depend only on methods they use

### Dependency Inversion Principle (DIP)
- Handlers depend on abstract Repository protocols, not concrete implementations
- Dependency injection through FastAPI's Depends()

## Hexagonal Architecture (Ports & Adapters)

### Ports (Interfaces)
- `ItemRepository` - Abstract interface for item queries
- `PageRepository` - Abstract interface for page queries
- `RepositoryError` - Domain-level exception hierarchy

### Adapters (Implementations)
- `MaterializeRepository` - PostgreSQL/Materialize concrete adapter
- Connection pooling for performance
- Error translation to domain exceptions

### Functional Core / Imperative Shell

**Functional Core (domain/, ports/)**
- Pure functions and immutable data structures
- No I/O operations
- Strict mypy type checking
- 100% testable without mocks

**Imperative Shell (adapters/, handlers/)**
- Handles all I/O and side effects
- Coordinates domain logic
- Error handling and resilience patterns

## API Endpoints

### GET /health
Health check endpoint verifying service and database connectivity.

**Response:**
```json
{
  "status": "healthy",
  "service": "api",
  "database": "healthy"
}
```

### GET /items
Retrieve items with optional filtering.

**Query Parameters:**
- `kind` (optional): Filter by item kind (e.g., "page", "folder")
- `path_prefix` (optional): Filter by path prefix (e.g., "/content")
- `limit` (optional, default=200): Maximum results (1-1000)

**Response:**
```json
{
  "items": [
    {
      "id": "home",
      "parent_id": "root",
      "path": "/content/home",
      "kind": "page",
      "metadata": {"title": "Home", "lang": "en"},
      "payload": {"body": "<h1>Welcome</h1>"},
      "version": 1,
      "ts": "2025-10-19T12:00:00"
    }
  ],
  "count": 1,
  "filters": {
    "kind": "page",
    "path_prefix": "/content",
    "limit": 200
  }
}
```

### GET /pages
Retrieve pages with optional filtering.

**Query Parameters:**
- `path_prefix` (optional): Filter by path prefix
- `lang` (optional): Filter by language code (e.g., "en", "es")
- `limit` (optional, default=200): Maximum results (1-1000)

**Response:**
```json
{
  "pages": [
    {
      "id": "home",
      "path": "/content/home",
      "title": "Home Page",
      "lang": "en",
      "body_html": "<h1>Welcome</h1>",
      "version": 1,
      "ts": "2025-10-19T12:00:00"
    }
  ],
  "count": 1,
  "filters": {
    "path_prefix": "/content",
    "lang": "en",
    "limit": 200
  }
}
```

## Running Locally

### Prerequisites
- Python 3.11+
- PostgreSQL/Materialize database
- Environment variables configured

### Setup

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Configure environment:**
```bash
export DATABASE_URL="postgresql://materialize@localhost:6875/materialize"
export LOG_LEVEL="INFO"
```

3. **Run the service:**
```bash
uvicorn app:app --host 0.0.0.0 --port 8000 --reload
```

4. **Access API documentation:**
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## Running with Docker

### Build image:
```bash
docker build -t api-service .
```

### Run container:
```bash
docker run -p 8000:8000 \
  -e DATABASE_URL="postgresql://materialize@host.docker.internal:6875/materialize" \
  api-service
```

## Testing

### Run all tests:
```bash
pytest
```

### Run with coverage:
```bash
pytest --cov=api --cov-report=html
```

### Run specific test file:
```bash
pytest tests/test_domain_models.py -v
```

### Run type checking:
```bash
mypy domain/ ports/
```

### Run linting:
```bash
ruff check .
black --check .
```

### Run security scan:
```bash
bandit -r . -ll
pip-audit
```

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `DATABASE_URL` | PostgreSQL connection string | `postgresql://materialize@materialize:6875/materialize` |
| `MIN_DB_CONNECTIONS` | Minimum connection pool size | `2` |
| `MAX_DB_CONNECTIONS` | Maximum connection pool size | `10` |
| `DB_TIMEOUT` | Database connection timeout (seconds) | `30.0` |
| `LOG_LEVEL` | Logging level (DEBUG, INFO, WARN, ERROR) | `INFO` |
| `SERVICE_NAME` | Service identifier for logs | `api` |

## Resilience Patterns

### Connection Pooling
- Maintains a pool of database connections (2-10 connections)
- Reduces connection overhead
- Handles connection failures gracefully

### Error Handling
- Domain-level exception hierarchy
- Proper error translation at boundaries
- Structured error responses with correlation IDs

### Observability
- Correlation ID middleware (X-Request-ID)
- Structured JSON logging
- OpenTelemetry tracing hooks (ready for integration)
- Request/response logging

### Health Checks
- Liveness and readiness probes
- Database connectivity verification
- Graceful degradation

## Type Safety

### Strict mypy Configuration
- Enforced on domain and ports layers
- Prevents `Any` types in core business logic
- Catches errors at development time

### Run type checking:
```bash
mypy --strict domain/ ports/
```

## Performance Characteristics

- **Connection Pooling:** 2-10 concurrent connections
- **Query Timeout:** 30 seconds default
- **Max Request Size:** Unlimited (configure in production)
- **Expected Latency:** p95 < 100ms for typical queries

## Production Readiness

### Security
- Non-root user in Docker
- Parameterized queries (SQL injection prevention)
- Input validation at all boundaries
- Security scanning with bandit

### Monitoring
- Health check endpoint for load balancers
- Structured logging for log aggregation
- Correlation IDs for request tracing
- Ready for OpenTelemetry integration

### Scalability
- Stateless design (scales horizontally)
- Connection pooling
- No in-memory state

## Design Decisions

### Why Protocols over ABCs?
- Structural typing is more flexible
- Easier to create test doubles
- Better for duck typing scenarios

### Why Immutable Domain Models?
- Thread-safe by default
- Prevents accidental mutations
- Clearer data flow

### Why Connection Pool?
- Reduces connection overhead
- Better resource utilization
- Handles concurrent requests efficiently

### Why Separate Item and Page Repositories?
- Interface Segregation Principle
- Clients depend only on what they need
- Easier to test and maintain

## Contributing

1. Write tests first (TDD)
2. Ensure mypy passes with --strict
3. Run full test suite
4. Check code formatting (black, ruff)
5. Run security scans

## License

MIT License - See LICENSE file for details
