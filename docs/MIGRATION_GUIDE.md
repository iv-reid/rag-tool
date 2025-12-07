# Migration Guide: v1.x to v2.0

This guide will help you migrate from Stream Lakehouse RAG v1.x to v2.0.

## Overview

Version 2.0 introduces significant improvements in code quality, observability, and developer experience. While these changes require some code updates, they provide a more robust and maintainable foundation for production deployments.

## Breaking Changes Summary

| Area | v1.x | v2.0 | Impact |
|------|------|------|--------|
| Python Version | 3.10+ | 3.11+ | **BREAKING** - Upgrade required |
| Logging | Standard logging | Structlog | **BREAKING** - Code changes required |
| Exceptions | Generic exceptions | Custom hierarchy | **BREAKING** - Error handling updates |
| API Errors | Inconsistent format | Standardized format | **BREAKING** - Client updates needed |
| Configuration | Optional validation | Enforced validation | **BREAKING** - Startup may fail |
| Dependencies | Various versions | Standardized latest | **MINOR** - Update requirements |

## Prerequisites

Before starting the migration:

1. **Backup your data**
   ```bash
   make clean-volumes  # WARNING: Backs up then removes volumes
   # Or manually backup:
   docker run --rm -v stream-lakehouse-qdrant-data:/data -v $(pwd)/backup:/backup alpine tar czf /backup/qdrant-backup.tar.gz /data
   ```

2. **Review your customizations**
   - Document any custom code or configurations
   - Identify dependencies on v1.x behavior
   - Test migration in a development environment first

3. **Check compatibility**
   - Python 3.11+ installed
   - Docker Engine 20.10+
   - Docker Compose 2.0+

## Step-by-Step Migration

### 1. Upgrade Python Runtime

**Action Required**: Upgrade to Python 3.11 or higher

```bash
# Check current version
python --version

# Install Python 3.11+ (Ubuntu/Debian)
sudo apt update
sudo apt install python3.11 python3.11-venv

# Or use pyenv
pyenv install 3.11.0
pyenv global 3.11.0
```

**Docker Users**: The Docker images are already updated to Python 3.11.

### 2. Update Dependencies

**Action Required**: Install new dependencies and update existing ones

```bash
# Option 1: Install from pyproject.toml (recommended)
pip install -e ".[dev]"

# Option 2: Install specific service requirements
pip install -r api/requirements.txt
pip install -r rag/requirements.txt
pip install -r embedder/requirements.txt
pip install -r utils/requirements.txt
```

**New Dependencies**:
- `structlog>=24.4.0` - Structured logging
- `slowapi>=0.1.9` - Rate limiting
- `pydantic-settings>=2.5.0` - Settings management

**Key Updates**:
- FastAPI: 0.109.2 → 0.115.0
- Uvicorn: 0.27.1 → 0.31.0
- Qdrant: 1.10.0 → 1.12.0
- pytest: 8.0.2 → 8.3.3

### 3. Install Pre-commit Hooks

**Action Required**: Set up pre-commit hooks for code quality

```bash
# Install pre-commit
pip install pre-commit

# Install hooks
pre-commit install

# Optional: Run on all files
pre-commit run --all-files
```

This ensures code quality standards are enforced automatically.

### 4. Migrate Logging Code

**Action Required**: Replace standard logging with structured logging

#### Before (v1.x)
```python
import logging

logger = logging.getLogger(__name__)

def process_item(item_id: str):
    logger.info(f"Processing item: {item_id}")
    try:
        # ... process item ...
        logger.info(f"Item {item_id} processed successfully")
    except Exception as e:
        logger.error(f"Failed to process item {item_id}: {e}")
```

#### After (v2.0)
```python
from shared.logging_config import get_logger, log_operation

logger = get_logger(__name__)

def process_item(item_id: str):
    with log_operation(logger, "process_item", item_id=item_id):
        # ... process item ...
        logger.info("item_processed", item_id=item_id, status="success")
```

