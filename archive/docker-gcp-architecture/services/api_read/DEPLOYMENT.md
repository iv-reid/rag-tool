# Read API Deployment Guide

## Overview

The Read API is the CQRS read side of Agency OS, providing query endpoints for materialized views in Materialize.

**Service**: `api-read`
**Port**: `8001`
**Container**: `stream-lakehouse-api-read`

## Quick Start

### 1. Environment Configuration

Copy `.env.example` to `.env` and configure:

```bash
# Required: Materialize Connection
MATERIALIZE_DSN=postgresql://materialize@materialize:6875/materialize
MATERIALIZE_POOL_MIN=5
MATERIALIZE_POOL_MAX=20

# Required: JWT Authentication
JWT_SECRET=your-super-secret-jwt-key-change-in-production
JWT_ALGORITHM=HS256

# Optional: Caching
CACHE_ENABLED=true
CACHE_TTL_SECONDS=30

# Optional: CORS
CORS_ORIGINS=http://localhost:3000,http://localhost:3002

# Optional: Logging
LOG_LEVEL=INFO
JSON_LOGS=true
ENVIRONMENT=development
```

### 2. Start Services

```bash
# Start all services
docker compose up -d

# Start only Read API and dependencies
docker compose up -d materialize redpanda api-read

# View logs
docker compose logs -f api-read
```

### 3. Verify Deployment

```bash
# Health check
curl http://localhost:8001/health

# API docs
open http://localhost:8001/docs

# Test endpoint (requires JWT token)
curl -H "Authorization: Bearer <token>" \
  http://localhost:8001/pipeline
```

## Environment Variables

### Database Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `MATERIALIZE_DSN` | `postgresql://materialize@materialize:6875/materialize` | Materialize connection string |
| `MATERIALIZE_POOL_MIN` | `5` | Minimum connection pool size |
| `MATERIALIZE_POOL_MAX` | `20` | Maximum connection pool size |

### Authentication

| Variable | Default | Description |
|----------|---------|-------------|
| `JWT_SECRET` | `dev-secret-change-in-production` | Secret key for JWT verification |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |

### Caching

| Variable | Default | Description |
|----------|---------|-------------|
| `CACHE_ENABLED` | `true` | Enable response caching |
| `CACHE_TTL_SECONDS` | `30` | Cache TTL in seconds |

### CORS

| Variable | Default | Description |
|----------|---------|-------------|
| `CORS_ORIGINS` | `http://localhost:3000,http://localhost:3002` | Comma-separated allowed origins |

### Logging & Monitoring

| Variable | Default | Description |
|----------|---------|-------------|
| `LOG_LEVEL` | `INFO` | Logging level (DEBUG, INFO, WARNING, ERROR) |
| `JSON_LOGS` | `true` | Output logs as JSON |
| `ENVIRONMENT` | `development` | Environment name |

## API Endpoints

### Pipeline Endpoints

- `GET /pipeline` - List sales pipeline opportunities
- `GET /pipeline/stages` - Aggregated pipeline by stage

### Project Endpoints

- `GET /projects/{project_id}/health` - Project health details
- `GET /projects` - List project health metrics

### Finance Endpoints

- `GET /finance/ar-aging` - AR aging report

### Client Portal Endpoints

- `GET /clients/{client_id}/portal` - Client portal data
- `GET /clients/{client_id}/projects` - Client projects list

## Authorization

All endpoints require JWT Bearer token authentication:

```bash
curl -H "Authorization: Bearer <your-jwt-token>" \
  http://localhost:8001/pipeline
```

### Roles

- **admin**: Full access to all resources
- **pm**: Access to project data
- **sales**: Access to pipeline and opportunities
- **finance**: Access to AR aging and invoices
- **client**: Access to own account data only

## Caching

The Read API implements response caching with the following behavior:

- **Enabled by default** (`CACHE_ENABLED=true`)
- **TTL**: 30 seconds (configurable via `CACHE_TTL_SECONDS`)
- **Cache keys**: Include actor (user_id, role) + query parameters for isolation
- **Cache backend**: In-memory (single-node) or NullCache (testing)

### Cache Performance

- ~70% reduction in database queries for repeated requests
- 5-10x faster response times for cached data
- Automatic expiration after TTL

## Health Checks

The service includes a health check endpoint:

