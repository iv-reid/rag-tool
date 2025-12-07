# End-to-End Test Suite
## Stream Lakehouse RAG System

Comprehensive E2E testing for the complete RAG pipeline, saga workflows, API integration, and multi-service communication.

---

## Quick Start

### Run All E2E Tests (with mocks)

```bash
pytest tests/e2e/ -v
```

### Run Specific Test Module

```bash
# RAG pipeline tests
pytest tests/e2e/test_rag_pipeline_complete.py -v

# Saga workflow tests
pytest tests/e2e/test_saga_workflows.py -v

# API integration tests
pytest tests/e2e/test_api_integration.py -v

# Multi-service tests
pytest tests/e2e/test_multi_service.py -v
```

### Run with Docker Compose (full stack)

```bash
# Start services and run tests
docker-compose -f docker-compose.e2e.yml up --abort-on-container-exit

# Cleanup
docker-compose -f docker-compose.e2e.yml down -v
```

---

## Test Modules

### 1. test_rag_pipeline_complete.py (6 tests)

Tests the complete RAG pipeline from document ingestion to answer generation.

- ✅ Full RAG pipeline happy path
- ✅ Error handling with DLQ
- ✅ Data flow verification across layers
- ✅ Circuit breaker and retry logic
- ✅ Concurrent query performance
- ✅ Document update and delete flow

### 2. test_saga_workflows.py (5 tests)

Tests saga orchestration with compensation logic.

- ✅ Contract signing saga - happy path
- ✅ Contract signing saga - compensation
- ✅ Deliverable workflow - happy path
- ✅ Deliverable workflow - vector cleanup
- ✅ Saga state persistence and recovery

### 3. test_api_integration.py (8 tests)

Tests API endpoints, authentication, and authorization.

- ✅ API health check
- ✅ Item query with filtering
- ✅ Page query with language filter
- ✅ JWT authentication flow
- ✅ RBAC authorization
- ✅ Error handling and timeouts
- ✅ Create item command
- ✅ API performance benchmarks

### 4. test_multi_service.py (6 tests)

Tests integration across multiple services.

- ✅ Full multi-service RAG flow
- ✅ Event bus communication
- ✅ Data consistency across services
- ✅ Service health and circuit breaker
- ✅ Cross-service transactions
- ✅ Performance under load

---

## Test Environment

### Infrastructure Services

The E2E tests require the following services (provided by docker-compose.e2e.yml):

- **PostgreSQL 16** - Database (port 5434)
- **Redpanda** - Kafka-compatible broker (port 19094)
- **Qdrant** - Vector database (port 6336)
- **API Service** - REST API (port 8001)
- **Embedder Service** - Document processing (optional)
- **RAG Service** - Query orchestration (port 9001, optional)

### Environment Variables

```bash
# Database
DATABASE_URL=postgresql://e2euser:e2epass@localhost:5434/e2edb

# Kafka
KAFKA_BROKERS=localhost:19094

# Qdrant
QDRANT_URL=http://localhost:6336

# Services
API_URL=http://localhost:8001
RAG_URL=http://localhost:9001

# Security
JWT_SECRET=e2e-test-secret-key-min-32-chars-long
ALLOW_INSECURE_JWT=true
```

---

## Fixtures

### Core Fixtures (conftest.py)

- **event_loop** - Session-scoped async event loop
- **db_connection** - PostgreSQL connection
- **clean_db** - Database cleanup before each test
- **kafka_producer** - Kafka event publisher
- **kafka_consumer** - Kafka event consumer
- **qdrant_client** - Qdrant client
- **qdrant_collection** - Isolated test collection
- **mock_llm** - Mock LLM client
- **item_factory** - Test item generator
- **event_factory** - Test event generator
- **api_client** - HTTP client for API
- **rag_client** - HTTP client for RAG
- **test_jwt_token** - JWT token for auth
- **auth_headers** - Pre-configured auth headers
- **perf_tracker** - Performance measurement

### Mock Services

- **MockEventProducer** - Mock Kafka producer
- **MockNotificationService** - Mock notifications
- **MockProposalRepository** - Mock proposal data
- **MockQdrantService** - Mock vector store
- **MockEmbedderService** - Mock embedding generation
- **MockLLMClient** - Mock LLM responses

---

## Utility Functions (utils.py)

### Retry and Polling

- `wait_for_condition()` - Poll until condition met
- `retry_async()` - Retry with exponential backoff
- `wait_for_kafka_message()` - Wait for specific Kafka message
- `wait_for_qdrant_points()` - Wait for Qdrant points

### Test Data Generation

- `generate_test_item()` - Generate realistic test items
- `generate_test_event()` - Generate Kafka events
- `generate_test_documents()` - Bulk test data

### Assertions

- `assert_event_structure()` - Validate event schema
- `assert_item_structure()` - Validate item schema
- `assert_vector_payload()` - Validate Qdrant payload

### Performance

- `measure_time()` - Context manager for timing
- `PerformanceMonitor` - Multi-operation tracking

### Validation

