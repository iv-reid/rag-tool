# Changelog

All notable changes to Stream Lakehouse RAG will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [2.0.0] - 2025-10-20

### 🚀 Major Changes

This is a major release with significant improvements to code quality, observability, and developer experience.

**Latest Updates (2025-10-20 Evening):**
- ✅ Deployed saga worker for long-running workflows
- ✅ Implemented durable event store with Materialize
- ✅ Aligned Materialize schema with EventEnvelope structure
- ✅ Created 7 materialized views for aggregate latest state
- ✅ Verified embedder durability (Kafka consumer with offset management already implemented)
- ✅ Created 54 integration tests for Command API (accounts, opportunities, authorization)
- 📊 P0 Critical Gaps: 5/6 complete (83% → JWT authentication remains)

#### Breaking Changes

- **Python 3.11+ Required**: Minimum Python version upgraded from 3.10 to 3.11
- **Structured Logging**: Migrated from standard logging to structlog with correlation IDs
- **Error Handling**: Introduced comprehensive exception hierarchy requiring code updates
- **API Responses**: Standardized error response format across all services
- **Configuration**: Environment variable validation now enforced at startup

### ✨ Added

#### Core Infrastructure

- **Modern Python Packaging**
  - Added `pyproject.toml` with comprehensive project metadata
  - Configured build system using setuptools
  - Defined optional dependency groups for dev, test, and docs
  - Added detailed package classifiers and metadata

- **Pre-commit Hooks**
  - Comprehensive `.pre-commit-config.yaml` configuration
  - Automated code formatting with Black and Ruff
  - Import sorting with isort
  - Type checking with mypy
  - Security scanning with Bandit
  - Secret detection with detect-secrets
  - Dockerfile and shell script linting
  - Markdown and YAML formatting

#### Observability & Logging

- **Structured Logging** (`shared/logging_config.py`)
  - Integration with structlog for structured logging
  - Correlation IDs for request tracing across services
  - OpenTelemetry trace context in logs
  - Service context (name, version, environment) in all logs
  - JSON output for production, human-readable for development
  - Context managers and decorators for automatic operation logging
  - LoggerMixin for easy class-based logging

#### Error Handling

- **Comprehensive Exception Hierarchy** (`shared/exceptions.py`)
  - Base `StreamLakehouseError` with details support
  - Configuration errors (MissingConfigError, InvalidConfigError)
  - Database errors (ConnectionError, QueryError, TransactionError)
  - Event streaming errors (KafkaConnectionError, TopicNotFoundError)
  - Vector store errors (CollectionNotFoundError, VectorSearchError)
  - LLM errors (LLMTimeoutError, LLMRateLimitError)
  - RAG errors (RetrievalError, GenerationError, NoResultsError)
  - API errors with HTTP status codes
  - Retry logic helpers (is_retryable, get_error_code)

#### API Middleware

- **Middleware Suite** (`shared/middleware.py`)
  - SecurityHeadersMiddleware: Adds security headers to all responses
  - CorrelationIDMiddleware: Manages correlation IDs for request tracing
  - RequestTimingMiddleware: Tracks and logs request processing time
  - ErrorHandlingMiddleware: Consistent error response formatting
  - MetricsMiddleware: Collects request metrics
  - RequestValidationMiddleware: Validates request size and content type
  - Easy setup with `setup_middleware()` function

#### API Documentation

- **OpenAPI Enhancements** (`shared/openapi.py`)
  - Custom API metadata and branding
  - Organized endpoint tags
  - Security scheme definitions (API Key, JWT Bearer)
  - Common response schemas
  - Example values for requests and responses
  - Server configurations for different environments
  - Enhanced documentation with `customize_openapi()`

#### Saga Worker & Long-Running Workflows (Oct 20, 2025 - P0 Critical)

- **Saga Worker Service** (`services/sagas/`)
  - Production-ready Dockerfile with Python 3.11 and PostgreSQL client
  - Main entry point with graceful shutdown (SIGINT/SIGTERM)
  - MaterializeSagaRepository for state persistence via Materialize
  - Kafka consumer for domain event processing
  - Routes events to appropriate saga handlers
  - Background task execution with asyncio
  - Comprehensive structured logging with context

- **Docker Compose Integration**
  - Added `saga-worker` service definition
  - Health checks and restart policy
  - Environment-based configuration (KAFKA_BROKERS, MATERIALIZE_DSN)
  - Depends on Redpanda and Materialize health checks
  - Network isolation via `lakehouse-net`

