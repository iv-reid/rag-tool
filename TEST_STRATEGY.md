# Test Strategy: Shared & Libs Modules

## Executive Summary

This document outlines the comprehensive testing strategy for the Stream Lakehouse RAG platform's shared utilities and library modules. Our goal is to achieve >90% code coverage while discovering critical vulnerabilities through systematic testing, fuzzing, and property-based testing.

**Current Status:**
- Shared Module: 0% coverage → Target: >90%
- Libs Module: 14.8% coverage → Target: >90%

**Testing Philosophy:**
Break the code before users do through adversarial testing, boundary analysis, and security-focused fuzzing.

---

## Risk Assessment

### Critical Risk Areas (Priority 1 - MUST TEST)

| Component | Risk Level | Failure Modes | Impact |
|-----------|-----------|---------------|--------|
| **shared/auth.py** | CRITICAL | Token forgery, algorithm confusion, timing attacks | Authentication bypass, privilege escalation |
| **libs/auth/jwt.py** | CRITICAL | JWT injection, weak secrets, expiration bypass | Complete security compromise |
| **libs/auth/permission_service.py** | HIGH | Authorization bypass, policy confusion | Unauthorized access to resources |
| **libs/eventbus/producer.py** | HIGH | Message loss, duplicate delivery, partition errors | Data inconsistency, event loss |
| **libs/eventbus/consumer.py** | HIGH | Offset commit failures, deserialization errors | Message reprocessing, data corruption |
| **libs/saga/state_machine.py** | HIGH | Compensation failures, state corruption | Business process failures |
| **shared/middleware.py** | MEDIUM | Error handling bypass, CORS misconfiguration | Security vulnerabilities |
| **libs/clients/base.py** | MEDIUM | Retry storms, timeout mishandling | Service degradation |

### Security Vulnerabilities to Test

1. **Authentication/Authorization:**
   - JWT algorithm confusion (HS256 vs RS256)
   - Token tampering and forgery
   - Weak secret detection
   - Timing attacks on token validation
   - Permission escalation
   - Cross-account access

2. **Input Validation:**
   - JSON injection in events
   - SQL injection via client inputs
   - Path traversal in correlation IDs
   - XSS via error messages
   - Buffer overflow in message sizes

3. **Distributed Systems:**
   - Race conditions in saga compensation
   - Deadlocks in event processing
   - Split-brain scenarios
   - Message replay attacks
   - Duplicate event handling

---

## Test Pyramid Distribution

```
    /\
   /  \     E2E Tests (10%)
  /____\    - Full workflow integration
 /      \   - End-to-end saga execution
/________\  - Multi-service scenarios

Integration Tests (20%)
- HTTP client integration with mock servers
- Kafka producer/consumer integration
- Middleware chain processing
- Permission policy integration

Unit Tests (70%)
- Individual function testing
- Error path coverage
- Boundary condition testing
- Security vulnerability testing
```

---

## Test Categories

### 1. Unit Tests (70% of tests)

**Scope:** Individual functions, classes, and methods in isolation

**Coverage Requirements:**
- Happy path: 100%
- Error paths: 100%
- Edge cases: 100%
- Security scenarios: 100%

**Key Focus Areas:**
- JWT token generation and validation
- Exception hierarchy and error context
- Retry logic and backoff calculation
- Middleware request/response processing
- Saga state transitions

### 2. Integration Tests (20% of tests)

**Scope:** Multiple components working together

**Coverage Requirements:**
- HTTP client + mock server
- Kafka producer + consumer
- Middleware chain
- Permission service + policies
- Saga orchestration with real steps

**Key Focus Areas:**
- End-to-end request flow through middleware
- Event publishing and consumption
- Authorization checks across resources
- Distributed tracing propagation

### 3. Property-Based Tests (Fuzzing)

**Scope:** Automated input generation to discover edge cases

**Target Components:**
- JWT parsing (malformed tokens)
- JSON deserialization (invalid payloads)
- Retry logic (extreme parameters)
- State machine transitions (invalid states)

**Tools:**
- Hypothesis for property-based testing
- Custom fuzzers for JWT and JSON

