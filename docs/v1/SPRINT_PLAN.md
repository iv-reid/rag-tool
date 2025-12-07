# Stream-Lakehouse-RAG Sprint Plan

## Overview
This sprint plan builds the Stream-Lakehouse-RAG system incrementally, incorporating SOLID principles, TDD practices, architectural patterns (Event Sourcing, CQRS, Hexagonal), and operational reliability patterns from the start.

## Execution Philosophy
- **TDD First**: Write tests before implementation
- **Incremental**: Build and validate each component before moving forward
- **Patterns-Driven**: Apply SOLID, CQRS, Event Sourcing, and Hexagonal architecture
- **Reliability-Focused**: Include retries, circuit breakers, observability from day one
- **Documentation**: Keep docs in sync with implementation

---

## Sprint 0: Foundation & Infrastructure (Week 1)

### Goals
Establish the core infrastructure, configuration, and shared utilities with proper patterns.

### Tasks

#### 1. Project Structure & Configuration
- [ ] Create directory structure as per instructions
- [ ] Setup `.gitignore`
- [ ] Create `.env.example` with all required variables
- [ ] Add `LICENSE` (MIT)
- [ ] Create `README.md` with quick start guide

#### 2. Docker Infrastructure
- [ ] Write `docker-compose.yml` with all services:
  - Redpanda (event log)
  - Redpanda Console (monitoring)
  - Materialize (SQL views)
  - mzcli (SQL client)
  - Qdrant (vector store)
  - Ollama (LLM)
  - API service
  - RAG service
  - Embedder service
- [ ] Add health checks for all services
- [ ] Configure proper networking and volumes

#### 3. Shared Utilities (`utils/` directory)
**Pattern**: DRY, Decorator, Strategy
- [ ] `utils/retry.py`: Exponential backoff retry decorator
- [ ] `utils/circuit_breaker.py`: Circuit breaker implementation
- [ ] `utils/observability.py`: OpenTelemetry tracing setup
- [ ] `utils/validation.py`: JSON Schema validation helpers
- [ ] `utils/config.py`: Environment configuration management

#### 4. Schema & Event Contracts
**Pattern**: Event Sourcing, Schema Governance
- [ ] Create `schemas/item_event.json`: JSON Schema for ItemCreated/ItemUpdated
- [ ] Add schema validation at producer level
- [ ] Document event contract in `docs/events.md`

#### 5. Materialize Bootstrap
- [ ] Create `mz/bootstrap.sql` with:
  - Kafka connection to Redpanda
  - Raw source from `items` topic
  - `items_parsed` view (JSON parsing)
  - `items_latest` materialized view (CQRS read model)
  - `pages` materialized view (domain projection)
  - `item_paths` utility view

#### 6. Makefile & Operations
- [ ] Create `Makefile` with targets:
  - `up`: Start all services
  - `down`: Stop and clean volumes
  - `logs`: Tail service logs
  - `mz-shell`: Connect to Materialize
  - `mz-bootstrap`: Run bootstrap.sql
  - `seed`: Create topic and send sample events
  - `test`: Run all tests
  - `replay`: Replay events for rebuilding

#### 7. Documentation Foundation
- [ ] `docs/purpose.md`: System purpose and use cases
- [ ] `docs/architecture.md`: Architecture overview with Mermaid diagram
- [ ] `docs/events.md`: Event schema and contracts
- [ ] Keep existing pattern docs (SOLID, TDD, additional-patterns, ops-and-reliability)

### Acceptance Criteria
- `docker compose up -d` successfully starts all services
- All services pass health checks
- Materialize views are created successfully
- Sample events can be produced and consumed
- Shared utilities have unit tests

---

## Sprint 1: Core Services (Week 2)

### Goals
Implement API, Embedder, and RAG services with proper architecture patterns and testing.

### Tasks

#### 1. API Service (`api/`)
**Patterns**: Hexagonal, Repository, ISP, SRP

##### Structure
```
api/
├── Dockerfile
├── app.py (FastAPI main)
├── requirements.txt
├── ports/
│   └── repository.py (abstract interface)
├── adapters/
│   └── materialize_repository.py (concrete implementation)
├── handlers/
│   ├── health.py
│   ├── items.py
│   └── pages.py
└── tests/
    ├── test_health.py
    ├── test_items.py
    └── test_pages.py
```