**Or using the decorator**:
```python
from shared.logging_config import get_logger, log_function

logger = get_logger(__name__)

@log_function("process_item")
async def process_item(item_id: str):
    # ... process item ...
    logger.info("item_processed", item_id=item_id)
```

**Using LoggerMixin**:
```python
from shared.logging_config import LoggerMixin

class ItemProcessor(LoggerMixin):
    def process(self, item_id: str):
        self.logger.info("processing_item", item_id=item_id)
        # ... process item ...
```

### 5. Update Exception Handling

**Action Required**: Use the new exception hierarchy

#### Before (v1.x)
```python
try:
    result = query_database(sql)
except Exception as e:
    raise Exception(f"Database query failed: {e}")
```

#### After (v2.0)
```python
from shared.exceptions import DatabaseError, QueryError

try:
    result = query_database(sql)
except psycopg.Error as e:
    raise QueryError(
        "Database query failed",
        details={"sql": sql, "error": str(e)}
    )
```

**API Error Handling**:
```python
from shared.exceptions import NotFoundError, BadRequestError

# Before
from fastapi import HTTPException

if not item:
    raise HTTPException(status_code=404, detail="Item not found")

# After
if not item:
    raise NotFoundError(
        "Item not found",
        details={"item_id": item_id}
    )
```

**Checking Retryability**:
```python
from shared.exceptions import is_retryable

try:
    # ... operation ...
except Exception as e:
    if is_retryable(e):
        # Retry the operation
        retry()
    else:
        # Fail fast
        raise
```

### 6. Update API Service

**Action Required**: Add middleware and update configuration

#### Before (v1.x)
```python
from fastapi import FastAPI

app = FastAPI(title="Stream Lakehouse API")

@app.get("/health")
async def health():
    return {"status": "healthy"}
```

#### After (v2.0)
```python
from fastapi import FastAPI
from shared.logging_config import configure_logging, LoggingMiddleware
from shared.middleware import setup_middleware
from shared.openapi import get_api_metadata, get_api_tags, customize_openapi

# Configure logging first
configure_logging(
    service_name="api",
    level="INFO",
    json_logs=True,
    service_version="2.0.0",
)

# Create app with metadata
app = FastAPI(
    **get_api_metadata(
        service_name="API Service",
        version="2.0.0",
        description="REST API for querying materialized views"
    ),
    openapi_tags=get_api_tags(),
)

# Setup middleware
setup_middleware(
    app,
    enable_cors=True,
    enable_gzip=True,
    enable_rate_limiting=True,
    rate_limit="100/minute",
)

# Add logging middleware
app.add_middleware(LoggingMiddleware)

# Customize OpenAPI
customize_openapi(app)

@app.get("/health", tags=["health"])
async def health():
    return {"status": "healthy", "version": "2.0.0"}
```

### 7. Update Configuration Validation

**Action Required**: Add Pydantic settings validation

#### Before (v1.x)
```python
import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://localhost/db")
KAFKA_BROKERS = os.getenv("KAFKA_BROKERS", "localhost:9092")
```

#### After (v2.0)
```python
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    database_url: str
    kafka_brokers: str

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
    )

settings = Settings()
```

This ensures all required configuration is present at startup.

### 8. Update Error Response Handling (Client Side)

**Action Required**: Update client code to handle new error format

#### Before (v1.x)
```json
{
  "detail": "Item not found"
}
```

#### After (v2.0)
```json
{
  "error": "Item not found",
  "error_code": "NOT_FOUND_ERROR",
  "details": {
    "item_id": "unknown-id",
    "resource_type": "item"
  }
}
```

**Client Code Example**:
```python
# Before
response = requests.get("/api/items/123")
if response.status_code != 200:
    print(f"Error: {response.json()['detail']}")

# After
response = requests.get("/api/items/123")
if response.status_code != 200:
    error = response.json()
    print(f"Error: {error['error']}")
    print(f"Code: {error['error_code']}")
    print(f"Details: {error['details']}")
```

### 9. Update Docker Compose

**Action Required**: Pull updated images

```bash
# Stop services
make down

# Pull/build new images
make build

# Start with new version
make up

# Verify
make health
```