### 4. Security Tests

**Scope:** Vulnerability discovery and exploit prevention

**Test Types:**
- JWT algorithm confusion attacks
- Token tampering detection
- Timing attack resistance
- Permission bypass attempts
- Event injection attacks
- XSS/injection in error messages

---

## Module-by-Module Testing Strategy

### Phase 1: Shared Module

#### 1.1 shared/auth.py

**Test File:** `shared/tests/test_auth.py`

**Test Cases:**
1. Token Creation
   - Valid access token generation
   - Valid refresh token generation
   - Token contains required claims (sub, role, exp, iat, jti)
   - Token expiration times are correct
   - JTI is unique across tokens

2. Token Validation
   - Valid token passes verification
   - Expired token raises HTTPException
   - Invalid signature raises HTTPException
   - Wrong algorithm raises HTTPException
   - Revoked token raises HTTPException
   - Wrong token type raises HTTPException

3. Security Tests
   - Algorithm confusion attack (HS256 → none)
   - Token tampering detection
   - Weak secret detection (< 32 chars)
   - Missing JWT_SECRET with ALLOW_INSECURE_JWT=false

4. Token Revocation
   - Revoked tokens are rejected
   - Revocation list is checked

5. Token Refresh
   - Valid refresh token generates new tokens
   - Old refresh token is revoked
   - Invalid refresh token raises error

6. Role-Based Access
   - require_role accepts matching role
   - require_role rejects non-matching role
   - require_role rejects missing role

**Fuzzing:**
- Malformed JWT strings (random bytes, truncated, corrupted)
- Extreme expiration values (negative, overflow)
- Special characters in user_id and role

#### 1.2 shared/exceptions.py

**Test File:** `shared/tests/test_exceptions.py`

**Test Cases:**
1. Exception Hierarchy
   - All exceptions inherit from StreamLakehouseError
   - Exception details are preserved
   - String representation includes details

2. Error Context
   - Details dictionary is stored correctly
   - Nested exceptions preserve context
   - Error codes are generated correctly

3. Retry Logic
   - is_retryable correctly identifies retryable errors
   - Non-retryable errors return False
   - Edge cases (mixed inheritance)

4. API Errors
   - Status codes match exception types
   - Error serialization for API responses

#### 1.3 shared/middleware.py

**Test File:** `shared/tests/test_middleware.py`

**Test Cases:**
1. SecurityHeadersMiddleware
   - All security headers are set
   - Header values are correct
   - Headers persist through error responses

2. CorrelationIDMiddleware
   - Generates correlation ID if missing
   - Preserves existing correlation ID
   - Adds correlation ID to response headers
   - Sets correlation ID in logging context

3. RequestTimingMiddleware
   - Tracks request duration
   - Adds X-Process-Time header
   - Logs request start and completion

4. ErrorHandlingMiddleware
   - Catches and formats APIError
   - Catches StreamLakehouseError
   - Catches unexpected exceptions
   - Returns proper JSON error responses

5. MetricsMiddleware
   - Tracks request counts per endpoint
   - Tracks request durations
   - Returns metrics correctly

6. RequestValidationMiddleware
   - Rejects oversized payloads
   - Validates content-type
   - Allows valid requests

7. Integration Tests
   - Multiple middleware chain correctly
   - CORS + Security + Timing work together
   - Error handling catches errors from other middleware

#### 1.4 shared/retry.py

**Test File:** `shared/tests/test_retry.py`

**Test Cases:**
1. Successful Retry
   - Function succeeds on first try
   - Function succeeds on retry
   - Function retries correct number of times

2. Max Retries Exceeded
   - Raises original exception after max retries
   - Attempt count is correct

3. Backoff Calculation
   - Exponential backoff increases correctly
   - Sleep times are within expected ranges

4. Exception Filtering
   - Only specified exceptions trigger retry
   - Other exceptions propagate immediately

**Property Tests:**
- Random retry counts (0-100)
- Random backoff factors (0.1-10)
- Intermittent failures

#### 1.5 shared/tracing.py