##### Tasks
- [ ] **TDD**: Write tests for health endpoint
- [ ] Implement `/health` endpoint
- [ ] **TDD**: Write tests for items repository
- [ ] Implement `MaterializeRepository` with connection pooling
- [ ] **TDD**: Write tests for `/items` endpoint
- [ ] Implement `/items` endpoint with filters (kind, path_prefix)
- [ ] **TDD**: Write tests for `/pages` endpoint
- [ ] Implement `/pages` endpoint with filters (path_prefix, lang)
- [ ] Add OpenTelemetry tracing
- [ ] Add correlation ID middleware (X-Request-ID)
- [ ] Add error handling with circuit breaker for DB calls
- [ ] Add Dockerfile with multi-stage build
- [ ] Document API endpoints

##### Acceptance Criteria
- All tests pass (unit + integration)
- Endpoints return correct data with filters
- Health check works
- Tracing includes correlation IDs
- Circuit breaker triggers on DB failures

#### 2. Embedder Service (`embedder/`)
**Patterns**: Sidecar, Observer, Strategy, Idempotency

##### Structure
```
embedder/
├── Dockerfile
├── worker.py (main consumer)
├── requirements.txt
├── services/
│   ├── chunker.py (text chunking strategy)
│   ├── embedder_service.py (embedding logic)
│   └── vector_store.py (Qdrant adapter)
├── utils/
│   ├── event_processor.py (event validation & processing)
│   └── textify.py (text extraction)
└── tests/
    ├── test_chunker.py
    ├── test_embedder.py
    ├── test_vector_store.py
    └── test_event_processor.py
```

##### Tasks
- [ ] **TDD**: Write tests for text chunking with overlap
- [ ] Implement configurable chunking (size, overlap)
- [ ] **TDD**: Write tests for text extraction (textify)
- [ ] Implement text extraction from events
- [ ] **TDD**: Write tests for event validation
- [ ] Implement JSON Schema validation for events
- [ ] **TDD**: Write tests for idempotent vector upserts
- [ ] Implement version-based idempotency for upserts
- [ ] **TDD**: Write tests for Kafka consumer with retry
- [ ] Implement Kafka consumer with:
  - Exponential backoff retry
  - Dead-letter queue (DLQ) for failed events
  - Batch upserts to Qdrant
  - Backpressure handling
- [ ] Add OpenTelemetry tracing
- [ ] Add Qdrant collection initialization with proper vector config
- [ ] Add Dockerfile
- [ ] Document embedding pipeline

##### Acceptance Criteria
- All tests pass
- Events are validated against schema
- Failed events go to DLQ after retries
- Idempotent upserts (same event multiple times = same result)
- Chunking produces consistent results
- Tracing shows end-to-end event processing

#### 3. RAG Service (`rag/`)
**Patterns**: Facade, Strategy, Circuit Breaker, Bulkhead

##### Structure
```
rag/
├── Dockerfile
├── app.py (FastAPI main)
├── requirements.txt
├── ports/
│   ├── repository.py (abstract DB interface)
│   └── llm_client.py (abstract LLM interface)
├── adapters/
│   ├── materialize_repository.py
│   ├── qdrant_client.py
│   └── ollama_client.py
├── services/
│   ├── retrieval_service.py (vector search + filtering)
│   ├── generation_service.py (prompt + LLM call)
│   └── rag_orchestrator.py (combines retrieval + generation)
└── tests/
    ├── test_retrieval.py
    ├── test_generation.py
    └── test_rag_orchestrator.py
```

##### Tasks
- [ ] **TDD**: Write tests for vector retrieval with filters
- [ ] Implement retrieval service with:
  - Qdrant vector search
  - Kind/lang filtering
  - Item ACL filtering from Materialize
  - Top-K results with score threshold
- [ ] **TDD**: Write tests for prompt composition
- [ ] Implement prompt builder with context and citations
- [ ] **TDD**: Write tests for LLM client with retry/circuit breaker
- [ ] Implement Ollama client with:
  - Async HTTP calls
  - Retry with exponential backoff
  - Circuit breaker
  - Concurrency limit (semaphore)
- [ ] **TDD**: Write tests for RAG orchestrator
- [ ] Implement RAG orchestrator combining retrieval + generation
- [ ] **TDD**: Write tests for `/ask` endpoint
- [ ] Implement `/ask` endpoint
- [ ] Add OpenTelemetry tracing
- [ ] Add correlation ID propagation
- [ ] Add reranking (optional score-based sorting)
- [ ] Add Dockerfile
- [ ] Document RAG pipeline

