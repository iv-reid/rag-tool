# API Service - Quick Start Guide

Get the API service running in under 5 minutes.

## Prerequisites

- Python 3.11+
- Docker (for database)
- 2GB RAM free

## Option 1: Local Development (Fastest)

### 1. Start Materialize Database

```bash
# From project root
docker compose up materialize -d
```

### 2. Install Dependencies

```bash
cd api
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Set Environment Variables

```bash
export DATABASE_URL="postgresql://materialize@localhost:6875/materialize"
export LOG_LEVEL="INFO"
```

### 4. Run the Service

```bash
uvicorn app:app --reload --host 0.0.0.0 --port 8000
```

### 5. Verify It's Working

```bash
curl http://localhost:8000/health
```

Expected response:
```json
{
  "status": "healthy",
  "service": "api",
  "database": "healthy"
}
```

### 6. Try the API

**Get all items:**
```bash
curl http://localhost:8000/items
```

**Filter by kind:**
```bash
curl "http://localhost:8000/items?kind=page"
```

**Filter by path:**
```bash
curl "http://localhost:8000/items?path_prefix=/content"
```

**Get pages:**
```bash
curl "http://localhost:8000/pages?lang=en"
```

### 7. Interactive API Docs

Open in browser:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

---

## Option 2: Docker (Production-like)

### 1. Build Image

```bash
cd api
docker build -t api-service .
```

### 2. Run Container

```bash
docker run -p 8000:8000 \
  -e DATABASE_URL="postgresql://materialize@host.docker.internal:6875/materialize" \
  --name api \
  api-service
```

### 3. Verify

```bash
curl http://localhost:8000/health
```

### 4. View Logs

```bash
docker logs -f api
```

### 5. Stop Container

```bash
docker stop api
docker rm api
```

---

## Option 3: Docker Compose (Full Stack)

### 1. Start All Services

```bash
# From project root
docker compose up -d
```

This starts:
- Redpanda (event stream)
- Materialize (database)
- API service
- RAG service
- Embedder service
- Qdrant (vectors)
- Ollama (LLM)

### 2. Bootstrap Database

```bash
make mz-bootstrap
```

### 3. Seed Sample Data

```bash
make seed
```

### 4. Test API

```bash
curl http://localhost:8000/health
curl http://localhost:8000/items
curl http://localhost:8000/pages
```

### 5. View Logs

```bash
docker compose logs -f api
```

### 6. Stop Everything

```bash
docker compose down
```

---

## Development Workflow

### Run Tests

```bash
# Install dev dependencies first
pip install -r requirements.txt

# Run all tests
pytest

# Run with coverage
pytest --cov=api --cov-report=html

# Open coverage report
open htmlcov/index.html
```

### Type Checking

```bash
# Check domain layer (strict)
mypy --strict domain/ ports/

# Check everything
mypy .
```

### Linting

```bash
# Check code quality
ruff check .

# Auto-fix issues
ruff check --fix .
```

### Formatting

```bash
# Check formatting
black --check .

# Format code
black .

# Sort imports
isort .
```

### Security Scanning

```bash
# Scan for security issues
bandit -r . -ll

# Check dependencies
pip-audit
```

### All Quality Checks

```bash
# Run everything
mypy --strict domain/ ports/ && \
ruff check . && \
black --check . && \
isort --check . && \
bandit -r . -ll && \
pytest --cov=api
```

---

## Troubleshooting

### Database Connection Failed

**Problem:**
```
Failed to initialize database connection pool: connection refused
```

**Solution:**
```bash
# Check Materialize is running
docker compose ps materialize

# Check connection string
echo $DATABASE_URL

# Start Materialize if needed
docker compose up materialize -d

# Wait for health check
docker compose ps materialize  # Should show "healthy"
```

### Import Errors

**Problem:**
```
ModuleNotFoundError: No module named 'api'
```

**Solution:**
```bash
# Make sure you're in the api/ directory
cd api

# Make sure virtual environment is activated
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### Port Already in Use

**Problem:**
```
ERROR: Address already in use
```

**Solution:**
```bash
# Find process using port 8000
lsof -i :8000  # Mac/Linux
netstat -ano | findstr :8000  # Windows

# Kill the process or use different port
uvicorn app:app --port 8001
```

### Tests Failing

**Problem:**
Tests fail with database errors.

**Solution:**
```bash
# Tests use mocks, no database needed
# Check you have test dependencies
pip install pytest pytest-asyncio httpx

# Run tests in verbose mode
pytest -v

# Run specific test
pytest tests/test_health.py -v
```

---

## Configuration Options

### Environment Variables