- **Deployment Tooling**
  - Verification script: `scripts/verify-saga-worker.sh`
  - 10 automated checks (files, syntax, configuration)
  - Step-by-step deployment instructions
  - Comprehensive documentation: [SAGA_WORKER_DEPLOYMENT.md](docs/implementation/SAGA_WORKER_DEPLOYMENT.md)

#### Event Store Durability (Oct 20, 2025 - P0 Critical)

- **Materialize Event Reader** (`services/api_command/infra/materialize_event_reader.py`)
  - Durable aggregate reconstruction from Materialize
  - Async wrapper over synchronous psycopg
  - Version optimization via aggregate snapshots
  - Aggregate existence checks
  - Graceful error handling with structured logging

- **EventStore Enhancement**
  - Durable read path via MaterializeEventReader
  - Graceful fallback to in-memory for development
  - Crash recovery support
  - Optimistic concurrency control

- **Materialize Migration** (`mz/migrations/02_aggregate_events.sql`)
  - Unified `v_aggregate_events` view across all topics
  - Indexes on aggregate_id and aggregate_type
  - Materialized `mv_aggregate_snapshots` for version optimization

#### Materialize Schema Alignment (Oct 20, 2025 - P0 Critical)

- **Latest State Views** (`mz/views/05_aggregate_latest_state.sql`)
  - 7 materialized views for current aggregate state:
    * `mv_accounts_latest` - Current account state
    * `mv_opportunities_latest` - Opportunities with latest stage
    * `mv_proposals_latest` - Proposals with derived status
    * `mv_projects_latest` - Projects with deliverable counts
    * `mv_deliverables_latest` - Deliverables with approval status
    * `mv_invoices_latest` - Invoices with payment tracking
    * `mv_aggregate_stats` - Summary statistics
  - Comprehensive indexes for fast lookups
  - CTEs for complex aggregations (stages, payments)
  - Status derivation logic (draft/shared/signed, submitted/approved, issued/paid)

- **EventEnvelope Structure Verification**
  - Verified all sources (02-05) use correct nested structure
  - JSON path extraction: `event->'data'->>'field'`
  - Actor and aggregate metadata properly parsed
  - Type casting (NUMERIC, TIMESTAMP, INTEGER)

#### Command API Integration Tests (Oct 20, 2025 - P0 Critical)

- **Test Infrastructure** (`services/api_command/tests/`)
  - Comprehensive test fixtures (event_store, test_client, auth headers)
  - DummyProducer for event verification helpers
  - Sample data fixtures for all aggregate types
  - Isolated tests with temporary SQLite databases

- **Account Endpoint Tests** (13 integration tests)
  - Create account (success, validation, authorization)
  - Update primary contact (success, validation, email validation)
  - Role-based access control (admin, sales, client forbidden)
  - Event emission verification
  - Actor metadata in events
  - Aggregate version tracking
  - Idempotency verification

- **Opportunity Endpoint Tests** (11 integration tests)
  - Create opportunity (success, client forbidden)
  - Advance stage through sales pipeline (Prospecting → Won)
  - Invalid stage transition rejection
  - Business rule enforcement (no repeat, no skip stages)
  - Value object validation (amount positive, probability 0-100)
  - Correlation ID tracking
  - Version increment verification

- **Authorization Integration Tests** (30 tests across 6 classes)
  - TestAccountAuthorization (6 tests)
    * Admin/sales can create, client/viewer cannot
    * Admin can update any account, sales can update own
  - TestOpportunityAuthorization (6 tests)
    * Sales/admin can create/advance, client/viewer cannot
    * Proper role-based stage advancement
  - TestProposalAuthorization (5 tests)
    * Sales can draft/share, client cannot draft
    * Client can sign shared proposals only
    * Cannot sign unshared proposals
  - TestProjectAuthorization (3 tests)
    * Admin can start projects, client cannot
    * Client can approve deliverables
  - TestInvoiceAuthorization (6 tests)
    * Finance/admin can issue invoices, sales/client cannot
    * Finance can record payments, client cannot
  - TestCrossResourceAuthorization (4 tests)
    * System role has wildcard permissions
    * Viewer can only read
    * Unauthorized without role header

- **Test Coverage Goals**
  - Domain Aggregates: 80%+ (unit tests exist)
  - Command Handlers: 70%+ (integration tests)
  - Authorization: 85%+ (30 authorization tests)
  - Event Emission: 90%+ (verified in all tests)
  - Overall: >85% target

#### Rate Limiting

- **Request Throttling**
  - Integrated slowapi for rate limiting
  - Configurable limits per endpoint
  - IP-based rate limiting
  - Graceful handling of rate limit exceeded errors

### 🔧 Improved

