# Stream Lakehouse RAG – Ops Version Delivery Plan

## Related Documentation

This document is part of the v2 Ops Version documentation suite:

- **[v2-ops-version.md](v2-ops-version.md)**: Product blueprint and functional specifications
- **[v2-ops-architecture.md](v2-ops-architecture.md)**: Detailed solution architecture and technical design
- **[v2-ops-project-plan.md](v2-ops-project-plan.md)** (this document): High-level project milestones and workstreams
- **[v2-ops-execution-plan.md](v2-ops-execution-plan.md)**: Detailed sprint-by-sprint execution roadmap with tasks

**Quick Navigation**:
- For **product requirements and scope**, see [v2-ops-version.md](v2-ops-version.md)
- For **technical architecture details**, see [v2-ops-architecture.md](v2-ops-architecture.md)
- For **day-by-day execution with task breakdowns**, see [v2-ops-execution-plan.md](v2-ops-execution-plan.md)

---

## 1. Objectives & Success Criteria
- Deliver the "Agency OS" operations release described in `docs/v2-ops-version.md` on top of the v2.0 platform baseline (`MIGRATION_GUIDE.md`, `V2_RELEASE_SUMMARY.md`).
- Provide end-to-end capabilities from pre-sales through post-project marketing with event-sourced back office automation, client-facing portal, and scoped RAG assistants.
- Ship production-ready infrastructure, developer experience, and observability that match v2.0 quality standards.

**Success Indicators**
- Command + read APIs cover all aggregates and canonical events in the blueprint.
- Materialize views power client/staff portals with row-level security and SLA dashboards.
- RAG assistants deliver grounded outputs using scoped embeddings per client/project.
- CI/CD reuses v2 pipelines; all services pass build, lint, test, and integration checks.

## 2. Assumptions, Constraints, Dependencies
- Platform already upgraded to Python 3.11+, structured logging, and shared exception hierarchy (per migration guide).
- Docker Compose driven local-first environment; Kubernetes manifests remain optional.
- No cross-client RAG search in v1 Ops release; all vector indexes are client scoped.
- Payments handled internally (no external processor integration in this phase).
- Dead-letter topics, pre-commit, and testing practices from v2 remain mandatory.

## 3. Milestones & Timeline (indicative 12-week roadmap)
1. **Foundation & Tooling Ready (Week 1-2)** – Environment, repo scaffolding, CI updates.
2. **Domain Event Contracts Complete (Week 3-4)** – Aggregates, schemas, command handlers.
3. **CQRS Views & API Beta (Week 5-7)** – Materialize pipelines, read APIs, portal stubs.
4. **RAG & Knowledge Ops (Week 8-9)** – Embedding workers, scoped assistants, evaluations.
5. **Portal & Ops Automation GA (Week 10-11)** – Client portal flows, invoicing loop.
6. **Stabilization & Launch (Week 12)** – Hardening, DR runbook, ops handoff.

## 4. Workstreams & Task Breakdown

### 4.1 Platform & Developer Experience
- Finalize repo layout per blueprint (`apps/`, `services/`, `infra/`, `libs/`).
- Ensure `.pre-commit-config.yaml`, `pyproject.toml`, Make targets support new paths.
- Harden shared logging/exception modules for multi-service context (correlation IDs, tenancy metadata).
- Update local/dev Docker images, pinned versions, and secrets management.
- Acceptance: `make lint`, `make test`, `make up` succeed across all services; logs emit JSON with tenant claims.

### 4.2 Domain Modeling & Event Design
- Define Pydantic schemas for aggregates/events listed in sections 4–6 of the blueprint.
- Create Redpanda topic conventions, partitioning, retention, and dead-letter queues.
- Implement command handlers per aggregate with validation/business rules (stages, approvals, billing triggers).
- Model sagas/policies (section 16) as orchestrated workflows with compensations.
- Acceptance: contract tests covering event lifecycles; documentation of event versions and schemas in `/libs/schemas`.