**Test File:** `shared/tests/test_tracing.py`

**Test Cases:**
1. Tracer Initialization
   - Tracer is created with service name
   - Jaeger exporter is configured
   - TracerProvider is set globally

2. Span Creation
   - Spans are created with correct names
   - Spans contain expected attributes
   - Spans are exported to Jaeger

3. Context Propagation
   - Trace context propagates across function calls
   - Span hierarchy is correct (parent/child)

---

### Phase 2: Libs Module

#### 2.1 libs/auth/jwt.py

**Test File:** `libs/auth/tests/test_jwt.py`

**Test Cases:**
1. Token Generation
   - Access token with all claims
   - Refresh token with correct expiration
   - Extra claims are included
   - JTI is unique

2. Token Decoding
   - Valid token decodes correctly
   - Expired token raises JWTExpiredSignatureError
   - Invalid token raises JWTValidationError
   - Wrong token type raises JWTValidationError

3. Security Tests
   - Weak secret detection (< 32 chars)
   - Algorithm confusion (none, RS256)
   - Token tampering (modified claims)
   - Signature validation

4. Configuration
   - Environment variables are loaded
   - ALLOW_INSECURE_JWT warning is raised
   - Default values are correct

**Fuzzing:**
- Random JWT strings (base64, invalid JSON, corrupted)
- Extreme expiration times
- Malicious payloads (injection attempts)
- Very long tokens (buffer overflow)

#### 2.2 libs/auth/tests/test_permission_service.py

**Test File:** `libs/auth/tests/test_permission_service.py`

**Test Cases:**
1. Authorization Checks
   - Authorized actions succeed
   - Unauthorized actions raise AuthorizationError
   - Missing policy returns False

2. Policy Registration
   - Custom policies can be registered
   - Registered policies are used

3. CRUD Operations
   - can_create checks work
   - can_read checks work
   - can_update checks work
   - can_delete checks work

4. Resource-Specific Logic
   - Account policy logic
   - Opportunity policy logic
   - Proposal policy logic

5. Error Handling
   - Policy errors are caught and logged
   - Returns False on policy error

#### 2.3 libs/clients/base.py

**Test File:** `libs/clients/tests/test_base.py`

**Test Cases:**
1. HTTP Methods
   - GET requests work
   - POST requests work
   - PUT requests work
   - DELETE requests work

2. Request Headers
   - Authorization header is set
   - Content-Type is correct
   - Correlation ID is propagated
   - User-Agent is set

3. Error Handling
   - 400 raises BadRequestError
   - 404 raises NotFoundError
   - 429 raises TooManyRequestsError
   - Other errors raise APIError

4. Retry Logic
   - Retries on transient failures
   - Exponential backoff works
   - Max retries is respected
   - Non-retryable errors fail immediately

5. Timeout Handling
   - Timeout raises APIError
   - Timeout duration is configurable

6. Tracing
   - Spans are created for requests
   - Attributes are set correctly
   - Errors are marked in spans

**Integration Tests:**
- Mock HTTP server responses
- Test retry behavior with flaky server
- Test timeout with slow server

#### 2.4 libs/clients/command_api.py

**Test File:** `libs/clients/tests/test_command_api.py`

**Test Cases:**
1. CRM Operations
   - create_account
   - create_opportunity
   - advance_opportunity_stage

2. Proposal Operations
   - draft_proposal
   - share_proposal
   - sign_proposal

3. Project Operations
   - start_project
   - submit_deliverable
   - approve_deliverable

4. Finance Operations
   - issue_invoice
   - record_payment

5. Error Scenarios
   - Invalid parameters
   - Server errors
   - Network failures

#### 2.5 libs/clients/query_api.py

**Test File:** `libs/clients/tests/test_query_api.py`

**Test Cases:**
1. Pipeline Views
   - get_pipeline with filters
   - Pagination works

2. Project Views
   - get_project_health
   - get_projects with filters

3. Finance Views
   - get_ar_aging
   - get_invoices

4. Client Portal
   - get_client_portal_data
   - get_client_projects
   - get_client_deliverables
   - get_client_invoices

