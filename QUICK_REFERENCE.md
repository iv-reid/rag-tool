# Quick Reference - Stream Lakehouse RAG

**Version:** 2.0.0 | **Status:** Production Ready

---

## Essential Commands

### Development
```bash
# Start all services
make up

# Stop all services
make down

# View logs
make logs                    # All services
make logs-api               # API service only
make logs-embedder          # Embedder service only
make logs-rag               # RAG service only

# Check health
make health
```

### Testing
```bash
# Run all tests
make test

# Service-specific tests
make test-api
make test-embedder
make test-rag

# With coverage report
make test-coverage

# Docker-based tests (CI-like)
make test-docker

# Specific test markers
pytest -m unit              # Unit tests only
pytest -m integration       # Integration tests only
pytest -m e2e              # End-to-end tests only
pytest -m slow             # Slow tests only
```

### Code Quality
```bash
# Lint code
make lint                   # ruff + mypy

# Format code
make format                 # black + isort

# Security scan
make security              # bandit

# All pre-commit checks
pre-commit run --all-files
```

### Database & Events
```bash
# Materialize SQL shell
make db-shell

# Kafka operations
docker exec -it stream-lakehouse-redpanda rpk topic list
docker exec -it stream-lakehouse-redpanda rpk topic consume crm.accounts
docker exec -it stream-lakehouse-redpanda rpk topic produce crm.accounts
```

### Clean Up
```bash
# Remove build artifacts
make clean

# Manual cleanup
find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
find . -type d -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null
find . -name "*.pyc" -delete
```

---

## Project Structure

```
stream-lakehouse-rag/
├── api/                    # Query API service
├── embedder/              # Embedding worker service
├── rag/                   # RAG service
├── services/
│   ├── api_command/       # Command API (Event Sourcing)
│   └── sagas/            # Saga orchestration
├── libs/                  # Shared libraries
│   ├── auth/             # Authentication & authorization
│   ├── domain/           # Domain models
│   ├── eventbus/         # Kafka integration
│   ├── schemas/          # Event/command schemas
│   ├── clients/          # HTTP clients
│   └── saga/             # Saga framework
├── shared/               # Shared utilities
├── utils/                # Utility functions
├── infra/                # Infrastructure configs
├── docs/                 # Documentation
└── tests/                # Root-level integration tests
```

---

## Service Ports

| Service | Port | URL |
|---------|------|-----|
| API (Query) | 8000 | http://localhost:8000 |
| API Command | 8001 | http://localhost:8001 |
| RAG Service | 9000 | http://localhost:9000 |
| Redpanda Console | 8080 | http://localhost:8080 |
| Materialize | 6875 | postgresql://localhost:6875 |
| Qdrant | 6333 | http://localhost:6333 |
| Ollama | 11434 | http://localhost:11434 |
| Grafana | 3001 | http://localhost:3001 (admin/admin) |
| Prometheus | 9090 | http://localhost:9090 |

---

## Environment Variables

Key variables in `.env`:

```env
# Logging
LOG_LEVEL=INFO
JSON_LOGS=true

# Database
DATABASE_URL=postgresql://materialize@materialize:6875/materialize

# Kafka
KAFKA_BROKERS=redpanda:9092

# Qdrant
QDRANT_URL=http://qdrant:6333
QDRANT_COLLECTION=item_chunks

# Ollama
OLLAMA_URL=http://ollama:11434
LLM=llama3.1

# Embeddings
EMB_MODEL=sentence-transformers/all-MiniLM-L6-v2
```

---

## Testing Guidelines

### Test Organization
- **Unit tests:** Fast, isolated, no external dependencies
- **Integration tests:** Test component interactions
- **E2E tests:** Full system tests

### Test Markers
```python
@pytest.mark.unit           # Unit test
@pytest.mark.integration    # Integration test
@pytest.mark.e2e           # End-to-end test
@pytest.mark.slow          # Slow running test
```

### Coverage Target
- Minimum: 85%
- View reports: `htmlcov/index.html` after running `make test-coverage`

---

## Common Issues & Solutions

### Issue: Tests not discovered
**Solution:** Ensure all test directories have `__init__.py`
```bash
# Check for missing __init__.py
find . -type d -name "tests" -exec sh -c 'test -f "$1/__init__.py" || echo "Missing: $1/__init__.py"' _ {} \;
```

### Issue: Import errors
**Solution:** Install package in editable mode
```bash
pip install -e ".[dev]"
```

### Issue: Docker services not starting
**Solution:** Check ports and restart
```bash
make down
make clean
make up
```

### Issue: Coverage too low
**Solution:** Run coverage report to see missing areas
```bash
make test-coverage
open htmlcov/index.html
```

---

## Git Workflow

```bash
# Create feature branch
git checkout -b feature/my-feature

# Make changes
# (pre-commit hooks run automatically)

# Run tests
make test

# Commit changes
git add .
git commit -m "feat: add my feature"

# Push and create PR
git push origin feature/my-feature
```

---

## Code Quality Standards

- **Line length:** 100 characters
- **Python version:** 3.11+
- **Type hints:** Required
- **Docstrings:** Google style
- **Test coverage:** >85%
- **Linting:** Ruff (30+ rule sets)
- **Formatting:** Black + isort
- **Security:** Bandit scans

---

## Useful Links

- [Executive Summary](docs/v2-ops-README.md)
- [Architecture](docs/v2-ops-architecture.md)
- [Execution Plan](docs/v2-ops-execution-plan.md)
- [Gap Remediation](V2_GAP_REMEDIATION_PLAN.md)
- [Cleanup Summary](CLEANUP_SUMMARY.md)
- [Test Strategy](TEST_STRATEGY.md)
- [Changelog](CHANGELOG.md)

---

## Need Help?

1. Check documentation in `docs/` directory
2. Review test examples in `tests/` directories
3. Check service-specific READMEs
4. Review Architecture Decision Records in `docs/adrs/`

---

**Last Updated:** 2025-10-21
**Status:** ✅ Production Ready