#### Dependencies

- Updated all dependencies to latest stable versions
- FastAPI: 0.109.2 → 0.115.0
- Uvicorn: 0.27.1 → 0.31.0
- Pydantic: Added 2.9.0+ with settings support
- Qdrant: 1.10.0 → 1.12.0
- pytest: 8.0.2 → 8.3.3
- mypy: 1.8.0 → 1.13.0
- ruff: 0.2.2 → 0.7.1
- black: 24.2.0 → 24.10.0
- Added structlog for structured logging
- Added slowapi for rate limiting
- Added hypothesis for property-based testing

#### Code Quality

- **Ruff Configuration**
  - 100+ linting rules enabled
  - Import sorting with isort integration
  - Security checks (flake8-bandit)
  - Best practices enforcement (flake8-bugbear)
  - Code complexity checks (pylint)
  - Async/await best practices

- **Type Checking**
  - Strict mypy configuration
  - Disallow untyped definitions
  - Check untyped decorators
  - Warn on redundant casts
  - Pydantic plugin integration

- **Test Configuration**
  - Pytest configured for async tests
  - Coverage reporting (term, XML, HTML)
  - Parallel test execution support
  - Test markers for unit/integration/e2e
  - Branch coverage enabled

#### Documentation

- Enhanced README with v2.0 features
- Added detailed docstrings to all new modules
- Improved inline code documentation
- Added type hints throughout codebase

### 🔒 Security

- Added comprehensive security headers middleware
- Implemented request size validation
- Added secret detection in pre-commit hooks
- Updated Bandit configuration for security scanning
- Added pip-audit for dependency vulnerability scanning

### 📦 Dependencies

New dependencies added:
- `structlog>=24.4.0` - Structured logging
- `slowapi>=0.1.9` - Rate limiting
- `pydantic-settings>=2.5.0` - Settings management
- `hypothesis>=6.115.0` - Property-based testing (dev)
- `pre-commit>=4.0.0` - Git hook management (dev)

### 🐛 Fixed

- Standardized dependency versions across all services
- Fixed inconsistent error response formats
- Improved error messages with additional context
- Enhanced type safety with strict mypy checks

### 📝 Documentation

- Added comprehensive CHANGELOG
- Created MIGRATION_GUIDE for v1.x → v2.0 upgrade path
- Enhanced OpenAPI documentation with examples
- Improved inline code documentation

### 🔄 Migration Notes

See [MIGRATION_GUIDE.md](MIGRATION_GUIDE.md) for detailed upgrade instructions.

Key migration steps:
1. Upgrade Python to 3.11 or higher
2. Install pre-commit hooks: `pre-commit install`
3. Update imports for shared exceptions
4. Replace standard logging with structured logging
5. Update error handling to use new exception hierarchy
6. Run tests to ensure compatibility

---

## [1.0.0] - 2025-10-19

### 🚀 Initial Release

#### Core Features

- **Event-Driven Architecture**
  - Event sourcing with Redpanda (Kafka-compatible)
  - CQRS pattern with materialized views
  - Hexagonal architecture for clean separation

- **Services**
  - API Service: REST API for querying materialized views
  - RAG Service: Retrieval-Augmented Generation for Q&A
  - Embedder Service: Background worker for vector embeddings

- **Data Layer**
  - Materialize: Streaming SQL database
  - Qdrant: Vector database for semantic search
  - Ollama: Local LLM runtime
  - Redpanda: Event streaming platform

- **Infrastructure**
  - Docker Compose orchestration
  - Health checks for all services
  - Comprehensive Makefile for operations
  - Hermetic builds with pinned dependencies

- **Testing**
  - Unit tests for all services
  - Integration tests
  - Test infrastructure with Docker Compose
  - pytest configuration

- **Documentation**
  - Comprehensive README
  - Architecture documentation
  - API documentation
  - Deployment guides

---

## Version History

- **2.0.0** (2025-10-20) - Major quality and observability improvements
- **1.0.0** (2025-10-19) - Initial production-ready release

---

## Unreleased

### Planned Features

- GraphQL API endpoint
- Real-time streaming API with Server-Sent Events
- Advanced caching with Redis
- Distributed tracing with Jaeger
- Metrics dashboard with Grafana
- Multi-tenancy support
- API authentication and authorization
- Kubernetes deployment manifests
- CI/CD pipeline with GitHub Actions

---

For detailed information about any release, see the corresponding section above.
For migration guides, see [MIGRATION_GUIDE.md](MIGRATION_GUIDE.md).
For contributing, see [CONTRIBUTING.md](CONTRIBUTING.md).