##### Acceptance Criteria
- All tests pass
- Vector search returns relevant results
- Filters work correctly (kind, lang, item ACL)
- LLM calls are concurrency-limited
- Circuit breaker protects against LLM failures
- Answers include proper citations [item:chunk]
- Tracing shows full RAG pipeline

---

## Sprint 2: Reliability & Observability (Week 3)

### Goals
Add production-grade reliability patterns and comprehensive observability.

### Tasks

#### 1. Dead-Letter Queue (DLQ) Handling
- [ ] Create `items-dlq` topic in Redpanda
- [ ] Implement DLQ producer in embedder for failed events
- [ ] Create `tools/dlq_inspector.py` CLI for inspecting DLQ
- [ ] Create `tools/dlq_replay.py` for reprocessing DLQ events
- [ ] Document DLQ workflow

#### 2. Monitoring & Metrics
**Pattern**: Observability
- [ ] Add Prometheus service to docker-compose
- [ ] Add Grafana service to docker-compose
- [ ] Instrument API service with metrics:
  - Request count, latency (p50/p95/p99), error rate
  - Active requests gauge
- [ ] Instrument embedder with metrics:
  - Consumer lag
  - Events processed counter
  - Qdrant upsert latency, success/failure rate
  - DLQ event counter
- [ ] Instrument RAG service with metrics:
  - LLM latency, error rate
  - Vector search latency
  - Circuit breaker state
  - Active LLM calls gauge
- [ ] Create Grafana dashboards for all services
- [ ] Document metrics and dashboards

#### 3. Distributed Tracing
- [ ] Add Jaeger service to docker-compose
- [ ] Instrument all services with OpenTelemetry
- [ ] Ensure correlation IDs propagate across services
- [ ] Add trace context to Kafka message headers
- [ ] Document tracing setup and how to use Jaeger UI

#### 4. Structured Logging
- [ ] Implement structured logging (JSON) for all services
- [ ] Include correlation IDs in all logs
- [ ] Add log levels (DEBUG, INFO, WARN, ERROR)
- [ ] Configure log output to stdout for Docker
- [ ] Document logging standards

#### 5. Replayability & Rebuild Tools
- [ ] Create `tools/replay_events.py` for replaying from Kafka
- [ ] Create `tools/rebuild_vectors.py` for rebuilding Qdrant index
- [ ] Test replay with deterministic chunking
- [ ] Document replay procedures
- [ ] Add replay targets to Makefile

#### 6. Alerting Configuration (Optional)
- [ ] Add Alertmanager to docker-compose
- [ ] Define alerts for:
  - High consumer lag
  - LLM error rate spike
  - Qdrant ingestion failures
  - Circuit breaker open
- [ ] Document alerting setup

### Acceptance Criteria
- Metrics are exported and visible in Grafana
- Traces are visible in Jaeger with correlation IDs
- DLQ handling works end-to-end
- Replay tools successfully rebuild vector index
- Logs are structured and searchable
- Alerts fire correctly for defined conditions

---

## Sprint 3: Testing & Documentation (Week 4)

### Goals
Comprehensive testing suite and complete documentation.

### Tasks

#### 1. Unit Tests
- [ ] Achieve >80% code coverage for all services
- [ ] Test all utility functions (retry, circuit breaker, etc.)
- [ ] Test chunking edge cases (empty text, very long text, etc.)
- [ ] Test event validation with valid/invalid schemas
- [ ] Test idempotency logic
- [ ] Test filter building and query construction

#### 2. Integration Tests
- [ ] Test API → Materialize integration
- [ ] Test embedder → Redpanda → Qdrant flow
- [ ] Test RAG → Materialize + Qdrant + Ollama flow
- [ ] Test event production → consumption → vector storage
- [ ] Test DLQ routing on failures
- [ ] Test circuit breaker behavior under load

#### 3. End-to-End Tests
- [ ] Create `tests/e2e/` directory
- [ ] Test complete workflow:
  1. Produce ItemCreated event
  2. Verify Materialize view update
  3. Verify vector embedding in Qdrant
  4. Query via API
  5. Query via RAG
- [ ] Test concurrent operations
- [ ] Test replay and rebuild process
- [ ] Test failure scenarios (service down, network issues)

#### 4. Performance Tests
- [ ] Load test API endpoints (100+ concurrent requests)
- [ ] Test embedder throughput (events/second)
- [ ] Test RAG latency under load
- [ ] Test Qdrant performance with large vector counts
- [ ] Document performance characteristics

#### 5. Documentation Completion
- [ ] Update `README.md` with:
  - Complete setup instructions
  - Troubleshooting guide
  - Performance tuning tips