#### 2.6 libs/clients/rag_api.py

**Test File:** `libs/clients/tests/test_rag_api.py`

**Test Cases:**
1. Ask Operations
   - ask with question
   - ask with project scope
   - ask with client scope

2. Streaming (TODO)
   - ask_streaming raises NotImplementedError

3. Draft Operations
   - draft_proposal
   - draft_status_report

4. Search Operations
   - search_documents
   - search with filters

#### 2.7 libs/eventbus/producer.py

**Test File:** `libs/eventbus/tests/test_producer.py`

**Test Cases:**
1. Connection
   - Producer connects to Kafka
   - Connection failure raises KafkaConnectionError

2. Event Publishing
   - Events are published successfully
   - Partition key is extracted from aggregate.id
   - Custom partition key works
   - Metadata is returned

3. Error Handling
   - Missing partition key raises ValueError
   - Kafka errors raise EventPublishError
   - Error details are logged

4. Tracing
   - Spans are created for publish
   - Attributes are set correctly

5. Producer Lifecycle
   - flush works
   - close works

**Integration Tests:**
- Mock Kafka broker
- Test actual message delivery
- Test retry on failure

#### 2.8 libs/eventbus/consumer.py

**Test File:** `libs/eventbus/tests/test_consumer.py`

**Test Cases:**
1. Connection
   - Consumer connects to Kafka
   - Connection failure raises KafkaConnectionError

2. Event Consumption
   - Events are polled successfully
   - Events are deserialized correctly
   - Metadata is added to events

3. Offset Management
   - Manual commit works
   - Auto-commit is disabled
   - Offset commit failures raise OffsetCommitError

4. Correlation ID
   - Correlation ID is extracted from event
   - Correlation ID is set in logging context
   - Correlation ID is cleared after processing

5. Seek Operations
   - seek_to_beginning works
   - seek_to_end works

6. Pause/Resume
   - pause works
   - resume works

7. Event Processing Loop
   - process_events calls handler
   - Auto-commit works
   - Graceful shutdown on interrupt

8. Error Handling
   - Deserialization errors raise MessageSerializationError
   - Poll errors raise ConsumerError

**Integration Tests:**
- Mock Kafka with test messages
- Test offset commit behavior
- Test consumer group coordination

#### 2.9 libs/eventbus/dlq.py

**Test File:** `libs/eventbus/tests/test_dlq.py`

**Test Cases:**
1. DLQ Handler
   - Events are sent to DLQ topic
   - DLQ topic naming is correct
   - Error metadata is captured
   - Stack traces are included
   - Retry count is tracked

2. Retry Logic
   - is_retryable checks work
   - Max retries prevents retry
   - Retryable errors can be retried

3. Event Extraction
   - Original event is extracted
   - Error info is extracted
   - Retry count is extracted

4. DLQ Retry Handler
   - Retryable events are republished
   - Non-retryable events are skipped
   - Retry failures are logged

**Integration Tests:**
- Full DLQ flow (fail → DLQ → retry)
- Test with mock Kafka

#### 2.10 libs/saga/state_machine.py

**Test File:** `libs/saga/tests/test_state_machine.py`

**Test Cases:**
1. Saga Execution
   - All steps execute successfully
   - State transitions are correct
   - Context is updated with step results
   - Compensation actions are stored

2. Step Retry
   - Steps retry on failure
   - Exponential backoff works
   - Max retries is respected

3. Timeout Handling
   - Step timeout raises SagaTimeoutError
   - Saga timeout is enforced
   - Timeout triggers compensation

4. Compensation
   - Compensation executes in reverse order
   - All compensation actions run
   - Compensation errors are collected

5. State Management
   - Saga can be serialized
   - Saga can be deserialized
   - Saga can be resumed

6. Error Scenarios
   - Step failure triggers compensation
   - Multiple step failures
   - Compensation failures

**Property Tests:**
- Random number of steps
- Random failure points
- Random compensation failures

---

## Testing Tools & Frameworks

### Core Testing
- **pytest**: Test runner and framework
- **pytest-asyncio**: Async test support
- **pytest-cov**: Coverage reporting
- **pytest-mock**: Mocking utilities

