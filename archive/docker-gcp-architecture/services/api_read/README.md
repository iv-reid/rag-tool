# Read API Service

Query-side API for CQRS pattern in Agency OS.

## Overview

The Read API service provides optimized read endpoints that query Materialize materialized views. It implements the read side of the CQRS (Command Query Responsibility Segregation) pattern, separating read operations from write operations.

## Architecture

```
┌─────────────┐
│ Read API    │ ← FastAPI service (this)
└──────┬──────┘
       │
       ↓
┌──────────────┐
│ Materialize  │ ← Streaming SQL database
│ Views:       │
│ - mv_pipeline│
│ - mv_project_health
│ - mv_ar_aging│
│ - mv_client_portal
└──────────────┘
       ↑
       │
┌──────────────┐
│   Redpanda   │ ← Event stream
└──────────────┘
```

## Endpoints

### Pipeline (`/pipeline`)
- `GET /pipeline` - List sales pipeline opportunities with filters
- `GET /pipeline/stages` - Get list of all pipeline stages

### Projects (`/projects`)
- `GET /projects/{id}/health` - Get health metrics for a project
- `GET /projects` - List project health metrics

### Finance (`/finance`)
- `GET /finance/ar-aging` - Get AR aging report

### Clients (`/clients`)
- `GET /clients/{id}/portal` - Get client portal data
- `GET /clients/{id}/projects` - Get client's projects

## Features

- **Authorization**: Role-based access control (RBAC) with JWT authentication
- **Pagination**: All list endpoints support pagination
- **Filtering**: Query parameters for filtering results
- **Caching**: Optional Redis caching for frequently accessed data
- **Observability**: Structured logging, OpenTelemetry tracing, Prometheus metrics

## Running Locally

```bash
# Install dependencies
pip install -r requirements.txt

# Set environment variables
export DATABASE_URL="postgresql://materialize@localhost:6875/materialize"
export JWT_SECRET="your-secret-key"

# Run the service
uvicorn main:app --reload --port 8001
```

## Running with Docker

```bash
# Build image
docker build -t api-read -f Dockerfile ../..

# Run container
docker run -p 8001:8001 \
  -e DATABASE_URL="postgresql://materialize@materialize:6875/materialize" \
  api-read
```

## Configuration

See `config.py` for all configuration options. Key settings:

- `DATABASE_URL`: Materialize connection string
- `JWT_SECRET`: Secret key for JWT validation
- `CACHE_ENABLED`: Enable/disable result caching
- `CACHE_TTL_SECONDS`: Cache time-to-live (default: 30s)
- `DEFAULT_PAGE_SIZE`: Default page size for pagination (default: 50)
- `MAX_PAGE_SIZE`: Maximum allowed page size (default: 1000)

## Authorization

All endpoints require a valid JWT token in the `Authorization` header:

```
Authorization: Bearer <jwt-token>
```

Role-based access:
- **Admin**: Access to all endpoints
- **Sales**: Access to pipeline and accounts
- **ProjectManager**: Access to projects and deliverables
- **Finance**: Access to AR aging and invoices
- **Client**: Access to own portal data only

## Development

### Adding a New Endpoint

1. Create/update route module in `routes/`
2. Define Pydantic response models
3. Implement query logic against Materialize views
4. Add authorization checks
5. Add tests in `tests/`

### Testing

```bash
# Run unit tests
pytest tests/unit/

# Run integration tests (requires Materialize)
pytest tests/integration/

# Run with coverage
pytest --cov=. --cov-report=html
```

## Performance

- Queries are optimized to use Materialize indexes
- Response times target <100ms p95
- Connection pooling for database connections
- Optional Redis caching for frequently accessed data

## Monitoring

Health check endpoint: `GET /health`

Prometheus metrics available at `/metrics` (if enabled).

## Related Services

- **Command API** (`services/api_command`): Write-side API
- **Materialize** (`mz/`): Streaming SQL database with views
- **Redpanda**: Event stream source for Materialize

## References

- [v2 Ops Architecture](../../docs/v2-ops-architecture.md)
- [Execution Plan](../../docs/v2-ops-execution-plan.md)
- [Materialize Views](../../mz/views/)