### 4.3 Materialize Views & Data Projections
- Model read-side SQL for Accounts, Projects, Deliverables, Finance metrics, and SLA dashboards.
- Implement change data capture connectors (Redpanda → Materialize); manage schemas via migrations.
- Expose view layer through `services/api-read` with filtering by tenant and role.
- Acceptance: integration suite verifying view freshness <5s, finance calculations, and role-based filters.

### 4.4 API Gateways & Service Layer
- Build command API (`services/api_command`) with REST/WS endpoints mapped to command bus and sagas.
- Implement read API with versioned routes, serialization aligned with portal needs.
- Add middleware: auth placeholder (JWT-ready), rate limits (`slowapi`), correlation propagation (`structlog`, OTEL).
- Acceptance: OpenAPI docs published, smoke tests for primary flows (opportunity creation → invoice issuance).

### 4.5 Embedding & RAG Services
- Extend embedding worker to ingest proposals, SOWs, status reports, case study artefacts.
- Implement client/project scoped vector collections in Qdrant; enforce metadata filters.
- Build prompt templates for proposal drafting, status updates, retros, and FAQs.
- Add evaluation harness (seed set of Q/A, assert grounded references) with CI gating.
- Acceptance: RAG API returns references with deterministic tests; hallucination rate <5% on evaluation suite.

### 4.6 Client & Staff Portals
- Scaffold Next.js portal (client/staff workspaces) with authentication stubs.
- Implement dashboards for project health, deliverables, invoice ledger, and Ask-AI chat.
- Integrate read API, push updates via SSE/WebSocket where required.
- Acceptance: end-to-end UX demo flows for client and internal PM roles; accessibility checks (WCAG AA).

### 4.7 Finance & Ops Automations
- Automate invoice issuance triggers (deposit, milestones, time & materials entries).
- Compute AR aging and payment reminders; integrate with email/notification service.
- Implement closure workflows: NPS survey, retro draft, case study pipeline.
- Acceptance: scenario tests covering contract to closure (section 16), auditable logs for finance actions.

### 4.8 Observability, Security, & Resilience
- Enable OTEL tracing across services; route to local collector with export stubs.
- Define structured audit log schema including tenant IDs and user context.
- Implement retry/circuit breaker policies for downstream services per `shared/exceptions.py`.
- Add runbooks for dead-letter processing, data backfills, SLA escalations.
- Acceptance: dashboards (Grafana/Loki placeholders), chaos test showing graceful degradation, runbook reviewed.

### 4.9 Quality Assurance & Launch Readiness
- Expand automated testing: unit, contract, integration (docker-compose), and acceptance suites.
- Create fixture data + `scripts/seed.py` for demo environments.
- Conduct non-functional tests: load (burst commands), failover (Redpanda broker restart), security checks.
- Compile launch checklist (documentation, DR rehearsal, stakeholder sign-off).
- Acceptance: CI green, UAT sign-off recorded, launch checklist completed.

## 5. Deliverables & Documentation
- `docs/v2-ops-version.md` remains the blueprint; this plan tracked in `docs/v2-ops-project-plan.md` with status updates.
- Architecture decision records for major choices (tenancy, auth placeholder, portal tech).
- Runbooks, onboarding guides, and API reference updates.

## 6. Risks & Mitigations
- **Complex event orchestration** – mitigate with contract tests and saga state diagrams.
- **Materialize performance bottlenecks** – stage load tests early; tune indexes and compaction.
- **RAG data leakage** – enforce metadata filters, redaction pipeline, manual red team review.
- **Portal scope creep** – lock MVP feature set, track enhancements separately.
- **Dependency drift** – lock versions in `pyproject.toml`, nightly dependency CI.

## 7. Governance & Communication
- Weekly ops version steering sync; surface risks/blockers.
- Kanban/Sprint boards per workstream with Definition of Ready/Done aligned to acceptance criteria.
- Demo at end of each milestone; maintain public changelog entries for transparency.

## 8. Next Actions
1. Stand up repo scaffolding updates (Section 4.1) and validate CI.
2. Kick off domain modeling workshops to finalize event schemas.
3. Prepare Materialize proof-of-concept to validate projections and latency targets.
4. Draft RAG evaluation datasets and acceptance thresholds.
