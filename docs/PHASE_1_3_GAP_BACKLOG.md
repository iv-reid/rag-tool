# Phase 1-3 Implementation Backlog (Audit 2025-10-21)

This document captures the remaining gaps and enhancements required to finish the
Phase 1–3 deliverables for the Agency OS v2 execution plan. Items are grouped by
phase and ordered by severity.

## Phase 1 – Domain Core

- **Project Authorization Policy** (`libs/auth/permission_service.py`)
  - Missing mapping for `Resource.PROJECT`; all project reads/writes currently
    return `authorization.no_policy`.
  - *Fix*: Implement `ProjectPolicy` with ABAC rules and register it in the
    permission service.

- **Proposal Share/Sign State** (`services/api_command/domain/aggregates/proposal.py`)
  - Aggregate does not persist `shared_with` recipients, yet the policy expects
    this list during sign authorization.
  - *Fix*: Track recipients on share events and hydrate state so clients can be
    authorized to sign.

- **Aggregate Business Rules**
  - Accounts: missing update, archive, ownership transfer flows.
  - Opportunities: no probability recalculation, estimated value updates, or
    stakeholder management.
  - Projects: deliverable approval flow fabricates data (`_wait_for_approval`)
    with TODO comments instead of consuming real saga events.
  - *Fix*: Implement the outstanding domain methods and replace saga placeholders
    with event-driven logic.

- **Legacy Tests** (`docs/planning/DETAILED_TECHNICAL_GAPS.md`)
  - Existing API/e2e suites still bypass aggregates. Need new acceptance tests
    that assert event-store persistence and domain invariants.

## Phase 2 – CQRS & Read Models

- **Read API Startup/Health Checks** (`services/api_read/main.py`)
  - Lifespan TODOs for initializing pools/cache and verifying Materialize remain
    unimplemented; health endpoint returns placeholder statuses.
  - *Fix*: Wire actual connection checks and graceful teardown.

- **Project Risks View** (`services/api_read/routes/projects.py`)
  - Risks list is stubbed until an `mv_project_risks` view exists; responses are
    misleading.
  - *Fix*: Ship the Materialize view and hydrate risks; remove TODO fallback.

- **Client Portal Data Gaps** (`services/api_read/routes/clients.py`)
  - Recent deliverables/invoices return empty arrays because the underlying views
    are missing.
  - *Fix*: Implement `project_deliverables`/`account_invoices` views or provide
    equivalent queries.

- **Materialize Schema Alignment** (`mz/sources/*.sql`)
  - Views still target the old flat event structure; some fields (e.g., project
    status) are hard-coded.
  - *Fix*: Update JSON path extraction to match the new event envelope and adjust
    computed fields (`05_aggregate_latest_state.sql`).

- **Integration Tests**
  - No automated test publishes domain events and asserts they surface via Read
    API. Need an end-to-end smoke test harness.

## Phase 3 – RAG & Knowledge

- **SSE Streaming** (`rag/services/rag_orchestrator.py`, `rag/app.py`)
  - Streaming endpoint buffers the entire answer then emits a single chunk.
  - *Fix*: Generate token/paragraph level chunks and forward them immediately to
    the HTTP stream.

- **Embedder Durability** (`embedder/worker.py`)
  - Worker fabricates raw events for DLQ and lacks robust Kafka offset
    management/testing. Needs persisted payloads and replay strategy.

- **Evaluation & Integration Coverage** (`docs/v2-ops-execution-plan.md` 5.2.3)
  - RAG evaluation framework and Materialize/Qdrant integration tests are still
    TODO.

- **Portal/RAG Data Sources**
  - Client portal and project health features rely on missing Materialize views
    for risks, deliverables, and invoices.

---

Each item above should be closed before declaring the corresponding phase
complete. Use this backlog to drive upcoming sprints and update the execution
plan checkboxes once delivered.