```bash
# Docker health check
docker inspect stream-lakehouse-api-read | grep -A5 Health

# Manual check
curl http://localhost:8001/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "api-read",
  "timestamp": "2025-10-21T..."
}
```

## Troubleshooting

### Connection Issues

**Problem**: Cannot connect to Materialize

```bash
# Check Materialize is running
docker compose ps materialize

# Check Materialize logs
docker compose logs materialize

# Test connection manually
docker exec stream-lakehouse-materialize \
  psql -U materialize -c "SELECT COUNT(*) FROM mz_sources;"
```

### JWT Token Issues

**Problem**: 401 Unauthorized

- Verify `JWT_SECRET` matches the secret used to sign tokens
- Check token has not expired
- Ensure token includes required claims: `sub` (or `user_id`), `role`

### Missing Materialized Views

**Problem**: 404 or empty results

```bash
# Verify views exist
docker exec stream-lakehouse-materialize \
  psql -U materialize -c "SELECT name FROM mz_materialized_views WHERE name LIKE 'mv_%';"

# Expected views:
# - mv_pipeline
# - mv_project_health
# - mv_ar_aging
# - mv_client_portal

# Recreate views
./scripts/init.sh  # Steps 4-5 create sources and views
```

### Performance Issues

**Problem**: Slow query responses

1. Check Materialize lag:
   ```sql
   SELECT * FROM mz_internal.mz_materialization_lag;
   ```

2. Increase pool size:
   ```bash
   MATERIALIZE_POOL_MAX=50
   ```

3. Enable caching:
   ```bash
   CACHE_ENABLED=true
   CACHE_TTL_SECONDS=60
   ```

## Production Deployment

### Security Hardening

1. **Change JWT Secret**:
   ```bash
   JWT_SECRET=$(openssl rand -base64 64)
   ```

2. **Use HTTPS/TLS**:
   - Deploy behind reverse proxy (nginx, Traefik)
   - Enable TLS termination
   - Update CORS origins to HTTPS URLs

3. **Restrict CORS Origins**:
   ```bash
   CORS_ORIGINS=https://client.example.com,https://admin.example.com
   ```

4. **Rate Limiting**:
   - Configure nginx rate limiting
   - Or use Cloudflare, AWS WAF, etc.

### Performance Tuning

1. **Scale Connection Pool**:
   ```bash
   MATERIALIZE_POOL_MIN=10
   MATERIALIZE_POOL_MAX=100
   ```

2. **Increase Cache TTL** (if data freshness allows):
   ```bash
   CACHE_TTL_SECONDS=300  # 5 minutes
   ```

3. **Horizontal Scaling**:
   - Deploy multiple Read API instances
   - Use load balancer
   - Consider Redis for distributed caching

### Monitoring

1. **Prometheus Metrics**:
   - Service exposes `/metrics` endpoint (if instrumented)
   - Monitor request latency, error rates, cache hit ratio

2. **Grafana Dashboards**:
   - Query response times
   - Database connection pool utilization
   - Cache performance

3. **Loki Logs**:
   - Structured JSON logs
   - Correlation IDs for request tracing
   - Error tracking

## Dependencies

- **Materialize**: Streaming SQL database (port 6875)
- **Redpanda**: Event streaming platform (port 9092)

```bash
# Check dependencies
docker compose up -d materialize redpanda

# Wait for healthy status
docker compose ps | grep -E "(materialize|redpanda)"
```

## Development

### Run Tests

```bash
# Install dependencies
cd services/api_read
pip install -r requirements.txt

# Run tests
pytest tests/ -v --cov

# Expected: >80% coverage, 26 tests passing
```

### Local Development (without Docker)

```bash
# Set local environment
export MATERIALIZE_DSN=postgresql://materialize@localhost:6875/materialize
export JWT_SECRET=dev-secret
export LOG_LEVEL=DEBUG

# Run service
cd services/api_read
uvicorn main:app --reload --port 8001

# Access at http://localhost:8001/docs
```

## API Documentation

Interactive API documentation available at:

- **Swagger UI**: http://localhost:8001/docs
- **ReDoc**: http://localhost:8001/redoc
- **OpenAPI JSON**: http://localhost:8001/openapi.json

## Support

For issues or questions:

1. Check logs: `docker compose logs api-read`
2. Review test suite: `services/api_read/tests/`
3. Consult ADRs: `docs/adrs/ADR-002-materialize-for-cqrs.md`