### HTTP Testing
- **httpx**: Async HTTP client (already used)
- **respx**: HTTP mocking for httpx

### Kafka Testing
- **kafka-python**: Kafka client (already used)
- **unittest.mock**: Mock Kafka components

### Fuzzing & Property Testing
- **hypothesis**: Property-based testing
- **atheris**: Coverage-guided fuzzing (optional)

### Security Testing
- **Custom JWT fuzzers**: Generate malicious tokens
- **Boundary value analysis**: Test edge cases

---

## Coverage Goals

| Module | Current | Target | Priority |
|--------|---------|--------|----------|
| shared/auth.py | 0% | 95% | P0 |
| shared/exceptions.py | 0% | 90% | P1 |
| shared/middleware.py | 0% | 90% | P1 |
| shared/retry.py | 0% | 95% | P2 |
| shared/tracing.py | 0% | 85% | P2 |
| libs/auth/jwt.py | Unknown | 95% | P0 |
| libs/auth/permission_service.py | Unknown | 90% | P1 |
| libs/clients/base.py | Unknown | 90% | P1 |
| libs/clients/command_api.py | Unknown | 85% | P2 |
| libs/clients/query_api.py | Unknown | 85% | P2 |
| libs/clients/rag_api.py | Unknown | 85% | P2 |
| libs/eventbus/producer.py | Unknown | 90% | P1 |
| libs/eventbus/consumer.py | Unknown | 90% | P1 |
| libs/eventbus/dlq.py | Unknown | 90% | P1 |
| libs/saga/state_machine.py | Unknown | 90% | P1 |

**Overall Target: >90% coverage across all modules**

---

## Test Execution Plan

### Phase 1: Shared Module (Days 1-2)
1. test_auth.py (4 hours)
2. test_exceptions.py (2 hours)
3. test_middleware.py (3 hours)
4. test_retry.py (1 hour)
5. test_tracing.py (2 hours)

### Phase 2: Libs Module (Days 3-5)
1. test_jwt.py (3 hours)
2. test_permission_service.py (3 hours)
3. test_base.py (3 hours)
4. test_command_api.py (2 hours)
5. test_query_api.py (2 hours)
6. test_rag_api.py (2 hours)
7. test_producer.py (3 hours)
8. test_consumer.py (3 hours)
9. test_dlq.py (3 hours)
10. test_state_machine.py (3 hours)

### Phase 3: Coverage Analysis & Bug Fixes (Day 6)
1. Run full coverage report
2. Identify gaps
3. Add missing tests
4. Fix discovered bugs

---

## Success Metrics

### Quantitative
- ✅ >90% code coverage across all modules
- ✅ >200 total test cases
- ✅ 0 critical security vulnerabilities
- ✅ <5 medium security vulnerabilities
- ✅ 100% happy path coverage
- ✅ 100% error path coverage

### Qualitative
- ✅ All tests run in CI/CD
- ✅ Tests are maintainable and readable
- ✅ Discovered bugs are documented and fixed
- ✅ Security vulnerabilities are reported with severity
- ✅ Test execution time < 5 minutes

---

## Discovered Vulnerabilities (To Be Updated)

### CRITICAL
- TBD

### HIGH
- TBD

### MEDIUM
- TBD

### LOW
- TBD

---

## CI/CD Integration

### Test Commands
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=shared --cov=libs --cov-report=html --cov-report=term

# Run specific module
pytest shared/tests/
pytest libs/auth/tests/

# Run with verbose output
pytest -v

# Run parallel
pytest -n auto
```

### Coverage Thresholds
```ini
[coverage:run]
branch = True
source = shared, libs
omit = */tests/*, */migrations/*

[coverage:report]
fail_under = 90
show_missing = True
```

---

## Maintenance & Updates

This test strategy should be updated:
1. When new modules are added
2. When vulnerabilities are discovered
3. After major refactoring
4. Quarterly security review

**Last Updated:** 2025-10-20
**Owner:** Test & Fuzz Engineering Team
