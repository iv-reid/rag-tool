# Stream Lakehouse RAG — Agency OS: Development Execution Plan

**Version**: 2.0 Ops Release
**Status**: Execution Roadmap
**Last Updated**: 2025-10-20
**Duration**: 12 weeks (3 months)

---

## Table of Contents

1. [Execution Overview](#1-execution-overview)
2. [Phase 0: Foundation (Week 1-2)](#2-phase-0-foundation-week-1-2)
3. [Phase 1: Domain Core (Week 3-4)](#3-phase-1-domain-core-week-3-4)
4. [Phase 2: CQRS & Read Models (Week 5-7)](#4-phase-2-cqrs--read-models-week-5-7)
5. [Phase 3: RAG & Knowledge (Week 8-9)](#5-phase-3-rag--knowledge-week-8-9)
6. [Phase 4: Portals & UX (Week 10-11)](#6-phase-4-portals--ux-week-10-11)
7. [Phase 5: Hardening & Launch (Week 12)](#7-phase-5-hardening--launch-week-12)
8. [Sprint Structure](#8-sprint-structure)
9. [Task Templates](#9-task-templates)
10. [Quality Gates](#10-quality-gates)
11. [Risk Management](#11-risk-management)

---

## 1. Execution Overview

### 1.1 Delivery Principles

- **Two-week sprints** with demos and retrospectives
- **Test-driven development** with >80% coverage requirement
- **Continuous integration** with automated quality gates
- **Incremental delivery** of end-to-end vertical slices
- **Documentation as code** updated with every feature

### 1.2 Team Structure (Recommended)

| Role | Responsibilities | FTE |
|------|------------------|-----|
| **Tech Lead** | Architecture, code review, unblocking | 1.0 |
| **Backend Engineer** | FastAPI services, event handlers | 2.0 |
| **Frontend Engineer** | Next.js portals, components | 1.0 |
| **Data Engineer** | Materialize views, Kafka topics | 0.5 |
| **QA Engineer** | Test automation, integration testing | 0.5 |
| **DevOps Engineer** | CI/CD, observability, infrastructure | 0.5 |

**Total**: 5.5 FTE

### 1.3 Milestone Timeline

```
Week  1  2  3  4  5  6  7  8  9  10 11 12
     [F][F][D][D][C][C][C][R][R][P][P][H]

F = Foundation
D = Domain Core
C = CQRS & Read Models
R = RAG & Knowledge
P = Portals & UX
H = Hardening & Launch
```

### 1.4 Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| **Test Coverage** | >80% | pytest-cov reports |
| **API Response Time** | <100ms p95 | Load testing |
| **View Freshness** | <5s lag | Materialize metrics |
| **RAG Accuracy** | >90% | Eval dataset |
| **Code Quality** | A grade | Ruff, mypy, bandit |
| **Documentation** | 100% API docs | OpenAPI completeness |

---

## 2. Phase 0: Foundation (Week 1-2)

**Goal**: Prepare repository, tooling, and infrastructure for rapid development

### 2.1 Sprint 0.1 (Week 1)

#### 2.1.1 Repository Restructuring

**Tasks:**
- [ ] Create monorepo structure per blueprint (`apps/`, `services/`, `libs/`)
- [ ] Move existing services to new structure
- [ ] Update import paths and dependencies
- [ ] Verify all services still build

**Acceptance Criteria:**
- All services build successfully
- Tests pass in new structure
- `make up` starts all services

**Time Estimate**: 3 days
**Assignee**: Tech Lead + Backend Engineer

#### 2.1.2 Shared Libraries Setup

**Tasks:**
- [ ] Create `libs/eventbus/` with Kafka producer/consumer wrappers
- [ ] Create `libs/schemas/` with base event/command Pydantic models
- [x] Create `libs/clients/` for inter-service communication (API clients + tests in place)
- [ ] Write unit tests for all library modules

**Acceptance Criteria:**
- Libraries importable after `pip install -e ".[dev]"`
- >90% test coverage
- Documentation with usage examples

**Time Estimate**: 4 days
**Assignee**: Backend Engineer

#### 2.1.3 CI/CD Pipeline Enhancement

**Tasks:**
- [ ] Add GitHub Actions workflow for monorepo (changed file detection)
- [ ] Configure matrix builds for each service
- [ ] Add security scanning (bandit, pip-audit) as required checks
- [ ] Set up Docker layer caching for faster builds

**Acceptance Criteria:**
- CI runs only affected services
- All quality checks must pass for merge
- Build time <10 minutes

**Time Estimate**: 2 days
**Assignee**: DevOps Engineer

### 2.2 Sprint 0.2 (Week 2)

#### 2.2.1 Development Environment

**Tasks:**
- [ ] Update `docker-compose.yml` with all required services
- [ ] Add health checks for all containers
- [ ] Create `Makefile` targets: `up`, `down`, `logs`, `seed`, `test`
- [ ] Document local setup in `README.md`

**Acceptance Criteria:**
- `make up` starts all services within 2 minutes
- All health checks green
- Seed data loads successfully

**Time Estimate**: 2 days
**Assignee**: DevOps Engineer

#### 2.2.2 Observability Foundation

**Tasks:**
- [ ] Add Prometheus + Grafana to `docker-compose.yml`
- [ ] Add Loki for log aggregation
- [ ] Configure OTEL collector
- [ ] Create base dashboards (system metrics, API metrics)

**Acceptance Criteria:**
- Grafana accessible at `localhost:3001`
- Logs visible in Loki from all services
- Metrics scraping from all API services

**Time Estimate**: 3 days
**Assignee**: DevOps Engineer

#### 2.2.3 Documentation Structure

**Tasks:**
- [ ] Create `docs/adrs/` for architecture decisions
- [ ] Write ADR-001: Event-First Architecture
- [ ] Write ADR-002: Materialize for CQRS
- [ ] Create developer onboarding guide

**Acceptance Criteria:**
- All ADRs follow standard template
- Onboarding guide tested with new developer

**Time Estimate**: 2 days
**Assignee**: Tech Lead

**Phase 0 Demo**: Show working dev environment with observability

---

## 3. Phase 1: Domain Core (Week 3-4)

**Goal**: Implement domain models, events, and command handlers for CRM context

### 3.1 Sprint 1.1 (Week 3)

#### 3.1.1 Event Schema Design

**Tasks:**
- [ ] Define event envelope schema (see architecture doc §5.1)
- [ ] Create Pydantic models for all CRM events:
  - AccountCreated, ContactAdded
  - OpportunityCreated, StageChanged
  - ProposalDrafted, ProposalShared, ProposalSigned
- [ ] Write JSON Schema exports for validation
- [ ] Create event versioning strategy (V1, V2, etc.)

**Acceptance Criteria:**
- All events validate against JSON Schema
- Example events documented in `docs/events/`
- Version compatibility tests pass

**Time Estimate**: 4 days
**Assignee**: Backend Engineer

#### 3.1.2 Aggregate Implementation

**Tasks:**
- [ ] Implement `Account` aggregate with business rules
- [ ] Implement `Opportunity` aggregate with stage transitions
- [ ] Implement `Proposal` aggregate with share/sign logic
- [ ] Write aggregate unit tests (test state transitions)

**Acceptance Criteria:**
- Aggregates enforce invariants (e.g., can't sign unsigned proposal)
- Optimistic locking prevents concurrent modification
- 100% coverage of business rules

**Time Estimate**: 4 days
**Assignee**: Backend Engineer

#### 3.1.3 Kafka Topic Setup

**Tasks:**
- [ ] Create Redpanda topics with correct partitioning:
  - `crm.accounts` (partition by account_id)
  - `crm.opportunities` (partition by opportunity_id)
  - `sales.proposals` (partition by proposal_id)
- [ ] Configure retention policies (7 days + compaction)
- [ ] Set up DLQ topics (`dlq.crm.*`)

**Acceptance Criteria:**
- Topics created with correct config
- Producer/consumer test successfully
- DLQ routing verified

**Time Estimate**: 1 day
**Assignee**: Data Engineer

### 3.2 Sprint 1.2 (Week 4)

#### 3.2.1 Command API Service

**Tasks:**
- [ ] Create `services/api_command/` FastAPI app
- [ ] Implement command endpoints:
  - `POST /accounts`
  - `POST /opportunities`
  - `POST /opportunities/{id}/advance-stage`
  - `POST /proposals`
  - `POST /proposals/{id}/share`
- [ ] Add middleware (auth placeholder, correlation ID, validation)
- [ ] Write integration tests for each endpoint

**Acceptance Criteria:**
- All endpoints return standardized responses
- Commands emit events to Kafka
- OpenAPI docs complete with examples

**Time Estimate**: 5 days
**Assignee**: Backend Engineer × 2

#### 3.2.2 Command Handlers

**Tasks:**
- [ ] Implement command handler pattern (handler per command)
- [ ] Add idempotency key support (prevent duplicate commands)
- [ ] Add retry logic with exponential backoff
- [ ] Instrument with OTEL tracing

**Acceptance Criteria:**
- Handlers validate business rules before emitting events
- Duplicate commands (same idempotency key) return cached result
- Failed commands logged with correlation ID

**Time Estimate**: 3 days
**Assignee**: Backend Engineer

#### 3.2.3 Integration Testing

**Tasks:**
- [ ] Write E2E test: Create account → opportunity → proposal → sign
- [ ] Verify events published to Kafka
- [ ] Test error scenarios (invalid state transitions)
- [ ] Load test (100 concurrent requests)

**Acceptance Criteria:**
- E2E test passes in CI
- Error responses follow standard format
- Load test achieves <200ms p95

**Time Estimate**: 2 days
**Assignee**: QA Engineer

**Phase 1 Demo**: Create opportunity, draft proposal, sign contract via API

---

## 4. Phase 2: CQRS & Read Models (Week 5-7)

**Goal**: Build Materialize views and read API for dashboards

### 4.1 Sprint 2.1 (Week 5)

#### 4.1.1 Materialize Source Setup

**Tasks:**
- [ ] Connect Materialize to Redpanda (Kafka source)
- [ ] Create sources for all event topics
- [ ] Define base tables from event streams (denormalized)
- [ ] Write schema migration scripts

**Acceptance Criteria:**
- Materialize ingesting events from Redpanda
- Base tables queryable via SQL
- Schema versioned in `infra/mz/migrations/`

**Time Estimate**: 3 days
**Assignee**: Data Engineer + Backend Engineer

#### 4.1.2 Pipeline View

**Tasks:**
- [ ] Implement `mv_pipeline` (see architecture doc §5.2)
- [ ] Add indexes on `account_id`, `pipeline_status`
- [ ] Test view refresh latency (<5s target)
- [ ] Create metrics dashboard for view lag

**Acceptance Criteria:**
- View refreshes within 5 seconds of event
- Queries return results in <50ms
- Grafana dashboard shows lag metrics

**Time Estimate**: 3 days
**Assignee**: Data Engineer

#### 4.1.3 Query API Service

**Tasks:**
- [x] Create `services/api-read/` FastAPI app (lifespan, middleware, dependency wiring)
- [x] Implement read endpoints:
  - `GET /pipeline` (+ account, stage, min_value filters)
  - Extended suite: projects, finance, clients portals
- [x] Add result caching (TTL 30s)
- [x] Add pagination support (shared `PaginationParams`)

**Acceptance Criteria:**
- Endpoints query Materialize, not Kafka
- Responses cached correctly
- Pagination tested with 1000+ records

**Time Estimate**: 4 days
**Assignee**: Backend Engineer

### 4.2 Sprint 2.2 (Week 6)

#### 4.2.1 Project Health View

**Tasks:**
- [ ] Implement `mv_project_health` (see architecture doc §5.2)
- [ ] Add task metrics (completion %, burn-up)
- [ ] Add risk metrics (high/open risk count)
- [ ] Calculate health status (Red/Yellow/Green)

**Acceptance Criteria:**
- View calculates correct metrics
- Health status logic verified with test cases
- Performance tested with 100+ projects

**Time Estimate**: 4 days
**Assignee**: Data Engineer

#### 4.2.2 AR Aging View

**Tasks:**
- [ ] Implement `mv_ar_aging` (see architecture doc §5.2)
- [ ] Calculate aging buckets (0-30, 31-60, 60+ days)
- [ ] Add account rollups
- [ ] Test with historical invoice data

**Acceptance Criteria:**
- Aging calculations match finance logic
- View updates on invoice/payment events
- Tested with edge cases (negative amounts, credits)

**Time Estimate**: 3 days
**Assignee**: Data Engineer

#### 4.2.3 Read API Expansion

**Tasks:**
- [ ] Add endpoints:
  - `GET /projects/{id}/health`
  - `GET /ar-aging`
  - `GET /ar-aging?account_id={id}`
- [ ] Implement row-level security filters
- [ ] Add OpenAPI examples and schemas

**Acceptance Criteria:**
- Endpoints enforce client_id filtering for client users
- Admin users see all data
- API docs complete

**Time Estimate**: 3 days
**Assignee**: Backend Engineer

### 4.3 Sprint 2.3 (Week 7)

#### 4.3.1 Client Portal View

**Tasks:**
- [ ] Implement `mv_client_portal` (see architecture doc §5.2)
- [ ] Join projects, deliverables, invoices
- [ ] Add latest status report per project
- [ ] Test with multi-project clients

**Acceptance Criteria:**
- View scoped by `client_id`
- Shows top 5 recent deliverables per project
- Performance <100ms for 10 projects

**Time Estimate**: 4 days
**Assignee**: Data Engineer

#### 4.3.2 Client Portal API

**Tasks:**
- [ ] Add endpoints:
  - `GET /clients/{id}/projects`
  - `GET /clients/{id}/deliverables`
  - `GET /clients/{id}/invoices`
- [ ] Enforce strict `client_id` filtering
- [ ] Add integration tests with different user roles

**Acceptance Criteria:**
- Client users only see own data
- Attempts to access other client data return 403
- Tests verify role-based access

**Time Estimate**: 3 days
**Assignee**: Backend Engineer

#### 4.3.3 View Monitoring & Optimization

**Tasks:**
- [ ] Add Materialize metrics to Grafana
- [ ] Create alerts for view lag >10s
- [ ] Optimize slow queries (add indexes, rewrite)
- [ ] Document view maintenance procedures

**Acceptance Criteria:**
- All views monitored in Grafana
- Alerts configured in Prometheus
- Runbook for view rebuilds

**Time Estimate**: 2 days
**Assignee**: DevOps Engineer

**Phase 2 Demo**: Show live pipeline, project health, and AR aging dashboards

---

## 5. Phase 3: RAG & Knowledge (Week 8-9)

**Goal**: Implement vector embeddings and scoped RAG assistants

### 5.1 Sprint 3.1 (Week 8)

#### 5.1.1 Embedder Service Enhancement

**Tasks:**
- [ ] Extend embedder to consume `sales.proposals`, `legal.contracts`, `pm.deliverables`
- [ ] Implement chunking strategy (600 token max, 100 token overlap)
- [ ] Add document parsing (PDF, DOCX, Markdown)
- [ ] Handle artifact download from S3/signed URLs

**Acceptance Criteria:**
- Embedder consumes events and chunks documents
- Chunks upserted to Qdrant with correct metadata
- Error handling for corrupt/unsupported files

**Time Estimate**: 5 days
**Assignee**: Backend Engineer

#### 5.1.2 Qdrant Collection Schema

**Tasks:**
- [ ] Create collections: `proposals`, `contracts`, `deliverables`, `case_studies`
- [ ] Define payload schema with security metadata (see architecture doc §5.3)
- [ ] Configure HNSW indexing parameters
- [ ] Add collection backup/restore scripts

**Acceptance Criteria:**
- Collections created with correct vector dimensions (384)
- Payload includes `client_id`, `account_id`, `security_tags`
- Backup script tested

**Time Estimate**: 2 days
**Assignee**: Data Engineer

#### 5.1.3 RAG Query Service

**Tasks:**
- [ ] Create `services/rag/` if not exists, enhance otherwise
- [ ] Implement RAG pipeline:
  1. Embed user query
  2. Search Qdrant with metadata filters
  3. Rerank results
  4. Pass to LLM with context
- [ ] Add scoped search (filter by `client_id` or `project_id`)
- [ ] Integrate Ollama for generation

**Acceptance Criteria:**
- RAG returns grounded answers with source references
- Metadata filters prevent cross-client data leakage
- LLM calls traced with OTEL

**Time Estimate**: 5 days
**Assignee**: Backend Engineer

### 5.2 Sprint 3.2 (Week 9)

#### 5.2.1 RAG Prompt Templates

**Tasks:**
- [ ] Create prompt templates:
  - Proposal drafting: "Draft a proposal for {opportunity} based on {similar_proposals}"
  - Status report: "Summarize recent deliverables and risks for {project}"
  - FAQ answering: "Answer client question about {topic} using {project_docs}"
- [ ] Add few-shot examples for each template
- [ ] Test prompts with eval dataset

**Acceptance Criteria:**
- Templates produce consistent outputs
- Eval dataset achieves >90% accuracy
- Hallucinations <5% (verified by human review)

**Time Estimate**: 4 days
**Assignee**: Backend Engineer + QA Engineer

#### 5.2.2 RAG API Endpoints

**Tasks:**
- [ ] Add endpoints:
  - `POST /rag/ask` - General Q&A (scoped)
  - `POST /rag/draft/proposal` - Proposal generation
  - `POST /rag/draft/status` - Status report generation
- [x] Add streaming support (SSE) for long generations (RAG client handles SSE)
- [ ] Rate limit RAG endpoints (10/min per user)

**Acceptance Criteria:**
- All endpoints enforce scope (client_id, project_id)
- Streaming works for >500 token responses
- Rate limits tested

**Time Estimate**: 3 days
**Assignee**: Backend Engineer

#### 5.2.3 RAG Evaluation Framework

**Tasks:**
- [ ] Create eval dataset (50 Q&A pairs with ground truth)
- [ ] Implement automated eval script (answer accuracy, relevance)
- [ ] Add CI step to run evals on RAG changes
- [ ] Create Grafana dashboard for eval metrics

**Acceptance Criteria:**
- Eval script runs in CI
- Failing evals block merge
- Dashboard shows eval trends over time

**Time Estimate**: 3 days
**Assignee**: QA Engineer

**Phase 3 Demo**: Ask AI about project status, draft proposal from similar opportunities

---

## 6. Phase 4: Portals & UX (Week 10-11)

**Goal**: Build client and admin web portals

### 6.1 Sprint 4.1 (Week 10)

#### 6.1.1 Next.js Project Setup

**Tasks:**
- [ ] Create `apps/web/` with Next.js 14 App Router
- [ ] Set up TailwindCSS + component library (shadcn/ui)
- [ ] Configure auth provider (Auth0 or NextAuth)
- [ ] Set up SWR for data fetching

**Acceptance Criteria:**
- App runs on `localhost:3000`
- Auth flow works (login/logout)
- API client configured with auth headers

**Time Estimate**: 2 days
**Assignee**: Frontend Engineer

#### 6.1.2 Client Portal - Project List

**Tasks:**
- [ ] Create `/clients/[id]/projects` page
- [ ] Fetch data from `GET /clients/{id}/projects`
- [ ] Display project cards with status, progress, health indicator
- [ ] Add filters (active/completed)

**Acceptance Criteria:**
- Page loads <2s
- Data auto-refreshes (SWR polling every 30s)
- Mobile-responsive design

**Time Estimate**: 3 days
**Assignee**: Frontend Engineer

#### 6.1.3 Client Portal - Deliverables

**Tasks:**
- [ ] Create `/clients/[id]/deliverables` page
- [ ] Show deliverable timeline (recent first)
- [ ] Add approve/reject actions (if client user)
- [ ] Display artifact links (signed URLs)

**Acceptance Criteria:**
- Timeline sorted correctly
- Approve action calls API and updates UI optimistically
- Artifact links work

**Time Estimate**: 3 days
**Assignee**: Frontend Engineer

#### 6.1.4 Client Portal - Invoices

**Tasks:**
- [ ] Create `/clients/[id]/invoices` page
- [ ] Show invoice table (amount, due date, status)
- [ ] Add filters (paid/unpaid)
- [ ] Add download PDF action (if available)

**Acceptance Criteria:**
- Table sortable by date/amount
- Filters work
- PDF download triggers signed URL fetch

**Time Estimate**: 2 days
**Assignee**: Frontend Engineer

### 6.2 Sprint 4.2 (Week 11)

#### 6.2.1 Client Portal - Ask AI

**Tasks:**
- [ ] Create `/clients/[id]/ask` page
- [ ] Implement chat UI (message list + input)
- [ ] Connect to `POST /rag/ask` with SSE streaming
- [ ] Show source references below answers
- [ ] Add conversation history (local storage)

**Acceptance Criteria:**
- Streaming responses render progressively
- Sources clickable (jump to deliverable/doc)
- Conversation persists across page reloads

**Time Estimate**: 4 days
**Assignee**: Frontend Engineer

#### 6.2.2 Admin Portal - Pipeline View

**Tasks:**
- [ ] Create `/sales/pipeline` page
- [ ] Fetch `GET /pipeline`
- [ ] Display pipeline table (stage, amount, last action)
- [ ] Add stage progression action
- [ ] Add filters (stage, account)

**Acceptance Criteria:**
- Table shows all opportunities
- Stage progression updates API and UI
- Filters applied to API query

**Time Estimate**: 3 days
**Assignee**: Frontend Engineer

#### 6.2.3 Admin Portal - Project Health

**Tasks:**
- [ ] Create `/projects/[id]` page
- [ ] Fetch `GET /projects/{id}/health`
- [ ] Display health widget (burn-up chart, risk list, status)
- [ ] Add quick actions (log risk, submit deliverable)

**Acceptance Criteria:**
- Health indicator shows correct color
- Burn-up chart renders with Chart.js/Recharts
- Quick actions work

**Time Estimate**: 3 days
**Assignee**: Frontend Engineer

#### 6.2.4 Portal Testing

**Tasks:**
- [ ] Write E2E tests with Playwright:
  - Client login → view projects → approve deliverable
  - Admin login → view pipeline → advance stage
- [ ] Add accessibility tests (axe-core)
- [ ] Test mobile responsiveness

**Acceptance Criteria:**
- E2E tests pass in CI
- No accessibility violations (WCAG AA)
- Mobile design tested on 3 viewport sizes

**Time Estimate**: 3 days
**Assignee**: QA Engineer

**Phase 4 Demo**: Full user journey from client and admin perspectives

---

## 7. Phase 5: Hardening & Launch (Week 12)

**Goal**: Production readiness, security, and operational handoff

### 7.1 Sprint 5.1 (Week 12)

#### 7.1.1 Security Hardening

**Tasks:**
- [ ] Implement real JWT validation (Auth0 integration)
- [ ] Add RBAC enforcement in all endpoints
- [ ] Run OWASP ZAP security scan
- [ ] Fix all high/critical vulnerabilities
- [ ] Add rate limiting to all public endpoints
- [ ] Enable HTTPS/TLS in docker-compose (cert generation)

**Acceptance Criteria:**
- JWT validation enforced (invalid tokens rejected)
- RBAC tests pass for all roles
- Zero high/critical security findings
- Rate limits tested

**Time Estimate**: 4 days
**Assignee**: Backend Engineer + DevOps Engineer

#### 7.1.2 Performance Optimization

**Tasks:**
- [ ] Run load test (k6 or Locust): 100 concurrent users
- [ ] Identify bottlenecks (slow queries, N+1 problems)
- [ ] Optimize (add caching, batch queries, indexes)
- [ ] Re-run load test, verify SLAs met

**Acceptance Criteria:**
- API p95 <100ms, p99 <500ms
- View queries <50ms
- RAG queries <2s
- No errors under load

**Time Estimate**: 3 days
**Assignee**: Backend Engineer + Data Engineer

#### 7.1.3 Operational Runbooks

**Tasks:**
- [ ] Write runbooks:
  - Service restart procedure
  - Dead-letter queue processing
  - View rebuild (Materialize)
  - Backup and restore
  - Rollback procedure
- [ ] Test each runbook in staging environment

**Acceptance Criteria:**
- Runbooks executable by ops team
- All procedures tested
- Documentation in `docs/operations/`

**Time Estimate**: 2 days
**Assignee**: DevOps Engineer

#### 7.1.4 Launch Checklist

**Tasks:**
- [ ] Complete launch checklist:
  - [ ] All tests passing (unit, integration, E2E)
  - [ ] Security scan clean
  - [ ] Load test passed
  - [ ] Monitoring dashboards complete
  - [ ] Alerts configured (Slack/PagerDuty)
  - [ ] Backup strategy verified
  - [ ] DR plan documented
  - [ ] User documentation complete
  - [ ] Training materials ready
  - [ ] Stakeholder sign-off obtained

**Acceptance Criteria:**
- All checklist items completed
- Sign-off from product, engineering, ops

**Time Estimate**: 1 day
**Assignee**: Tech Lead

#### 7.1.5 Launch & Handoff

**Tasks:**
- [ ] Deploy to production environment
- [ ] Monitor for 24 hours (on-call rotation)
- [ ] Conduct ops handoff session
- [ ] Publish launch announcement
- [ ] Schedule post-launch retrospective

**Acceptance Criteria:**
- Production deployment successful
- No P0/P1 incidents in first 24h
- Ops team trained

**Time Estimate**: 2 days
**Assignee**: Entire Team

**Phase 5 Demo**: Production system walkthrough with live data

---

## 8. Sprint Structure

### 8.1 Standard Sprint Ceremonies

| Ceremony | When | Duration | Attendees |
|----------|------|----------|-----------|
| **Sprint Planning** | Monday, Week Start | 2 hours | Entire Team |
| **Daily Standup** | Every day, 10am | 15 min | Entire Team |
| **Sprint Review/Demo** | Friday, Week End | 1 hour | Team + Stakeholders |
| **Sprint Retrospective** | Friday, Week End | 45 min | Entire Team |
| **Backlog Refinement** | Wednesday | 1 hour | Tech Lead + PO |

### 8.2 Daily Standup Format

Each person answers:
1. **What did I complete yesterday?**
2. **What will I work on today?**
3. **Any blockers?**

Update todo list (GitHub Projects or Jira) before standup.

### 8.3 Sprint Review Template

**Agenda:**
1. Demo completed features (live, not slides)
2. Review sprint metrics (velocity, test coverage, bugs)
3. Discuss feedback from stakeholders
4. Preview next sprint goals

### 8.4 Sprint Retrospective Template

**Format**: Start-Stop-Continue

- **Start**: What should we start doing?
- **Stop**: What should we stop doing?
- **Continue**: What's working well?

Action items assigned and tracked.

---

## 9. Task Templates

### 9.1 Feature Task Template

```markdown
## Feature: [Name]

**Description**: [1-2 sentence description]

**User Story**: As a [persona], I want [capability] so that [benefit].

**Acceptance Criteria**:
- [ ] Criterion 1
- [ ] Criterion 2
- [ ] Criterion 3

**Technical Notes**:
- Implementation approach
- Dependencies
- Risks

**Testing**:
- [ ] Unit tests
- [ ] Integration tests
- [ ] E2E test (if applicable)

**Documentation**:
- [ ] API docs updated
- [ ] Architecture docs updated
- [ ] Runbook (if operational impact)

**Definition of Done**:
- [ ] Code reviewed and approved
- [ ] Tests pass
- [ ] Documentation complete
- [ ] Deployed to staging
```

### 9.2 Bug Task Template

```markdown
## Bug: [Short description]

**Severity**: Critical | High | Medium | Low

**Steps to Reproduce**:
1. Step 1
2. Step 2
3. Step 3

**Expected Behavior**: [What should happen]

**Actual Behavior**: [What actually happens]

**Environment**:
- Service: [api-command | api-read | embedder | ...]
- Version: [2.0.x]
- Environment: [dev | staging | prod]

**Logs/Screenshots**: [Attach relevant logs]

**Root Cause**: [To be filled during investigation]

**Fix**:
- [ ] Code changes
- [ ] Tests added (regression)
- [ ] Deployed
- [ ] Verified in production
```

### 9.3 Spike Task Template

```markdown
## Spike: [Research question]

**Goal**: [What we need to learn]

**Time Box**: [2 hours | 4 hours | 1 day]

**Research Questions**:
- Question 1
- Question 2

**Deliverables**:
- [ ] Summary document with findings
- [ ] Proof of concept (if applicable)
- [ ] Recommendation

**Outcome**: [To be filled after spike]
```

---

## 10. Quality Gates

### 10.1 Pre-Merge Checklist

Every pull request must pass:

- [ ] Pre-commit hooks (black, ruff, mypy, bandit)
- [ ] Unit tests (>80% coverage for changed files)
- [ ] Integration tests (if API changes)
- [ ] OpenAPI schema valid (if API changes)
- [ ] Documentation updated
- [ ] Code review approved (1 approver required)
- [ ] CI build passes

### 10.2 Pre-Deploy Checklist

Before deploying to staging/production:

- [ ] All tests passing (unit, integration, E2E)
- [ ] Security scan clean (no high/critical issues)
- [ ] Load test passed (if performance-critical change)
- [ ] Migration scripts tested (if schema change)
- [ ] Rollback plan documented
- [ ] Feature flags configured (if applicable)
- [ ] Monitoring alerts verified
- [ ] Change log updated

### 10.3 Definition of Done (DoD)

A task is considered complete when:

1. **Code Complete**: Implementation matches acceptance criteria
2. **Tests Pass**: Unit, integration, E2E tests all green
3. **Code Reviewed**: Approved by at least one peer
4. **Documentation**: API docs, architecture docs, runbooks updated
5. **Deployed**: Changes deployed to staging and verified
6. **Demoed**: Shown to stakeholders in sprint review

---

## 11. Risk Management

### 11.1 Technical Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **Materialize view lag >5s** | Medium | High | Early load testing, optimize queries, add indexes |
| **Qdrant search latency >2s** | Low | Medium | Quantization, HNSW tuning, caching |
| **Kafka throughput bottleneck** | Low | High | Batching, partitioning, monitor lag |
| **LLM hallucinations >10%** | Medium | High | Eval framework, prompt engineering, reranking |
| **Frontend performance issues** | Medium | Medium | Code splitting, lazy loading, SSR optimization |

### 11.2 Schedule Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **Key person unavailable** | Medium | High | Knowledge sharing, pair programming, documentation |
| **Scope creep** | High | High | Strict backlog prioritization, MVP focus |
| **Dependency delays** | Low | Medium | Buffer time in plan, parallel workstreams |
| **Integration complexity** | Medium | Medium | Spike tasks early, contract testing |

### 11.3 Operational Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| **Production data loss** | Low | Critical | Backup strategy, tested restore procedure |
| **Security breach** | Low | Critical | Security hardening, pen testing, audit logs |
| **Performance degradation** | Medium | High | Monitoring, alerts, auto-scaling (k8s) |
| **Service downtime** | Medium | High | Health checks, circuit breakers, runbooks |

### 11.4 Risk Review Cadence

- **Weekly**: Tech Lead reviews risk register in backlog refinement
- **Sprint Retro**: Team identifies new risks or risk mitigation wins
- **Monthly**: Stakeholder risk review (if high-impact risks present)

---

## 12. Success Criteria & Launch Readiness

### 12.1 Feature Completeness

- [ ] All CRM aggregates implemented (Account, Opportunity, Proposal, Contract)
- [ ] All Delivery aggregates implemented (Project, Milestone, Task, Deliverable)
- [ ] All Finance aggregates implemented (Invoice, Payment)
- [ ] All Materialize views live (Pipeline, Project Health, AR Aging, Client Portal)
- [ ] RAG assistants functional (Ask AI, Proposal Draft, Status Report)
- [ ] Client portal complete (Projects, Deliverables, Invoices, Ask AI)
- [ ] Admin portal complete (Pipeline, Project Health, AR Aging)

### 12.2 Quality Metrics

- [ ] Test coverage >80% (all services)
- [ ] Code quality: Ruff/mypy/bandit passing
- [ ] Security scan: Zero high/critical issues
- [ ] Load test: p95 <100ms, p99 <500ms
- [ ] RAG eval: >90% accuracy
- [ ] E2E tests: All critical paths covered

### 12.3 Operational Readiness

- [ ] All services monitored (health, metrics, logs)
- [ ] Alerts configured (Slack/PagerDuty)
- [ ] Runbooks complete and tested
- [ ] Backup/restore procedures verified
- [ ] Rollback procedure tested
- [ ] On-call rotation established
- [ ] Ops team trained

### 12.4 Documentation Completeness

- [ ] API documentation (OpenAPI complete)
- [ ] Architecture documentation (diagrams, ADRs)
- [ ] User guides (client portal, admin portal)
- [ ] Developer onboarding guide
- [ ] Operational runbooks
- [ ] Security policies
- [ ] Change log updated

---

## Appendix A: Useful Commands

### A.1 Development

```bash
# Start all services
make up

# Stop all services
make down

# View logs (all services)
make logs

# View logs (specific service)
make logs-api

# Seed demo data
make seed

# Run tests
make test

# Run tests in Docker
make test-docker

# Format code
make format

# Lint code
make lint

# Type check
make mypy
```

### A.2 Database

```bash
# Connect to Materialize
psql -h localhost -p 6875 -U materialize -d materialize

# List views
\dv

# Describe view
\d+ mv_pipeline

# Rebuild view
DROP MATERIALIZED VIEW mv_pipeline CASCADE;
-- Re-run CREATE MATERIALIZED VIEW ...
```

### A.3 Kafka/Redpanda

```bash
# List topics
docker exec -it redpanda rpk topic list

# Consume topic
docker exec -it redpanda rpk topic consume crm.accounts

# Produce test event
docker exec -it redpanda rpk topic produce crm.accounts

# Check consumer lag
docker exec -it redpanda rpk group describe embedder-group
```

---

## Appendix B: Communication Plan

### B.1 Stakeholder Updates

**Weekly Email** (every Friday):
- Completed features (demo link)
- Sprint metrics (velocity, test coverage)
- Risks and mitigations
- Next week's plan

**Monthly Steering** (last Friday of month):
- Phase completion status
- Budget/timeline review
- Go/no-go decisions for next phase

### B.2 Team Communication

**Slack Channels**:
- `#agency-os-dev`: Daily development chatter
- `#agency-os-builds`: CI/CD notifications
- `#agency-os-alerts`: Production alerts (Prometheus)

**Documentation**:
- Architecture decisions: `docs/adrs/`
- Meeting notes: `docs/meetings/`
- Runbooks: `docs/operations/`

---

**Execution Plan Status**: Ready for Phase 0 Kickoff
**Next Review**: End of Phase 0 (Week 2)
**Approval**: Pending stakeholder sign-off