```bash
# Required
export DATABASE_URL="postgresql://user@host:port/database"

# Optional (with defaults)
export MIN_DB_CONNECTIONS="2"
export MAX_DB_CONNECTIONS="10"
export DB_TIMEOUT="30.0"
export LOG_LEVEL="INFO"  # DEBUG, INFO, WARN, ERROR
export SERVICE_NAME="api"
```

### .env File (Alternative)

Create `.env` file:
```env
DATABASE_URL=postgresql://materialize@localhost:6875/materialize
LOG_LEVEL=DEBUG
MIN_DB_CONNECTIONS=2
MAX_DB_CONNECTIONS=10
```

Load with:
```bash
# Using python-dotenv (already in requirements.txt)
python -c "from dotenv import load_dotenv; load_dotenv()"
uvicorn app:app --reload
```

---

## Next Steps

### 1. Explore the Code

Start with these files in order:
1. `domain/models.py` - Business entities
2. `ports/repository.py` - Abstract interfaces
3. `adapters/materialize_repository.py` - Database implementation
4. `handlers/items.py` - HTTP endpoints
5. `app.py` - Application setup

### 2. Read the Documentation

- `README.md` - Service overview
- `ARCHITECTURE.md` - Deep dive into design
- `PATTERNS_REFERENCE.md` - Pattern guide

### 3. Modify and Experiment

Try these exercises:
- Add a new filter parameter
- Create a new endpoint
- Add a new domain validation rule
- Write a new test case

### 4. Integration with Other Services

- Bootstrap Materialize views (see `../mz/bootstrap.sql`)
- Seed events (see `../Makefile`)
- Try RAG service (see `../rag/`)

---

## Common Tasks

### Add New Endpoint

1. Create handler in `handlers/new_endpoint.py`
2. Define route with `@router.get("/new")`
3. Register in `app.py`: `app.include_router(new_endpoint.router)`
4. Write tests in `tests/test_new_endpoint.py`

### Add New Filter

1. Add field to `ItemFilter` in `domain/models.py`
2. Update `find_items` in `adapters/materialize_repository.py`
3. Add query parameter in `handlers/items.py`
4. Write tests

### Change Database

1. Create new adapter implementing `ItemRepository` protocol
2. Update `get_repository()` in `app.py`
3. No changes needed in domain or handlers!

---

## Resources

### API Documentation
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- OpenAPI JSON: http://localhost:8000/openapi.json

### Database
- Materialize Console: Connect via psql or mzcli
- Connection: `postgresql://materialize@localhost:6875/materialize`

### Monitoring
- Health Check: http://localhost:8000/health
- Logs: `docker compose logs -f api`

### Help
- GitHub Issues: Report bugs
- Documentation: See `/docs` directory
- Code Comments: Read inline documentation

---

## Performance Tips

### Local Development
- Use `--reload` for auto-restart on code changes
- Use `LOG_LEVEL=DEBUG` for detailed logs
- Use smaller connection pool (MIN=1, MAX=5)

### Production
- Use `LOG_LEVEL=INFO` or `WARN`
- Increase connection pool (MIN=5, MAX=20)
- Enable production ASGI server (uvicorn with workers)
- Use connection pooler (PgBouncer) for database

### Load Testing
```bash
# Using Apache Bench
ab -n 1000 -c 10 http://localhost:8000/items

# Using wrk
wrk -t4 -c100 -d30s http://localhost:8000/items
```

---

## Deployment Checklist

Before deploying to production:

- [ ] Set LOG_LEVEL=INFO or WARN
- [ ] Configure proper DATABASE_URL
- [ ] Set connection pool limits
- [ ] Enable health checks in orchestrator
- [ ] Configure proper resource limits (CPU, memory)
- [ ] Set up monitoring and alerting
- [ ] Run security scans (bandit, pip-audit)
- [ ] Run all tests with coverage >85%
- [ ] Test with production-like data volume
- [ ] Document rollback procedure

---

## Getting Help

### Documentation
1. Start with README.md
2. Read ARCHITECTURE.md for design details
3. Check PATTERNS_REFERENCE.md for pattern examples

### Code Navigation
- Domain logic: Start in `domain/models.py`
- Database logic: Check `adapters/materialize_repository.py`
- API endpoints: See `handlers/*.py`

### Common Questions

**Q: How do I add authentication?**
A: Add middleware in `app.py` or use FastAPI's security utilities.

**Q: How do I add caching?**
A: Implement decorator pattern around repository (see ARCHITECTURE.md).

**Q: How do I add more databases?**
A: Create new adapter implementing the repository protocol.

**Q: How do I scale horizontally?**
A: Service is stateless - just run multiple instances behind a load balancer.

---

**Happy coding! 🚀**
