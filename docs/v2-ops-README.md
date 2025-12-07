# Agency OS — v2 Ops Version: Executive Summary

**Version**: 2.0 Ops Release
**Status**: Ready for Execution
**Last Updated**: 2025-10-20
**Estimated Duration**: 12 weeks (3 months)
**Team Size**: 5.5 FTE

---

## Quick Start

**New to this project?** Start here:

1. **Understand the Vision**: Read [Vision & Scope](#vision--scope) below
2. **Review Architecture**: See [v2-ops-architecture.md](v2-ops-architecture.md) for technical design
3. **Plan Execution**: See [v2-ops-execution-plan.md](v2-ops-execution-plan.md) for sprint-by-sprint roadmap
4. **Start Development**: Follow the [Developer Quick Start](#developer-quick-start)

**Looking for something specific?**
- Product requirements → [v2-ops-version.md](v2-ops-version.md)
- Technical architecture → [v2-ops-architecture.md](v2-ops-architecture.md)
- Project timeline → [v2-ops-project-plan.md](v2-ops-project-plan.md)
- Sprint details → [v2-ops-execution-plan.md](v2-ops-execution-plan.md)

---

## Vision & Scope

### What We're Building

**Agency OS** is a complete digital agency operating system built on event-driven architecture with real-time views and privacy-first AI assistants.

**Core Capabilities**:
- **Pre-Sales & CRM**: Manage accounts, opportunities, proposals, and contracts
- **Delivery Management**: Plan projects, track milestones, approve deliverables
- **Finance Operations**: Issue invoices, track payments, monitor AR aging
- **Client Portal**: Self-service portal for project status, deliverables, and AI Q&A
- **RAG Assistants**: AI-powered proposal drafting, status reports, and document search

### Why Event Sourcing + CQRS?

Traditional systems store current state. Agency OS stores **events** (immutable facts):

```
Event Log (Source of Truth)        Read Views (Optimized for Queries)
─────────────────────────          ──────────────────────────────────
AccountCreated                     ┌─────────────────────────────┐
OpportunityCreated         ──────→ │  Pipeline View              │
ProposalDrafted                    │  - Stage: Proposal          │
ProposalShared                     │  - Amount: $50k             │
ProposalSigned             ──────→ │  - Last Action: Signed      │
ContractIssued                     └─────────────────────────────┘
ProjectStarted             ──────→ ┌─────────────────────────────┐
DeliverableSubmitted               │  Project Health View        │
DeliverableApproved        ──────→ │  - Progress: 65%            │
InvoiceIssued                      │  - Health: Green            │
PaymentReceived            ──────→ │  - Open Risks: 1            │
                                   └─────────────────────────────┘
```

**Benefits**:
- **Audit Trail**: Complete history of all changes
- **Time Travel**: Reconstruct state at any point
- **Event Replay**: Fix bugs by replaying events with new logic
- **Scalability**: Read and write sides scale independently

---

## Architecture at a Glance

### System Components

```
┌──────────────┐
│  Next.js App │  Client Portal + Admin Portal
└──────┬───────┘
       │ REST/WebSocket
       v
┌────────────────────────────────────────────────┐
│              API Layer                          │
│  ┌───────────────┐    ┌────────────────┐      │
│  │ Command API   │    │  Query API     │      │
│  │ (Write)       │    │  (Read)        │      │
│  └───────┬───────┘    └────────┬───────┘      │
└──────────┼─────────────────────┼───────────────┘
           │                     │
           v                     v
    ┌──────────────┐      ┌─────────────┐
    │   Redpanda   │      │ Materialize │
    │ (Event Log)  │─────→│ (Views)     │
    └──────┬───────┘      └─────────────┘
           │
           ├────→ ┌──────────┐
           │      │ Embedder │─────→ ┌─────────┐
           │      └──────────┘       │ Qdrant  │
           │                         │ (Vector)│
           └────→ ┌──────────┐       └─────────┘
                  │ Workers  │             │
                  │ (Sagas)  │             v
                  └──────────┘       ┌─────────┐
                                     │ Ollama  │
                                     │ (LLM)   │
                                     └─────────┘
```

### Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | Next.js 14 + React 18 | Client/Admin portals |
| **API** | FastAPI 0.115+ | Command and query APIs |
| **Event Bus** | Redpanda 24.x | Kafka-compatible event log |
| **CQRS** | Materialize 0.86+ | Real-time SQL views |
| **Vector DB** | Qdrant 1.12+ | Embeddings for RAG |
| **LLM** | Ollama + Llama 3.1 | Local AI inference |
| **Observability** | Prometheus + Grafana + Loki | Metrics and logs |

---

## Delivery Plan

### Timeline (12 Weeks)

```
Weeks 1-2:  Foundation     ████████░░░░░░░░░░░░░░░░░░░░ 20%
Weeks 3-4:  Domain Core    ░░░░░░░░████████░░░░░░░░░░░░ 40%
Weeks 5-7:  CQRS & Views   ░░░░░░░░░░░░░░░░████████████ 60%
Weeks 8-9:  RAG & AI       ░░░░░░░░░░░░░░░░░░░░░░██████ 80%
Weeks 10-11: Portals & UX  ░░░░░░░░░░░░░░░░░░░░░░░░████ 90%
Week 12:    Launch         ░░░░░░░░░░░░░░░░░░░░░░░░░░██ 100%
```

### Phase Breakdown

#### Phase 0: Foundation (Weeks 1-2)
**Goal**: Prepare development environment and tooling

**Deliverables**:
- Monorepo structure (`apps/`, `services/`, `libs/`)
- Shared libraries (eventbus, schemas, clients)
- CI/CD pipeline (matrix builds, security scanning)
- Observability stack (Prometheus, Grafana, Loki)
- Developer onboarding guide

**Key Milestone**: `make up` starts all services with observability

---

#### Phase 1: Domain Core (Weeks 3-4)
**Goal**: Implement domain models and command handlers

**Deliverables**:
- Event schemas (CRM, Sales, Legal domains)
- Aggregates (Account, Opportunity, Proposal, Contract)
- Command API service with handlers
- Kafka topics with correct partitioning
- Integration tests for command flows

**Key Milestone**: Create opportunity → draft proposal → sign contract via API

---

#### Phase 2: CQRS & Read Models (Weeks 5-7)
**Goal**: Build Materialize views and read API

**Deliverables**:
- Materialize sources from Redpanda
- Views: Pipeline, Project Health, AR Aging, Client Portal
- Query API service with pagination
- Row-level security enforcement
- View monitoring and alerting

**Key Milestone**: Live dashboards showing pipeline, project health, AR aging

---

#### Phase 3: RAG & Knowledge (Weeks 8-9)
**Goal**: Implement vector embeddings and AI assistants

**Deliverables**:
- Enhanced embedder service (proposals, contracts, deliverables)
- Qdrant collections with security metadata
- RAG query service with scoped search
- Prompt templates (proposal drafting, status reports, Q&A)
- RAG evaluation framework

**Key Milestone**: Ask AI about project status, draft proposal from similar docs

---

#### Phase 4: Portals & UX (Weeks 10-11)
**Goal**: Build client and admin web portals

**Deliverables**:
- Next.js client portal (projects, deliverables, invoices, Ask AI)
- Next.js admin portal (pipeline, project health, AR aging)
- Authentication flow (OAuth/OIDC)
- E2E tests (Playwright)
- Mobile-responsive design

**Key Milestone**: Complete user journey from login to deliverable approval

---

#### Phase 5: Hardening & Launch (Week 12)
**Goal**: Production readiness and launch

**Deliverables**:
- Security hardening (JWT, RBAC, OWASP scan)
- Performance optimization (load testing, caching)
- Operational runbooks (backup, restore, rollback)
- Launch checklist completion
- Production deployment

**Key Milestone**: Production system live with monitoring

---

## Developer Quick Start

### Prerequisites

- Docker Engine 20.10+
- Docker Compose 2.0+
- Python 3.11+
- Node.js 18+ (for frontend)
- Git

### Local Setup (5 minutes)

```bash
# 1. Clone repository
git clone <repository-url>
cd stream-lakehouse-rag

# 2. Checkout ops version branch
git checkout ops-version

# 3. Install dependencies
pip install -e ".[dev]"
pre-commit install

# 4. Start all services
make up

# 5. Seed demo data
make seed

# 6. Verify health
make health

# 7. Open dashboards
open http://localhost:3000  # Web app
open http://localhost:8000  # Command API docs
open http://localhost:8001  # Query API docs
open http://localhost:3001  # Grafana
```

### Development Workflow

```bash
# Start coding
git checkout -b feature/my-feature

# Auto-format on save (pre-commit)
# Edit code...

# Run tests
make test

# Run specific service tests
make test-api
make test-embedder

# View logs
make logs
make logs-api

# Stop services
make down
```

### Common Commands

```bash
# Code Quality
make lint          # Run ruff + mypy
make format        # Auto-format with black + isort
make security      # Run bandit security scan

# Testing
make test          # Run all tests
make test-docker   # Run tests in Docker (CI-like)
make test-coverage # Generate coverage report

# Database
make db-shell      # Connect to Materialize
make kafka-topics  # List Kafka topics

# Monitoring
make metrics       # Open Prometheus
make dashboards    # Open Grafana
make logs          # View all logs
```

---

## Key Technical Decisions

### ADR-001: Event-First Architecture

**Decision**: Use event sourcing as the primary persistence mechanism.

**Rationale**:
- Complete audit trail for compliance
- Time travel for debugging
- Event replay for bug fixes
- Natural fit for agency workflows (approvals, stages, billing)

**Consequences**:
- Increased storage (mitigated by compaction + retention)
- Eventual consistency (acceptable for read views)
- Learning curve for team (mitigated by training + patterns)

### ADR-002: Materialize for CQRS Read Models

**Decision**: Use Materialize for real-time SQL views over event streams.

**Rationale**:
- SQL familiarity for team
- Real-time view refresh (<5s lag)
- PostgreSQL wire protocol (easy integration)
- Incremental view maintenance (efficient)

**Consequences**:
- Memory-intensive (mitigated by selective materialization)
- View lag under high load (monitored with alerts)

### ADR-003: Local-First with Docker Compose

**Decision**: Docker Compose as primary deployment, Kubernetes optional.

**Rationale**:
- Dev/prod parity
- Easy local development
- Lower infrastructure cost
- Sufficient for <1000 users

**Consequences**:
- Manual scaling (acceptable for v1)
- Single-node limits (mitigated by vertical scaling)
- Kubernetes migration path preserved

### ADR-004: Row-Level Security for Multi-Tenancy

**Decision**: Enforce tenant isolation via middleware filters, not database.

**Rationale**:
- Flexibility (easier to change policies)
- Auditability (all queries logged)
- Works across Materialize + Qdrant

**Consequences**:
- Application-level enforcement (must be thorough)
- Performance impact (mitigated by indexes)

### ADR-005: Scoped RAG Collections per Client

**Decision**: Separate Qdrant collections with metadata filtering.

**Rationale**:
- Zero risk of cross-client data leakage
- Simpler security model
- Better performance (smaller search space)

**Consequences**:
- No cross-client insights (acceptable for v1)
- More collections to manage (automated)

---

## Success Metrics

### Quality Targets

| Metric | Target | Current | Status |
|--------|--------|---------|--------|
| Test Coverage | >80% | - | ⏳ Pending |
| API Response Time (p95) | <100ms | - | ⏳ Pending |
| View Freshness | <5s | - | ⏳ Pending |
| RAG Accuracy | >90% | - | ⏳ Pending |
| Security Issues | 0 high/critical | - | ⏳ Pending |

### Business Metrics (Post-Launch)

- **Opportunities Tracked**: Target 100+ in first month
- **Projects Delivered**: Target 10+ in first quarter
- **Client Portal Adoption**: Target 75% of clients active
- **RAG Query Volume**: Target 500+ queries/month
- **Invoice Automation**: Target 100% invoices via system

---

## Risk Register

### High-Impact Risks

| Risk | Mitigation |
|------|------------|
| **Materialize view lag >5s** | Early load testing, query optimization, indexes |
| **RAG hallucinations >10%** | Eval framework, prompt engineering, reranking |
| **Security breach** | OWASP scanning, pen testing, audit logs |
| **Key person unavailable** | Pair programming, documentation, knowledge sharing |

### Medium-Impact Risks

| Risk | Mitigation |
|------|------------|
| **Scope creep** | Strict MVP focus, backlog prioritization |
| **Frontend performance** | Code splitting, SSR, lazy loading |
| **Integration complexity** | Spike tasks early, contract testing |

---

## Team & Roles

### Recommended Team Structure

| Role | Responsibilities | FTE |
|------|------------------|-----|
| **Tech Lead** | Architecture, code review, unblocking | 1.0 |
| **Backend Engineer** | FastAPI services, event handlers | 2.0 |
| **Frontend Engineer** | Next.js portals, components | 1.0 |
| **Data Engineer** | Materialize views, Kafka topics | 0.5 |
| **QA Engineer** | Test automation, integration testing | 0.5 |
| **DevOps Engineer** | CI/CD, observability, infrastructure | 0.5 |

**Total**: 5.5 FTE

### Communication Channels

- **Daily Standup**: Every day, 10am, 15 minutes
- **Sprint Review**: Every other Friday, 1 hour
- **Sprint Retro**: Every other Friday, 45 minutes
- **Slack**: `#agency-os-dev` for development, `#agency-os-alerts` for production

---

## Next Steps

### For Stakeholders

1. **Review** this executive summary
2. **Read** [v2-ops-version.md](v2-ops-version.md) for complete product scope
3. **Approve** project plan and budget
4. **Assign** team members and resources
5. **Schedule** weekly steering meetings

### For Engineering Team

1. **Read** all documentation (this doc + related docs)
2. **Set up** local development environment
3. **Complete** Phase 0 tasks (foundation)
4. **Begin** Phase 1 (domain core) in Week 3

### For Product Team

1. **Validate** user stories in [v2-ops-version.md](v2-ops-version.md)
2. **Prepare** demo data and scenarios
3. **Schedule** user acceptance testing (Week 11)
4. **Plan** launch communications

---

## Documentation Map

```
docs/
├── v2-ops-README.md              ← YOU ARE HERE (Executive Summary)
├── v2-ops-version.md             Product blueprint & specifications
├── v2-ops-architecture.md        Solution architecture & design
├── v2-ops-project-plan.md        High-level milestones & workstreams
├── v2-ops-execution-plan.md      Sprint-by-sprint roadmap with tasks
├── adrs/                         Architecture Decision Records
│   ├── ADR-001-event-sourcing.md
│   ├── ADR-002-materialize.md
│   ├── ADR-003-docker-compose.md
│   ├── ADR-004-row-level-security.md
│   └── ADR-005-scoped-rag.md
└── operations/                   Operational runbooks (created in Phase 5)
    ├── backup-restore.md
    ├── dead-letter-processing.md
    ├── view-rebuild.md
    └── rollback.md
```

---

## FAQs

### Q: Why event sourcing instead of traditional CRUD?

**A**: Event sourcing provides:
- Complete audit trail (required for agency billing disputes)
- Time travel (debug issues by replaying events)
- Event-driven integrations (easy to add new consumers)
- Natural fit for approval workflows

### Q: Can we add Kubernetes deployment later?

**A**: Yes! Docker Compose is designed for easy migration to Kubernetes. Phase 5 optionally includes k8s manifests.

### Q: How do we handle schema evolution?

**A**: Event versioning:
- New event types: Add alongside old (consumers ignore unknown)
- Breaking changes: Upcast old events to new format in consumers
- All events include `version` field for compatibility checks

### Q: What if Materialize view lag exceeds 5s?

**A**: Escalation path:
1. Check consumer lag (likely bottleneck)
2. Add indexes on frequently filtered columns
3. Partition large views
4. Scale Materialize vertically (more memory)

### Q: How do we prevent RAG hallucinations?

**A**:
- Evaluation framework (50 Q&A pairs, >90% accuracy required)
- Prompt engineering (explicit instructions to cite sources)
- Reranking (cross-encoder to improve retrieval)
- Human review (random sampling of 10% of responses)

### Q: What's the rollback plan if launch fails?

**A**:
1. Revert to previous Docker images (tagged by git SHA)
2. Restore data from backups (hourly snapshots)
3. Drain event queues (prevent duplicate processing)
4. Post-incident review (update runbooks)

---

## Approval Sign-Off

| Role | Name | Signature | Date |
|------|------|-----------|------|
| **Product Owner** | _________ | _________ | __/__/__ |
| **Tech Lead** | _________ | _________ | __/__/__ |
| **Engineering Manager** | _________ | _________ | __/__/__ |
| **DevOps Lead** | _________ | _________ | __/__/__ |

**Approved for execution**: ☐ Yes ☐ No ☐ Conditional (see notes)

**Conditions/Notes**: _________________________________________________

---

**Document Version**: 1.0
**Last Updated**: 2025-10-20
**Next Review**: Before Phase 0 kickoff

---

**Ready to start?** Head to [v2-ops-execution-plan.md](v2-ops-execution-plan.md) for detailed sprint tasks! 🚀