### 10. Run Tests

**Action Required**: Ensure all tests pass

```bash
# Run all tests
make test-docker

# Or run specific service tests
make test-docker-api
make test-docker-rag
make test-docker-embedder
```

## Environment Variables

### New Variables (Optional)

```env
# Logging
LOG_LEVEL=INFO
JSON_LOGS=true

# Rate Limiting
RATE_LIMIT=100/minute
ENABLE_RATE_LIMITING=true

# CORS
ENABLE_CORS=true
CORS_ORIGINS=*

# Compression
ENABLE_GZIP=true
```

### Deprecated Variables

None - all v1.x variables are still supported.

## Common Issues and Solutions

### Issue 1: Import Errors

**Problem**: `ImportError: cannot import name 'StreamLakehouseError'`

**Solution**: Update imports
```python
# Old
from exceptions import CustomError

# New
from shared.exceptions import StreamLakehouseError
```

### Issue 2: Logging Output Changed

**Problem**: Logs now in JSON format

**Solution**: For development, disable JSON logs:
```python
configure_logging(service_name="api", json_logs=False)
```

### Issue 3: Pre-commit Hooks Failing

**Problem**: Code doesn't pass linting checks

**Solution**: Run formatters
```bash
# Format code
black .
isort .
ruff check --fix .
```

### Issue 4: Type Checking Errors

**Problem**: mypy reports errors

**Solution**: Add type hints or use `# type: ignore`
```python
# Add type hints
def process_item(item_id: str) -> dict[str, Any]:
    ...

# Or ignore specific lines
result = legacy_function()  # type: ignore[no-untyped-call]
```

### Issue 5: Rate Limit Errors

**Problem**: Getting 429 responses

**Solution**: Adjust rate limits
```python
setup_middleware(app, rate_limit="1000/minute")
```

## Testing the Migration

### Validation Checklist

- [ ] Python 3.11+ installed and active
- [ ] All dependencies updated
- [ ] Pre-commit hooks installed
- [ ] Logging code migrated
- [ ] Exception handling updated
- [ ] Middleware configured
- [ ] Tests passing
- [ ] Services start successfully
- [ ] Health checks passing
- [ ] API endpoints responding correctly
- [ ] RAG queries working
- [ ] Embedder processing events

### Smoke Tests

```bash
# 1. Start services
make up

# 2. Check health
make health

# 3. Test API
curl http://localhost:8000/health
curl http://localhost:8000/items

# 4. Test RAG
curl -X POST http://localhost:9000/ask \
  -H "Content-Type: application/json" \
  -d '{"qtext":"test query","kind":"page","lang":"en"}'

# 5. Check logs (should see structured logs)
make logs-api | head -20

# 6. Run tests
make test-docker
```

## Rollback Procedure

If you need to rollback to v1.x:

```bash
# 1. Stop services
make down

# 2. Checkout v1.x
git checkout v1.0.0

# 3. Restore data (if backed up)
docker run --rm -v stream-lakehouse-qdrant-data:/data -v $(pwd)/backup:/backup alpine tar xzf /backup/qdrant-backup.tar.gz -C /

# 4. Restart with v1.x
make up
```

## Support and Questions

- **Documentation**: See [README.md](README.md) and [CHANGELOG.md](CHANGELOG.md)
- **Issues**: Open an issue on GitHub
- **Examples**: Check the `/docs` directory for code examples

## Timeline Recommendations

- **Small Deployments** (1-2 services): 2-4 hours
- **Medium Deployments** (3-5 services): 1 day
- **Large Deployments** (6+ services): 2-3 days
- **Enterprise Deployments**: 1 week (including testing)

## Next Steps

After successful migration:

1. Review [CHANGELOG.md](CHANGELOG.md) for all new features
2. Explore new middleware and logging capabilities
3. Integrate OpenTelemetry tracing
4. Set up monitoring dashboards
5. Configure production-ready rate limits
6. Implement API authentication (planned for v2.1)

---

**Congratulations on migrating to v2.0!** 🎉

For questions or issues during migration, please open a GitHub issue.
