# Sprint One Testing Strategy — Domain Core

## 1. Sprint Scope Recap
Sprint 1 covers Phase 1 (Domain Core) milestones from `docs/v2-ops-execution-plan.md`, including:
- CRM event schema design and JSON Schema exports (Sprint 1.1 §3.1.1).
- Aggregate implementations for Account, Opportunity, and Proposal (Sprint 1.1 §3.1.2).
- Kafka/Redpanda topic provisioning with DLQs (Sprint 1.1 §3.1.3).
- Command API endpoints, middleware, and OpenAPI docs (Sprint 1.2 §3.2.1).
- Command handlers with idempotency and tracing (Sprint 1.2 §3.2.2).
- End-to-end integration and load testing for the CRM happy path (Sprint 1.2 §3.2.3).

## 2. Testing Objectives
- Guarantee canonical events and aggregates enforce business rules and schema compatibility.
- Ensure command APIs emit validated events with idempotency and observability instrumentation.
- Validate Redpanda topics, DLQs, and consumers operate reliably under load.
- Provide regression coverage for the CRM lifecycle: account → opportunity → proposal draft/share/sign.

## 3. Quality Gates & Exit Criteria
1. **Schema validation** — All CRM events pass JSON Schema checks and version compatibility suites.
2. **Aggregate coverage** — Unit tests exercise 100% of business-rule branches for Account, Opportunity, Proposal.
3. **Command resilience** — Duplicate commands (idempotency key) return cached responses; retries logged with correlation IDs.
4. **Event delivery** — Command handlers emit events to the expected Redpanda topics; DLQ routing verified.
5. **E2E flow** — Automated test covers full CRM journey with error handling for invalid stage transitions.
6. **Performance** — Load test sustains 100 concurrent requests with p95 <200ms, no handler failures.

## 4. Test Inventory
| ID | Category | Description | Type | Owner | Tooling / Command |
|----|----------|-------------|------|-------|-------------------|
| S1-T01 | Event Schemas | Validate Pydantic + JSON Schema generation for CRM events; ensure backwards compatibility fixtures. | Automated | Backend Eng | `pytest -m schema tests/domain/test_events.py` |
| S1-T02 | Aggregate Rules | Unit tests for Account, Opportunity, Proposal aggregates exercising invariants and state transitions. | Automated | Backend Eng | `pytest -m unit tests/domain/test_aggregates.py` |
| S1-T03 | Kafka Topics | Provision topics in ephemeral Redpanda, assert configs (partitions, retention, DLQ). | Automated | Data Eng | `pytest -m integration tests/kafka/test_topics.py` |
| S1-T04 | Command API | Integration tests hitting FastAPI endpoints, verifying responses, emitted events, OpenAPI examples. | Automated | Backend Eng | `pytest -m integration tests/api/test_command_api.py` |
| S1-T05 | Idempotency & Retry | Tests mimicking duplicate command submissions and transient failures, verifying cached responses and retry logging. | Automated | Backend Eng | `pytest -m integration tests/api/test_command_idempotency.py` |
| S1-T06 | E2E CRM Flow | Scenario: create account → opportunity → advance stage → draft/share/sign proposal. Validate emitted event sequence. | Automated | QA Eng | `pytest -m e2e tests/e2e/test_crm_flow.py` |
| S1-T07 | Load Test | k6/Locust script hitting command endpoints at 100 RPS; record latency metrics. | Automated | QA Eng | `make load-test-crm` (wraps k6) |
| S1-T08 | Logging & Tracing | Smoke test to ensure `structlog` entries include `tenant_id`, `correlation_id`, traces exported. | Automated | Platform Eng | `pytest -m integration tests/observability/test_command_tracing.py` |

## 5. Test Execution Plan
- Integrate S1-T01–S1-T06 into CI `domain-core` pipeline triggered by changes to `services/api_command`, `libs/schemas`, `libs/eventbus`.
- Schedule nightly load test (S1-T07) against staging cluster; capture metrics in Grafana.
- Add pre-merge checklist requiring schema diff review and DLQ validation evidence.

## 6. Defect Handling & Reporting
- File defects with label `sprint-1` and severity (Critical blocks release).
- Hotfix window within sprint: prioritize schema or eventing bugs; regression suites rerun after fix.
- Review defect trends during Sprint 1 retrospective to adjust guardrails.

## 7. Next Steps After Sprint 1
- Expand schema registry tooling for additional domains (Delivery, Finance).
- Prepare migration scripts for introducing event versioning to downstream consumers.
- Update onboarding materials with new command/API examples.
