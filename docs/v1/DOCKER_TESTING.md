# Docker-Based Testing Guide - Stream Lakehouse RAG

Complete guide for running tests in isolated Docker containers without requiring 8GB of production dependencies.

## Table of Contents

- [Overview](#overview)
- [Quick Start](#quick-start)
- [Test Architecture](#test-architecture)
- [Running Tests Locally](#running-tests-locally)
- [Test Coverage](#test-coverage)
- [CI/CD Pipeline](#cicd-pipeline)
- [Troubleshooting](#troubleshooting)
- [Advanced Usage](#advanced-usage)

---

## Overview

The Stream Lakehouse RAG system has **229+ high-quality tests** across 4 services. The challenge was that these tests previously required ~8GB of production dependencies (PostgreSQL/Materialize, Kafka, Qdrant, Ollama) to run.

**Solution:** We've created a Docker-based test execution environment that:
- Runs ALL tests in isolated containers
- Uses lightweight test dependencies (PostgreSQL instead of Materialize, tmpfs for speed)
- Provides parallel test execution
- Generates comprehensive coverage reports
- Integrates seamlessly with CI/CD

### Test Statistics

| Service  | Tests | Dependencies |
|----------|-------|--------------|
| API      | ~50   | PostgreSQL   |
| RAG      | ~80   | PostgreSQL, Qdrant |
| Embedder | ~70   | Kafka, Qdrant |
| Utils    | ~29   | None         |
| **Total**| **229+** | |

---

## Quick Start

### Prerequisites

- Docker Desktop or Docker Engine (20.10+)
- Docker Compose (2.0+)
- Make (optional but recommended)
- Git

### Run All Tests

```bash
# Run all tests in Docker (recommended)
make test-docker

# Or using docker compose directly
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit
```

### Run Individual Service Tests

```bash
# Utils tests (fastest - no dependencies)
make test-docker-utils

# API tests (requires PostgreSQL)
make test-docker-api

# RAG tests (requires PostgreSQL + Qdrant)
make test-docker-rag

# Embedder tests (requires Kafka + Qdrant)
make test-docker-embedder
```

### View Results

```bash
# View test results summary
make test-results

# View coverage reports
make test-coverage

# Open HTML coverage report in browser
open coverage/api-html/index.html
open coverage/rag-html/index.html
open coverage/embedder-html/index.html
open coverage/utils-html/index.html
```

---

## Test Architecture

### Directory Structure

```
stream-lakehouse-rag/
├── docker-compose.test.yml          # Test infrastructure
├── Dockerfile.test.api              # API test runner
├── Dockerfile.test.rag              # RAG test runner
├── Dockerfile.test.embedder         # Embedder test runner
├── Dockerfile.test.utils            # Utils test runner
├── Dockerfile.test.integration      # Integration test runner
├── .env.test                        # Test environment variables
├── mz/
│   └── test_fixtures.sql            # Test database fixtures
├── test-results/                    # JUnit XML test results
│   ├── api-junit.xml
│   ├── rag-junit.xml
│   ├── embedder-junit.xml
│   └── utils-junit.xml
├── coverage/                        # Coverage reports
│   ├── api-coverage.xml
│   ├── rag-coverage.xml
│   ├── embedder-coverage.xml
│   ├── utils-coverage.xml
│   ├── api-html/                   # HTML coverage reports
│   ├── rag-html/
│   ├── embedder-html/
│   └── utils-html/
└── .github/
    └── workflows/
        └── test.yml                 # CI/CD pipeline
```

### Test Infrastructure Components

#### 1. PostgreSQL Test Container
- **Image:** `postgres:16-alpine`
- **Purpose:** Lightweight replacement for Materialize in tests
- **Features:**
  - Auto-loads test fixtures from `mz/test_fixtures.sql`
  - Uses tmpfs for fast I/O
  - Isolated test database per run

#### 2. Redpanda Test Container
- **Image:** `redpandadata/redpanda:v24.1.7`
- **Purpose:** Kafka-compatible broker for embedder tests
- **Configuration:**
  - 512MB memory allocation
  - tmpfs storage for speed
  - Separate port (19093) to avoid conflicts

#### 3. Qdrant Test Container
- **Image:** `qdrant/qdrant:v1.11.0`
- **Purpose:** Vector database for RAG and embedder tests
- **Configuration:**
  - Separate port (6335) to avoid conflicts
  - tmpfs storage for speed
  - Test-specific collections

#### 4. Test Runner Containers
Each service has a dedicated test runner that:
- Installs all dependencies from `requirements.txt`
- Copies source code
- Runs pytest with coverage
- Outputs JUnit XML and coverage reports

---

## Running Tests Locally

### Method 1: Using Make (Recommended)

The Makefile provides convenient targets for all test operations:

```bash
# Show all available test commands
make help

# Run all tests
make test-docker

# Run specific service tests
make test-docker-api
make test-docker-rag
make test-docker-embedder
make test-docker-utils

# Run tests in parallel (faster but uses more resources)
make test-docker-parallel

# Run integration tests (E2E)
make test-docker-integration

# Clean up test environment
make test-docker-clean

# Rebuild all test containers from scratch
make test-docker-rebuild
```

### Method 2: Using Docker Compose Directly

```bash
# Run all tests
docker compose -f docker-compose.test.yml up --build --abort-on-container-exit

# Run specific service test
docker compose -f docker-compose.test.yml up --build utils-test --abort-on-container-exit --exit-code-from utils-test

# Run API tests with dependencies
docker compose -f docker-compose.test.yml up --build api-test postgres-test --abort-on-container-exit --exit-code-from api-test

# Run RAG tests with dependencies
docker compose -f docker-compose.test.yml up --build rag-test postgres-test qdrant-test --abort-on-container-exit --exit-code-from rag-test

# Run embedder tests with dependencies
docker compose -f docker-compose.test.yml up --build embedder-test redpanda-test qdrant-test --abort-on-container-exit --exit-code-from embedder-test

# Clean up
docker compose -f docker-compose.test.yml down -v --remove-orphans
```

### Method 3: Running Tests Inside Containers

For debugging or running specific test files:

```bash
# Start dependencies only
docker compose -f docker-compose.test.yml up -d postgres-test qdrant-test redpanda-test

# Run specific test file in API service
docker compose -f docker-compose.test.yml run --rm api-test pytest tests/test_items.py -v

# Run tests with specific markers
docker compose -f docker-compose.test.yml run --rm rag-test pytest -m "not integration" -v

# Run tests with pdb debugger
docker compose -f docker-compose.test.yml run --rm api-test pytest tests/test_items.py -v --pdb

# Clean up
docker compose -f docker-compose.test.yml down -v
```

---

## Test Coverage

### Coverage Thresholds

We aim for the following coverage targets:

| Service  | Target | Current |
|----------|--------|---------|
| API      | 85%    | TBD     |
| RAG      | 80%    | TBD     |
| Embedder | 80%    | TBD     |
| Utils    | 90%    | TBD     |

### Viewing Coverage Reports

#### Terminal Output
Coverage is automatically displayed when tests run:

```bash
make test-docker-api
# ... test output ...
# Coverage report printed at the end
```

#### HTML Reports
After running tests, open the HTML coverage reports:

```bash
# API coverage
open coverage/api-html/index.html

# RAG coverage
open coverage/rag-html/index.html

# Embedder coverage
open coverage/embedder-html/index.html

# Utils coverage
open coverage/utils-html/index.html
```

#### XML Reports
XML reports are generated for CI/CD integration:

```bash
ls -lh coverage/*.xml
```

---

## CI/CD Pipeline

### Overview

The GitHub Actions pipeline (`.github/workflows/test.yml`) runs automatically on:
- Push to `main` or `develop` branches
- Pull requests to `main` or `develop`
- Manual trigger via GitHub UI

### Pipeline Stages

#### Stage 1: Lint & Security (10 min)
- **Ruff** linting for code quality
- **Black** formatting check
- **isort** import ordering check
- **MyPy** type checking
- **Bandit** security scanning
- **pip-audit** vulnerability scanning

#### Stage 2: Unit Tests (20 min, parallel)
- Runs all 4 services in parallel
- Matrix strategy: `[utils, api, rag, embedder]`
- Docker layer caching for speed
- Uploads test results and coverage

#### Stage 3: Integration Tests (30 min)
- End-to-end testing across services
- Uses `--profile integration`
- Optional (non-blocking)

#### Stage 4: Build Images (30 min)
- Builds production Docker images
- Validates Dockerfiles
- Caches layers for deployment

#### Stage 5: Coverage Report
- Aggregates coverage from all services
- Uploads to Codecov (if configured)
- Generates summary in PR comments

#### Stage 6: SBOM Generation
- Creates Software Bill of Materials
- Uses CycloneDX format
- Stores as artifacts for compliance

#### Stage 7: Final Status
- Checks all job results
- Fails if critical checks fail
- Posts summary to PR

### Viewing CI/CD Results

1. **GitHub Actions Tab:**
   - Navigate to your repository
   - Click "Actions" tab
   - View workflow runs

2. **Pull Request Checks:**
   - PR shows status checks
   - Click "Details" to see logs

3. **Artifacts:**
   - Download test results
   - Download coverage reports
   - Download security scans

### Triggering Manual Runs

```bash
# Via GitHub CLI
gh workflow run test.yml

# Or via GitHub UI: Actions > CI/CD - Test & Quality > Run workflow
```

---

## Troubleshooting

### Common Issues

#### 1. Tests Fail to Start

**Symptom:** Containers exit immediately with error

**Solutions:**
```bash
# Check Docker is running
docker ps

# Check available memory (need at least 4GB for tests)
docker system info | grep Memory

# Clean up old containers and volumes
make test-docker-clean

# Rebuild from scratch
make test-docker-rebuild
```

#### 2. PostgreSQL Connection Errors

**Symptom:** `psycopg.OperationalError: connection refused`

**Solutions:**
```bash
# Ensure postgres-test is healthy
docker compose -f docker-compose.test.yml ps

# Check logs
docker compose -f docker-compose.test.yml logs postgres-test

# Restart with fresh data
docker compose -f docker-compose.test.yml down -v
docker compose -f docker-compose.test.yml up postgres-test
```

#### 3. Kafka Connection Timeouts

**Symptom:** `KafkaConnectionError: Connection timeout`

**Solutions:**
```bash
# Increase startup time in health checks
# Edit docker-compose.test.yml, increase start_period

# Check Redpanda logs
docker compose -f docker-compose.test.yml logs redpanda-test

# Verify health
docker compose -f docker-compose.test.yml exec redpanda-test rpk cluster health
```

#### 4. Qdrant Not Ready

**Symptom:** `QdrantException: Service unavailable`

**Solutions:**
```bash
# Check Qdrant health
curl http://localhost:6335/health

# Check logs
docker compose -f docker-compose.test.yml logs qdrant-test

# Restart Qdrant
docker compose -f docker-compose.test.yml restart qdrant-test
```

#### 5. Coverage Reports Missing

**Symptom:** No XML/HTML files in `coverage/` directory

**Solutions:**
```bash
# Ensure test runners completed successfully
docker compose -f docker-compose.test.yml ps

# Check volume mounts
docker compose -f docker-compose.test.yml config | grep coverage

# Run with explicit coverage generation
docker compose -f docker-compose.test.yml run --rm api-test \
  pytest --cov=. --cov-report=xml:/coverage/api-coverage.xml tests/
```

#### 6. Out of Disk Space

**Symptom:** `no space left on device`

**Solutions:**
```bash
# Clean up Docker system
docker system prune -a --volumes

# Remove old test containers
docker compose -f docker-compose.test.yml down -v --rmi all

# Check disk usage
docker system df
```

---

## Advanced Usage

### Custom Test Commands

Run pytest with custom options:

```bash
# Run only fast tests
docker compose -f docker-compose.test.yml run --rm api-test pytest -m "not slow"

# Run with verbose output
docker compose -f docker-compose.test.yml run --rm api-test pytest -vv

# Run specific test class
docker compose -f docker-compose.test.yml run --rm api-test pytest tests/test_items.py::TestItemsEndpoint

# Run with coverage for specific module
docker compose -f docker-compose.test.yml run --rm api-test pytest --cov=api.repositories tests/
```

### Debugging Failed Tests

```bash
# Run with pdb debugger
docker compose -f docker-compose.test.yml run --rm api-test pytest --pdb tests/test_items.py

# Run with print statements visible
docker compose -f docker-compose.test.yml run --rm api-test pytest -s tests/test_items.py

# Run last failed tests only
docker compose -f docker-compose.test.yml run --rm api-test pytest --lf

# Run with detailed failure output
docker compose -f docker-compose.test.yml run --rm api-test pytest -vv --tb=long
```

### Performance Testing

```bash
# Run with timing information
docker compose -f docker-compose.test.yml run --rm api-test pytest --durations=10

# Run with profiling
docker compose -f docker-compose.test.yml run --rm api-test pytest --profile

# Run with benchmark plugin
docker compose -f docker-compose.test.yml run --rm api-test pytest --benchmark-only
```

---

## Test Fixtures

### Database Test Data

Test fixtures are automatically loaded from `mz/test_fixtures.sql` when PostgreSQL starts.

**Included test data:**
- 5 folders (root, docs, blog, guides, api-ref)
- 10 pages (various content types)
- Edge cases:
  - Special characters & UTF-8
  - Large content (performance testing)
  - Multilingual content (Spanish)
  - Minimal metadata (edge case)
  - SQL injection attempts (security)

### Custom Test Data

Add custom fixtures to `mz/test_fixtures.sql`:

```sql
-- Add new test page
INSERT INTO items_latest (id, parent_id, path, kind, metadata, payload, version, ts) VALUES
    ('my-test-page', 'docs', '/content/docs/my-test-page', 'page',
     '{"title": "My Test Page", "lang": "en"}'::jsonb,
     '{"body": "<h1>Test Content</h1><p>This is for testing.</p>"}'::jsonb,
     1, NOW());
```

Reload fixtures:

```bash
docker compose -f docker-compose.test.yml down -v
docker compose -f docker-compose.test.yml up -d postgres-test
```

---

## Estimated Test Execution Times

| Test Suite    | Local (Parallel) | Local (Sequential) | CI/CD |
|---------------|------------------|-------------------|-------|
| Utils         | ~15s             | ~15s              | ~30s  |
| API           | ~45s             | ~45s              | ~90s  |
| RAG           | ~120s            | ~120s             | ~240s |
| Embedder      | ~90s             | ~90s              | ~180s |
| Integration   | ~180s            | ~180s             | ~300s |
| **Total (Parallel)** | **~120s** | **~450s** | **~240s** |

**Note:** Times vary based on:
- Docker layer caching
- CPU/memory allocation
- Network speed (downloading images)
- First run vs. subsequent runs

---

## Best Practices

### 1. Run Tests Before Committing

```bash
# Quick smoke test
make test-docker-utils

# Full test suite
make test-docker
```

### 2. Keep Tests Fast

- Use mocks for external services where appropriate
- Avoid unnecessary database queries
- Use fixtures for common setup

### 3. Write Meaningful Test Names

```python
# Good
def test_get_items_returns_404_when_item_not_found():
    ...

# Bad
def test_items():
    ...
```

### 4. Clean Up After Tests

```bash
# Always clean up
make test-docker-clean
```

### 5. Monitor Coverage

```bash
# Check coverage after changes
make test-coverage
```

---

## Summary

You now have a complete Docker-based test execution environment that:

- Runs ALL 229+ tests in isolated containers
- Uses lightweight dependencies (no 8GB overhead)
- Provides comprehensive coverage reports
- Integrates with CI/CD pipeline
- Supports parallel test execution
- Includes detailed troubleshooting guides

**Get started:**

```bash
make test-docker
```

**Questions?** Check the [Troubleshooting](#troubleshooting) section or open an issue.