- [ ] Complete `docs/operations.md` with:
  - Monitoring guide
  - Alerting guide
  - Incident response procedures
  - Scaling recommendations
- [ ] Complete `docs/best-practices.md` with:
  - All SOLID examples from code
  - Pattern implementations with code references
  - RAG optimization tips
- [ ] Create `docs/testing.md`:
  - Testing strategy
  - How to run tests
  - Coverage requirements
- [ ] Create `docs/troubleshooting.md`:
  - Common issues and solutions
  - Debug procedures
  - Log interpretation guide
- [ ] Create `CONTRIBUTING.md`:
  - Development setup
  - Code standards
  - PR process

#### 6. CI/CD Setup (Optional)
- [ ] Create `.github/workflows/test.yml` for automated testing
- [ ] Add linting (black, flake8, mypy)
- [ ] Add security scanning (bandit, safety)
- [ ] Add dependency vulnerability scanning
- [ ] Add test coverage reporting

### Acceptance Criteria
- All tests pass
- Test coverage >80% for all services
- E2E tests validate complete workflows
- Performance tests show acceptable metrics
- Documentation is complete and accurate
- CI/CD pipeline runs successfully

---

## Post-Sprint: Production Readiness Checklist

### Security
- [ ] No secrets in code or docker-compose
- [ ] All environment variables documented
- [ ] Input validation on all endpoints
- [ ] Schema validation enforced
- [ ] Rate limiting on API endpoints (optional)
- [ ] Authentication/authorization (if needed)

### Scalability
- [ ] Services can scale horizontally
- [ ] Database connection pooling configured
- [ ] Kafka consumer groups properly configured
- [ ] Vector store can handle expected load
- [ ] Documented scaling procedures

### Reliability
- [ ] All retries configured with backoff
- [ ] Circuit breakers protect external dependencies
- [ ] DLQ handles permanent failures
- [ ] Health checks on all services
- [ ] Graceful shutdown implemented

### Observability
- [ ] Metrics exported from all services
- [ ] Distributed tracing implemented
- [ ] Structured logging everywhere
- [ ] Dashboards created
- [ ] Alerts configured

### Maintainability
- [ ] Code follows SOLID principles
- [ ] Tests are comprehensive
- [ ] Documentation is complete
- [ ] Code is linted and formatted
- [ ] Dependencies are up to date

---

## Success Metrics

### Technical Metrics
- API p95 latency <100ms
- RAG p95 latency <5s (including LLM)
- Embedder throughput >100 events/second
- Test coverage >80%
- Zero security vulnerabilities

### Quality Metrics
- All SOLID principles applied
- All key patterns implemented (Event Sourcing, CQRS, Hexagonal)
- Comprehensive error handling
- Full observability stack
- Complete documentation

### Operational Metrics
- System runs stable for 24+ hours
- Can replay events successfully
- Can rebuild vector index from events
- DLQ handles failures gracefully
- Alerts fire correctly

---

## Notes

### Pattern Application Summary
1. **SOLID**: Applied throughout with SRP (single-purpose services), OCP (extensible views), LSP (swappable components), ISP (focused endpoints), DIP (abstract interfaces)
2. **Event Sourcing**: Events are source of truth in Redpanda
3. **CQRS**: Write (events) separated from reads (Materialize views)
4. **Hexagonal**: Core logic isolated, external dependencies via adapters
5. **TDD**: Test-first development for all components
6. **Reliability**: Retries, circuit breakers, DLQ, idempotency
7. **Observability**: Tracing, metrics, structured logs

### Dependencies
- Python 3.11+
- Docker & Docker Compose
- 6-8 GB RAM
- All external dependencies managed via pip

### Repository Layout
```
stream-lakehouse-rag/
├── api/                    # REST API service
├── embedder/               # Vector embedding worker
├── rag/                    # RAG service
├── mz/                     # Materialize SQL scripts
├── utils/                  # Shared utilities
├── schemas/                # JSON schemas
├── tools/                  # Admin/ops tools
├── tests/                  # E2E tests
├── docs/                   # Documentation
│   ├── patterns/          # Pattern docs (SOLID, TDD, etc.)
│   ├── purpose.md
│   ├── architecture.md
│   ├── events.md
│   ├── operations.md
│   ├── best-practices.md
│   ├── testing.md
│   └── troubleshooting.md
├── docker-compose.yml
├── Makefile
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
├── SPRINT_PLAN.md         # This file
└── CONTRIBUTING.md
```