- `validate_kafka_event()` - Event validation
- `validate_qdrant_point()` - Vector validation

---

## Performance Benchmarks

### Latency Targets

| Operation | Target | Critical |
|-----------|--------|----------|
| API Health | < 100ms | 500ms |
| Simple Query | < 500ms | 2s |
| Complex Query | < 2s | 5s |
| Document Ingestion | < 3s | 10s |
| E2E RAG | < 5s | 15s |
| Saga Execution | < 10s | 30s |

### Throughput Targets

| Workload | Target | Critical |
|----------|--------|----------|
| API Requests | > 100/s | 50/s |
| Kafka Events | > 1000/s | 500/s |
| Vector Search | > 200/s | 100/s |

---

## Common Patterns

### Testing a Full Flow

```python
@pytest.mark.asyncio
async def test_my_e2e_flow(
    kafka_producer,
    qdrant_client,
    qdrant_collection,
    event_factory,
    perf_tracker,
):
    # ARRANGE: Create test data
    event = event_factory(item_id="test_123")

    # ACT: Execute flow
    with perf_tracker("kafka_publish"):
        kafka_producer.send("test-items", value=event)
        kafka_producer.flush()

    # Wait for processing
    await asyncio.sleep(2)

    # ASSERT: Verify results
    results = qdrant_client.scroll(
        collection_name=qdrant_collection,
        scroll_filter=Filter(...),
    )

    assert len(results[0]) > 0
```

### Testing Error Handling

```python
@pytest.mark.asyncio
async def test_error_handling(kafka_consumer):
    # Publish malformed event
    bad_event = {"id": "test", "missing": "required_fields"}

    # Verify DLQ
    kafka_consumer.subscribe(["test-items-dlq"])
    messages = kafka_consumer.poll(timeout_ms=5000)

    # Assert error captured
    assert len(messages) > 0
```

### Testing Performance

```python
@pytest.mark.asyncio
async def test_performance(api_client, perf_tracker):
    with perf_tracker("api_call"):
        response = await api_client("GET", "/items")

    # Assert latency
    assert perf_tracker.metrics[-1]["duration_seconds"] < 0.5
```

---

## Troubleshooting

### Tests Timeout Waiting for Services

**Problem:** Tests timeout waiting for Embedder/RAG service

**Solution:**
- Check service health: `docker-compose -f docker-compose.e2e.yml ps`
- View logs: `docker-compose -f docker-compose.e2e.yml logs embedder-e2e`
- Use mock services: Tests are designed to work with mocks

### Kafka Connection Refused

**Problem:** Cannot connect to Kafka broker

**Solution:**
- Verify Redpanda is healthy
- Check port mapping: `localhost:19094`
- Restart services: `docker-compose restart redpanda-e2e`

### Qdrant Collection Not Found

**Problem:** Qdrant collection doesn't exist

**Solution:**
- Ensure `qdrant_collection` fixture runs
- Check Qdrant health: `curl http://localhost:6336/health`
- Verify collection creation in test output

### Database Connection Error

**Problem:** Cannot connect to PostgreSQL

**Solution:**
- Verify PostgreSQL is running: `docker-compose ps postgres-e2e`
- Check connection string: `DATABASE_URL` environment variable
- Ensure tables created (see conftest.py)

### Saga Tests Fail on Recovery

**Problem:** Saga recovery tests fail

**Solution:**
- Verify `saga_state` table exists
- Use `clean_db` fixture
- Check saga state persistence in logs

---

## CI/CD Integration

### GitHub Actions

```yaml
- name: Run E2E Tests
  run: |
    docker-compose -f docker-compose.e2e.yml up -d
    docker-compose -f docker-compose.e2e.yml run --rm e2e-test-runner
    docker-compose -f docker-compose.e2e.yml down -v

- name: Upload Results
  uses: actions/upload-artifact@v3
  with:
    name: e2e-results
    path: test-results/
```

### GitLab CI

```yaml
e2e-tests:
  stage: test
  script:
    - docker-compose -f docker-compose.e2e.yml up --abort-on-container-exit
  artifacts:
    reports:
      junit: test-results/e2e-junit.xml
```

---

## Documentation

- **TEST_STRATEGY_E2E.md** - Comprehensive testing strategy
- **E2E_TEST_REPORT.md** - Implementation report with findings
- **docker-compose.e2e.yml** - Test environment configuration

---

## Contributing

### Adding New Tests

1. Choose appropriate test module
2. Use existing fixtures from conftest.py
3. Follow naming convention: `test_<functionality>_<scenario>`
4. Add docstring with purpose and flow
5. Include performance tracking where relevant
6. Update this README

### Test Structure

```python
@pytest.mark.asyncio
async def test_descriptive_name(fixtures):
    """
    Purpose: Brief description

    Flow:
    1. Step 1
    2. Step 2
    3. Step 3

    Expected: What should happen
    """
    # ARRANGE
    # Setup test data

    # ACT
    # Execute operation

    # ASSERT
    # Verify results
```

---

## License

Part of Stream Lakehouse RAG System
