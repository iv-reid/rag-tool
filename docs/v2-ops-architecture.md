# Stream Lakehouse RAG — Agency OS: Solution Architecture

**Version**: 2.0 Ops Release
**Status**: Blueprint
**Last Updated**: 2025-10-20

---

## Table of Contents

1. [Architecture Overview](#1-architecture-overview)
2. [System Context](#2-system-context)
3. [Domain Architecture](#3-domain-architecture)
4. [Technical Architecture](#4-technical-architecture)
5. [Data Architecture](#5-data-architecture)
6. [Security Architecture](#6-security-architecture)
7. [Integration Patterns](#7-integration-patterns)
8. [Deployment Architecture](#8-deployment-architecture)
9. [Observability Architecture](#9-observability-architecture)
10. [Development Architecture](#10-development-architecture)

---

## 1. Architecture Overview

### 1.1 System Purpose

The Agency OS is an event-sourced, CQRS-based digital agency operating system that provides:
- **Complete Agency Lifecycle Management**: Pre-sales → Delivery → Finance → Marketing
- **Privacy-First RAG Assistants**: Client-scoped AI for proposals, reports, and Q&A
- **Real-Time Operational Intelligence**: Materialize-powered views for decision-making
- **Immutable Audit Trail**: Full event log for compliance and analytics

### 1.2 Architectural Principles

| Principle | Description | Implementation |
|-----------|-------------|----------------|
| **Event-First** | Events are the source of truth | All state changes emit canonical events |
| **CQRS** | Separate read and write models | Commands → Events → Materialize Views |
| **Local-First** | Dev/prod parity, offline capable | Docker Compose primary deployment |
| **Privacy by Design** | Row-level security, data scoping | Tenant isolation in all layers |
| **Observability** | Built-in monitoring, tracing | Structured logs, OTEL, metrics |
| **Fail-Safe** | Graceful degradation | Circuit breakers, DLQs, retries |

### 1.3 Quality Attributes

| Attribute | Target | Validation |
|-----------|--------|------------|
| **Availability** | 99.9% uptime | Health checks, circuit breakers |
| **Consistency** | Eventual (read), Strong (write) | Event ordering, idempotency keys |
| **Latency** | <100ms (reads), <500ms (writes) | View refresh <5s, async commands |
| **Throughput** | 100 commands/sec | Load testing, partitioning |
| **Security** | Zero trust, tenant isolation | Row-level filters, signed URLs |
| **Auditability** | 100% event capture | Immutable log, correlation IDs |

---

## 2. System Context

### 2.1 C4 Context Diagram

```
┌──────────────────────────────────────────────────────────────────┐
│                        External Systems                          │
├──────────────────────────────────────────────────────────────────┤
│  OAuth Provider (Auth0)  │  Email/SMS (SendGrid)  │  Storage (S3)│
└────────┬─────────────────┴────────────┬───────────┴──────┬───────┘
         │                              │                  │
         v                              v                  v
┌─────────────────────────────────────────────────────────────────┐
│                          Agency OS                               │
│                                                                  │
│  ┌─────────────┐   ┌──────────────┐   ┌─────────────────┐     │
│  │   Web App   │   │  Command API │   │   Read API      │     │
│  │  (Next.js)  │   │  (FastAPI)   │   │   (FastAPI)     │     │
│  └──────┬──────┘   └──────┬───────┘   └────────┬────────┘     │
│         │                  │                     │               │
│         └──────────────────┼─────────────────────┘               │
│                            │                                     │
│  ┌─────────────────────────┼─────────────────────────────┐     │
│  │              Event Bus (Redpanda)                      │     │
│  └──────┬─────────────┬────────────┬──────────┬──────────┘     │
│         │             │            │          │                 │
│  ┌──────v──┐   ┌──────v───┐  ┌────v─────┐  ┌v────────┐       │
│  │Workers  │   │Materialize│  │Embedder  │  │  Qdrant │       │
│  │(Sagas)  │   │(Views)    │  │(Chunking)│  │ (Vectors)│       │
│  └─────────┘   └───────────┘  └──────────┘  └─────────┘       │
└──────────────────────────────────────────────────────────────────┘
         ^                              ^
         │                              │
    ┌────┴──────┐               ┌──────┴─────┐
    │  Agency   │               │   Client   │
    │  Staff    │               │   Users    │
    └───────────┘               └────────────┘
```

### 2.2 User Personas

| Persona | Needs | Access Pattern |
|---------|-------|----------------|
| **Sales Rep** | Pipeline, proposals, contracts | Admin portal, CRM views |
| **PM/Delivery** | Tasks, deliverables, status | Admin portal, project views |
| **Finance** | Invoices, AR aging, payments | Admin portal, finance views |
| **Client User** | Project status, deliverables, invoices | Client portal (scoped) |
| **System Admin** | Health, metrics, configuration | Observability dashboards |

---

## 3. Domain Architecture

### 3.1 Domain Model (DDD)

```
Bounded Contexts:
┌─────────────────────┬──────────────────────┬───────────────────┐
│   CRM Context       │   Delivery Context   │  Finance Context  │
├─────────────────────┼──────────────────────┼───────────────────┤
│ • Account           │ • Project            │ • Invoice         │
│ • Contact           │ • Milestone          │ • Payment         │
│ • Opportunity       │ • Task               │ • AR Report       │
│ • Proposal          │ • Deliverable        │                   │
│ • Contract          │ • Risk               │                   │
└─────────────────────┴──────────────────────┴─────────────────���─┘
           │                     │                      │
           └─────────────────────┼──────────────────────┘
                                 │
                    ┌────────────v──────────────┐
                    │   Marketing Context       │
                    ├───────────────────────────┤
                    │ • Case Study              │
                    │ • NPS Survey              │
                    │ • Testimonial             │
                    └───────────────────────────┘
```

### 3.2 Aggregate Design

Each aggregate has:
- **ID**: Unique identifier (ULID or UUID)
- **Version**: Optimistic locking for concurrent updates
- **State**: Current state derived from events
- **Invariants**: Business rules enforced before event emission

**Example: Deliverable Aggregate**

```python
class DeliverableAggregate:
    id: str
    project_id: str
    milestone_id: str
    status: DeliverableStatus  # Draft, Submitted, Approved, Rejected
    version: int

    def submit(self, artifact_uri: str, actor: Actor) -> DeliverableSubmitted:
        if self.status != DeliverableStatus.DRAFT:
            raise InvalidStateTransition(...)
        event = DeliverableSubmitted(...)
        self.apply(event)
        return event

    def approve(self, actor: Actor) -> DeliverableApproved:
        if self.status != DeliverableStatus.SUBMITTED:
            raise InvalidStateTransition(...)
        if not actor.can_approve(self.project_id):
            raise UnauthorizedAction(...)
        event = DeliverableApproved(...)
        self.apply(event)
        return event
```

### 3.3 Event Catalog

**Naming Convention**: `{Aggregate}{Action}` (past tense)

| Context | Events |
|---------|--------|
| **CRM** | AccountCreated, ContactAdded, OpportunityCreated, StageChanged, ProposalDrafted, ProposalShared, ProposalSigned |
| **Legal** | ContractIssued, ContractSigned, ContractAmended |
| **Delivery** | ProjectStarted, MilestonePlanned, TaskCreated, TaskCompleted, DeliverableSubmitted, DeliverableApproved, RiskLogged |
| **Finance** | InvoiceIssued, PaymentReceived, PaymentFailed, CreditNoteIssued |
| **Marketing** | CaseStudyDrafted, CaseStudyPublished, NPSSurveyCompleted |

### 3.4 Command Handlers

Commands are validated, then emit events:

```python
# Command
@dataclass
class ApproveDeliverable:
    deliverable_id: str
    approved_by: str
    comment: Optional[str]
    account_id: str  # for security context

# Handler
class ApproveDeliverableHandler:
    def handle(self, cmd: ApproveDeliverable) -> Result[DeliverableApproved]:
        # 1. Load aggregate
        aggregate = repo.get(cmd.deliverable_id)

        # 2. Validate actor permissions
        if not can_approve(cmd.approved_by, aggregate.project_id):
            return Err(UnauthorizedError(...))

        # 3. Execute domain logic
        try:
            event = aggregate.approve(actor=Actor(cmd.approved_by))
        except DomainError as e:
            return Err(e)

        # 4. Persist event
        await event_store.append(event)

        # 5. Publish to Kafka
        await producer.send(topic="pm.deliverables", value=event)

        return Ok(event)
```

---

## 4. Technical Architecture

### 4.1 C4 Container Diagram

```
┌────────────────────────────────────────────────────────────────────┐
│                          Frontend Layer                            │
├────────────────────────────────────────────────────────────────────┤
│  ┌──────────────────┐  ┌──────────────────┐                       │
│  │  Admin Portal    │  │  Client Portal   │                       │
│  │  (Next.js)       │  │  (Next.js)       │                       │
│  │  - Sales         │  │  - Projects      │                       │
│  │  - PM/Delivery   │  │  - Deliverables  │                       │
│  │  - Finance       │  │  - Invoices      │                       │
│  │  - Admin         │  │  - Ask AI        │                       │
│  └────────┬─────────┘  └────────┬─────────┘                       │
└───────────┼────────────────────┼─────────────────────────────────┘
            │                    │
            v                    v
┌────────────────────────────────────────────────────────────────────┐
│                          API Gateway Layer                         │
├────────────────────────────────────────────────────────────────────┤
│  ┌───────────────────────────┐  ┌────────────────────────────┐   │
│  │  Command API (FastAPI)    │  │  Query API (FastAPI)       │   │
│  │  - POST /opportunities    │  │  - GET /pipeline           │   │
│  │  - POST /deliverables/x/  │  │  - GET /projects/x/health  │   │
│  │       approve             │  │  - GET /ar-aging           │   │
│  │  - POST /invoices         │  │  - GET /clients/x/status   │   │
│  │                           │  │  - POST /rag/ask           │   │
│  │  Middleware:              │  │  Middleware:               │   │
│  │  - Auth (JWT)             │  │  - Auth (JWT)              │   │
│  │  - Rate Limiting          │  │  - Caching                 │   │
│  │  - Validation             │  │  - Row-Level Security      │   │
│  │  - Correlation IDs        │  │  - Correlation IDs         │   │
│  └────────┬──────────────────┘  └────────┬───────────────────┘   │
└───────────┼─────────────────────────────┼────────────────────────┘
            │                             │
            v                             v
┌────────────────────────────────────────────────────────────────────┐
│                         Event Bus (Redpanda)                       │
├────────────────────────────────────────────────────────────────────┤
│  Topics (partitioned by aggregate ID):                            │
│  • crm.accounts, crm.contacts, crm.opportunities                  │
│  • sales.proposals                                                │
│  • legal.contracts                                                │
│  • pm.projects, pm.milestones, pm.tasks, pm.deliverables         │
│  • finance.invoices, finance.payments                             │
│  • mkt.case_studies                                               │
│  • dlq.* (dead letter queues per domain)                          │
│                                                                    │
│  Guarantees: At-least-once delivery, partition ordering           │
└────┬────────────────┬───────────────┬──────────────┬──────────────┘
     │                │               │              │
     v                v               v              v
┌─────────┐  ┌────────────┐  ┌───────────┐  ┌──────────────────┐
│ Workers │  │ Materialize│  │ Embedder  │  │  Qdrant          │
│ (Sagas) │  │ (Views)    │  │ (Chunking)│  │  (Vector Store)  │
├─────────┤  ├────────────┤  ├───────────┤  ├──────────────────┤
│• Project│  │• Pipeline  │  │• Proposal │  │ Collections:     │
│  Kickoff│  │  View      │  │  Chunks   │  │ • proposals      │
│• Invoice│  │• Burn-up   │  │• Contract │  │ • contracts      │
│  Saga   │  │• AR Aging  │  │  Chunks   │  │ • deliverables   │
│• NPS    │  │• Client    │  │• Status   │  │ • case_studies   │
│  Survey │  │  Portal    │  │  Report   │  │                  │
└─────────┘  └────────────┘  └───────────┘  └──────────────────┘
                    │                               │
                    v                               v
             ┌──────────────┐              ┌────────────────┐
             │  PostgreSQL  │              │     Ollama     │
             │  (Materialize│              │     (LLM)      │
             │   Storage)   │              │                │
             └──────────────┘              └────────────────┘
```

### 4.2 Technology Stack

| Layer | Technology | Version | Purpose |
|-------|-----------|---------|---------|
| **Frontend** | Next.js | 14.x | React framework with SSR |
| | React | 18.x | UI library |
| | TailwindCSS | 3.x | Utility-first CSS |
| | SWR | 2.x | Data fetching/caching |
| **API** | FastAPI | 0.115+ | Async Python web framework |
| | Uvicorn | 0.31+ | ASGI server |
| | Pydantic | 2.9+ | Data validation |
| | Structlog | 24.4+ | Structured logging |
| **Event Bus** | Redpanda | 24.x | Kafka-compatible streaming |
| | kafka-python | 2.x | Python Kafka client |
| **CQRS** | Materialize | 0.86+ | Streaming SQL database |
| | psycopg | 3.2+ | PostgreSQL driver |
| **Vector** | Qdrant | 1.12+ | Vector database |
| | sentence-transformers | 3.2+ | Embedding models |
| **LLM** | Ollama | 0.3+ | Local LLM runtime |
| | Llama 3.1 | 8B | Instruction-tuned model |
| **Observability** | OpenTelemetry | 1.27+ | Tracing/metrics |
| | Prometheus | 2.x | Metrics storage |
| | Grafana | 11.x | Dashboards |
| | Loki | 3.x | Log aggregation |

### 4.3 Component Architecture

**Command API Service:**
```
api/
├── main.py                    # App bootstrap
├── deps.py                    # Dependency injection
├── middleware/
│   ├── auth.py               # JWT validation
│   ├── correlation.py        # Request tracing
│   └── validation.py         # Input validation
├── commands/
│   ├── accounts.py
│   ├── opportunities.py
│   ├── deliverables.py
│   ├── invoices.py
│   └── handlers/            # Command handler implementations
├── domain/
│   ├── aggregates/
│   ├── events.py
│   └── validators.py
├── infra/
│   ├── event_store.py
│   ├── kafka_producer.py
│   └── config.py
└── models/
    └── schemas.py           # Pydantic models
```

**Query API Service:**
```
api-read/
├── main.py
├── deps.py
├── queries/
│   ├── pipeline.py
│   ├── projects.py
│   ├── ar_aging.py
│   └── client_portal.py
├── infra/
│   ├── materialize_client.py
│   ├── qdrant_client.py
│   └── config.py
└── models/
    └── schemas.py
```

---

## 5. Data Architecture

### 5.1 Event Store Schema

Events are stored in Redpanda topics with this envelope:

```json
{
  "event_id": "01HN...",
  "type": "DeliverableApproved",
  "occurred_at": "2025-10-21T10:32:00Z",
  "aggregate": {
    "type": "Deliverable",
    "id": "deliv_123",
    "version": 5
  },
  "actor": {
    "user_id": "u_42",
    "role": "client_user"
  },
  "data": {
    "comment": "Looks good",
    "approval_timestamp": "2025-10-21T10:32:00Z"
  },
  "meta": {
    "account_id": "acct_acme",
    "client_id": "cl_acme",
    "privacy": "client_scoped",
    "correlation_id": "abc-123",
    "causation_id": "evt_01HM..."
  }
}
```

### 5.2 Materialize View Schema

**Pipeline View:**
```sql
CREATE MATERIALIZED VIEW mv_pipeline AS
SELECT
    o.id,
    o.account_id,
    a.name AS account_name,
    o.stage,
    o.amount,
    o.probability,
    o.created_at,
    MAX(p.shared_at) AS last_proposal_shared,
    MAX(c.signed_at) AS contract_signed_at,
    CASE
        WHEN c.signed_at IS NOT NULL THEN 'Won'
        WHEN o.stage = 'Lost' THEN 'Lost'
        ELSE 'Open'
    END AS pipeline_status
FROM opportunities o
LEFT JOIN accounts a ON a.id = o.account_id
LEFT JOIN proposals p ON p.opportunity_id = o.id
LEFT JOIN contracts c ON c.opportunity_id = o.id
GROUP BY o.id, o.account_id, a.name, o.stage, o.amount, o.probability, o.created_at;

CREATE INDEX idx_pipeline_account ON mv_pipeline(account_id);
CREATE INDEX idx_pipeline_status ON mv_pipeline(pipeline_status);
```

**Project Health View:**
```sql
CREATE MATERIALIZED VIEW mv_project_health AS
WITH task_metrics AS (
    SELECT
        project_id,
        COUNT(*) AS total_tasks,
        SUM(CASE WHEN status = 'Done' THEN 1 ELSE 0 END) AS completed_tasks,
        SUM(estimate_hours) AS total_hours,
        SUM(CASE WHEN status = 'Done' THEN estimate_hours ELSE 0 END) AS completed_hours
    FROM tasks
    GROUP BY project_id
),
risk_metrics AS (
    SELECT
        project_id,
        COUNT(*) AS total_risks,
        SUM(CASE WHEN severity = 'High' THEN 1 ELSE 0 END) AS high_risks,
        SUM(CASE WHEN status = 'Open' THEN 1 ELSE 0 END) AS open_risks
    FROM risks
    GROUP BY project_id
)
SELECT
    p.id,
    p.name,
    p.client_id,
    p.status,
    p.started_at,
    t.total_tasks,
    t.completed_tasks,
    ROUND(100.0 * t.completed_tasks / NULLIF(t.total_tasks, 0), 2) AS completion_pct,
    t.completed_hours,
    t.total_hours,
    r.total_risks,
    r.high_risks,
    r.open_risks,
    CASE
        WHEN r.high_risks > 0 THEN 'Red'
        WHEN r.open_risks > 3 THEN 'Yellow'
        WHEN t.completion_pct < 50 AND CURRENT_DATE - p.started_at > 30 THEN 'Yellow'
        ELSE 'Green'
    END AS health_status
FROM projects p
LEFT JOIN task_metrics t ON t.project_id = p.id
LEFT JOIN risk_metrics r ON r.project_id = p.id;
```

### 5.3 Vector Store Schema

**Collection: deliverables**
```python
{
    "id": "deliv_123#chunk_5",
    "vector": [0.12, -0.44, ...],  # 384 dims (all-MiniLM-L6-v2)
    "payload": {
        "account_id": "acct_acme",
        "client_id": "cl_acme",
        "project_id": "proj_9a8b",
        "deliverable_id": "deliv_123",
        "doc_type": "design_spec",
        "version": "2.0",
        "chunk_index": 5,
        "chunk_text": "...",
        "security_tags": ["client_scoped"],
        "created_at": "2025-10-21T10:00:00Z"
    }
}
```

**Metadata Filters (enforced at query time):**
```python
# Client user filter
filter = {
    "must": [
        {"key": "client_id", "match": {"value": jwt_claims.client_id}},
        {"key": "security_tags", "match": {"value": "client_scoped"}}
    ]
}

# Staff filter (broader access)
filter = {
    "must": [
        {"key": "account_id", "match": {"value": jwt_claims.account_id}}
    ]
}
```

---

## 6. Security Architecture

### 6.1 Authentication Flow

```
┌──────┐                                    ┌─────────┐
│Client│                                    │ Auth0   │
└──┬───┘                                    └────┬────┘
   │                                             │
   │ 1. Login redirect                           │
   ├─────────────────────────────────────────────>
   │                                             │
   │ 2. Authenticate user                        │
   │                                             │
   │ 3. Return JWT (access + refresh tokens)     │
   <─────────────────────────────────────────────┤
   │                                             │
   │ 4. Request + Bearer token                ┌──┴───┐
   ├─────────────────────────────────────────>│ API  │
   │                                           └──┬───┘
   │ 5. Validate JWT signature                   │
   │ 6. Extract claims (user_id, role, client_id)│
   │ 7. Apply row-level filters                  │
   │ 8. Response                                 │
   <─────────────────────────────────────────────┤
```

### 6.2 Authorization Model (RBAC + ABAC)

**Roles:**
- `admin`: Full access to all resources
- `sales`: CRM, opportunities, proposals
- `pm`: Projects, tasks, deliverables
- `finance`: Invoices, payments, AR reports
- `client_user`: Own projects only (scoped by `client_id`)

**Policies (example):**
```python
# Can approve deliverable?
def can_approve_deliverable(actor: Actor, deliverable: Deliverable) -> bool:
    # PM can approve any deliverable
    if actor.role == "pm" or actor.role == "admin":
        return True

    # Client user can approve their own project's deliverables
    if actor.role == "client_user":
        project = get_project(deliverable.project_id)
        return project.client_id == actor.client_id

    return False
```

### 6.3 Data Security Layers

| Layer | Mechanism | Example |
|-------|-----------|---------|
| **Transport** | TLS 1.3 | HTTPS only, HSTS headers |
| **Authentication** | OAuth 2.0 / OIDC | JWT with RS256 signing |
| **Authorization** | RBAC + row-level filtering | `WHERE client_id = :jwt.client_id` |
| **Encryption at Rest** | Volume encryption | Docker volume encryption |
| **Audit Logging** | Immutable event log | All mutations logged with actor |
| **Secret Management** | Env vars + vault | No secrets in code/config |
| **Content Security** | Signed URLs | S3 pre-signed URLs (15 min TTL) |

### 6.4 Threat Model

| Threat | Mitigation |
|--------|------------|
| **Cross-tenant data access** | Row-level filters enforced in middleware |
| **SQL injection** | Parameterized queries, Pydantic validation |
| **XSS attacks** | CSP headers, React auto-escaping |
| **CSRF attacks** | SameSite cookies, CORS configuration |
| **DDoS** | Rate limiting (slowapi), CDN caching |
| **Credential stuffing** | OAuth provider rate limits, MFA |
| **Privilege escalation** | Least-privilege roles, policy enforcement |
| **Data exfiltration** | Audit logs, alert on anomalous queries |

---

## 7. Integration Patterns

### 7.1 Saga Pattern (Long-Running Workflows)

**Example: Contract Signing → Project Kickoff**

```python
class ContractSigningSaga:
    """
    Orchestrates: Contract signed → Project created → Deposit invoice issued
    """

    @on_event("ContractSigned")
    async def handle_contract_signed(self, event: ContractSigned):
        # Step 1: Create project
        cmd = CreateProject(
            opportunity_id=event.data["opportunity_id"],
            contract_id=event.aggregate["id"],
            account_id=event.meta["account_id"],
        )
        result = await command_bus.send(cmd)

        if result.is_err():
            # Compensate: Mark contract as failed to provision
            await self.emit_compensation(event, result.error)
            return

        project_id = result.value.aggregate["id"]

        # Step 2: Issue deposit invoice
        cmd = IssueInvoice(
            project_id=project_id,
            invoice_type="deposit",
            amount=event.data["deposit_amount"],
            account_id=event.meta["account_id"],
        )
        result = await command_bus.send(cmd)

        if result.is_err():
            # Compensate: Archive project (can't bill)
            await self.archive_project(project_id)
            return

        # Step 3: Notify team
        await notification_service.send(
            template="project_kickoff",
            recipients=get_team(account_id),
            context={"project_id": project_id}
        )
```

### 7.2 Event Choreography (Decoupled Reactions)

```python
# Embedder service listens to multiple events
class EmbedderWorker:

    @on_event("ProposalShared")
    async def embed_proposal(self, event: ProposalShared):
        artifact_uri = event.data["artifact_uri"]
        chunks = await self.chunk_document(artifact_uri)

        for i, chunk in enumerate(chunks):
            vector = await self.embed(chunk.text)
            await qdrant.upsert(
                collection="proposals",
                point={
                    "id": f"{event.aggregate['id']}#chunk_{i}",
                    "vector": vector,
                    "payload": {
                        "account_id": event.meta["account_id"],
                        "client_id": event.meta["client_id"],
                        "chunk_text": chunk.text,
                        "security_tags": ["client_scoped"],
                    }
                }
            )

    @on_event("DeliverableSubmitted")
    async def embed_deliverable(self, event: DeliverableSubmitted):
        # Similar logic for deliverables
        pass
```

### 7.3 API Client Pattern

**Next.js → FastAPI:**
```typescript
// lib/api.ts
const API_BASE = process.env.NEXT_PUBLIC_API_URL;

export async function approveDeliverable(
  deliverableId: string,
  comment?: string
): Promise<Result<void>> {
  const res = await fetch(`${API_BASE}/deliverables/${deliverableId}/approve`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Authorization': `Bearer ${getToken()}`,
    },
    body: JSON.stringify({ comment }),
  });

  if (!res.ok) {
    const error = await res.json();
    return { ok: false, error };
  }

  return { ok: true };
}

// components/DeliverableCard.tsx
export function DeliverableCard({ deliverable }) {
  const [approving, setApproving] = useState(false);

  const handleApprove = async () => {
    setApproving(true);
    const result = await approveDeliverable(deliverable.id);
    if (result.ok) {
      toast.success('Deliverable approved');
      mutate(`/projects/${deliverable.project_id}`); // SWR revalidate
    } else {
      toast.error(result.error.message);
    }
    setApproving(false);
  };

  return (
    <Card>
      {/* ... */}
      <Button onClick={handleApprove} loading={approving}>
        Approve
      </Button>
    </Card>
  );
}
```

---

## 8. Deployment Architecture

### 8.1 Local Development (Docker Compose)

```yaml
# docker-compose.yml
services:
  redpanda:
    image: redpandadata/redpanda:v24.2.4
    ports: ["9092:9092", "8081:8081"]
    volumes: ["redpanda-data:/var/lib/redpanda/data"]

  materialize:
    image: materialize/materialized:v0.86.0
    ports: ["6875:6875"]
    depends_on: [redpanda]

  qdrant:
    image: qdrant/qdrant:v1.12.0
    ports: ["6333:6333"]
    volumes: ["qdrant-data:/qdrant/storage"]

  ollama:
    image: ollama/ollama:0.3.12
    ports: ["11434:11434"]
    volumes: ["ollama-data:/root/.ollama"]

  api-command:
    build: ./services/api_command
    ports: ["8000:8000"]
    env_file: .env
    depends_on: [redpanda]

  api-read:
    build: ./services/api-read
    ports: ["8001:8001"]
    env_file: .env
    depends_on: [materialize, qdrant]

  embedder:
    build: ./services/embedder
    depends_on: [redpanda, qdrant]

  workers:
    build: ./services/workers
    depends_on: [redpanda, materialize]

  web:
    build: ./apps/web
    ports: ["3000:3000"]
    env_file: .env
    depends_on: [api-command, api-read]
```

### 8.2 Production (Kubernetes - Optional)

```yaml
# k8s/deployments/api-command.yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api-command
spec:
  replicas: 3
  selector:
    matchLabels:
      app: api-command
  template:
    metadata:
      labels:
        app: api-command
    spec:
      containers:
      - name: api
        image: registry/api-command:2.0.0
        ports:
        - containerPort: 8000
        env:
        - name: REDPANDA_BROKERS
          valueFrom:
            configMapKeyRef:
              name: app-config
              key: redpanda_brokers
        resources:
          requests:
            memory: "256Mi"
            cpu: "250m"
          limits:
            memory: "512Mi"
            cpu: "500m"
        livenessProbe:
          httpGet:
            path: /health
            port: 8000
          initialDelaySeconds: 10
          periodSeconds: 10
        readinessProbe:
          httpGet:
            path: /health/ready
            port: 8000
          initialDelaySeconds: 5
          periodSeconds: 5
```

### 8.3 Scaling Strategy

| Component | Scaling | Bottleneck | Mitigation |
|-----------|---------|------------|------------|
| **API Command** | Horizontal (3-10 pods) | Kafka producer throughput | Batching, async |
| **API Read** | Horizontal (5-20 pods) | Materialize query | Caching, indexes |
| **Embedder** | Horizontal (2-5 pods) | GPU availability | Queue depth, backpressure |
| **Workers** | Horizontal (1-3 pods) | Saga state consistency | Idempotency, versioning |
| **Redpanda** | Vertical + partitions | Disk I/O | SSD, tiered storage |
| **Materialize** | Vertical | Memory for views | Selective materialization |
| **Qdrant** | Horizontal sharding | Vector search latency | Quantization, HNSW tuning |

---

## 9. Observability Architecture

### 9.1 Logging Stack

```
Application Logs (structlog) → JSON
   ↓
stdout/stderr
   ↓
Docker logging driver
   ↓
Loki (aggregation)
   ↓
Grafana (visualization)
```

**Log Structure:**
```json
{
  "event": "deliverable_approved",
  "level": "info",
  "timestamp": "2025-10-21T10:32:00.123Z",
  "service": "api-command",
  "version": "2.0.0",
  "environment": "production",
  "correlation_id": "abc-123-def",
  "trace_id": "0123456789abcdef",
  "span_id": "fedcba9876543210",
  "actor": {
    "user_id": "u_42",
    "role": "client_user"
  },
  "deliverable_id": "deliv_123",
  "project_id": "proj_9a8b",
  "duration_ms": 45
}
```

### 9.2 Metrics (Prometheus)

**Standard Metrics:**
- `http_requests_total{method, path, status}` - Request count
- `http_request_duration_seconds{method, path}` - Latency histogram
- `kafka_producer_lag{topic}` - Producer lag
- `kafka_consumer_lag{topic, group}` - Consumer lag
- `materialize_view_freshness_seconds{view}` - View lag
- `qdrant_search_duration_seconds{collection}` - Vector search latency

**Business Metrics:**
- `opportunities_created_total{stage}` - Pipeline activity
- `deliverables_approved_total{project}` - Delivery velocity
- `invoices_issued_total{type}` - Finance activity
- `rag_queries_total{intent}` - AI usage

### 9.3 Tracing (OpenTelemetry)

**Trace Flow:**
```
[Web Request] → [API Command] → [Kafka Produce] → [Worker] → [Kafka Produce]
  span1            span2             span3           span4        span5

  All spans share trace_id: "abc-123"
  Parent-child relationships via span_id
```

**Example Trace:**
```python
from opentelemetry import trace

tracer = trace.get_tracer(__name__)

@router.post("/deliverables/{id}/approve")
async def approve_deliverable(id: str, body: ApproveDeliverable):
    with tracer.start_as_current_span("approve_deliverable") as span:
        span.set_attribute("deliverable.id", id)
        span.set_attribute("actor.role", body.approved_by_role)

        # Command handling
        result = await handler.handle(body)

        span.set_attribute("result.status", "success" if result.is_ok() else "error")

        return result
```

### 9.4 Health Checks

**Liveness Probe (`/health`):**
- API process running
- Basic dependencies reachable

**Readiness Probe (`/health/ready`):**
- Kafka brokers reachable
- Materialize accepting queries
- Qdrant accepting searches
- Adequate resource headroom

**Example:**
```python
@router.get("/health/ready")
async def health_ready():
    checks = {
        "kafka": await check_kafka(),
        "materialize": await check_materialize(),
        "qdrant": await check_qdrant(),
    }

    all_healthy = all(c["status"] == "healthy" for c in checks.values())

    return JSONResponse(
        status_code=200 if all_healthy else 503,
        content={"status": "healthy" if all_healthy else "degraded", "checks": checks}
    )
```

---

## 10. Development Architecture

### 10.1 Repository Structure (Monorepo)

```
stream-lakehouse-rag/
├── .github/
│   └── workflows/
│       ├── ci.yml
│       ├── docker-build.yml
│       └── release.yml
├── apps/
│   ├── web/                   # Next.js client portal
│   │   ├── app/
│   │   ├── components/
│   │   ├── lib/
│   │   └── package.json
│   └── admin/                 # Next.js admin portal (optional)
├── services/
│   ├── api-command/           # Write API
│   │   ├── commands/
│   │   ├── domain/
│   │   ├── infra/
│   │   ├── main.py
│   │   ├── Dockerfile
│   │   └── __init__.py              # dependency management via repo-level pyproject
│   ├── api-read/              # Read API
│   │   ├── queries/
│   │   ├── infra/
│   │   ├── main.py
│   │   └── __init__.py              # dependency management via repo-level pyproject
│   ├── embedder/              # Vector embedding worker
│   ├── workers/               # Saga orchestrators
│   └── rag/                   # RAG assistant
├── libs/
│   ├── eventbus/              # Kafka/Redpanda helpers
│   │   ├── producer.py
│   │   ├── consumer.py
│   │   └── dlq.py
│   ├── schemas/               # Shared Pydantic models
│   │   ├── events.py
│   │   ├── commands.py
│   │   └── views.py
│   └── clients/               # SDK for inter-service calls
├── shared/                    # Shared utilities (from v2.0)
│   ├── exceptions.py
│   ├── logging_config.py
│   ├── middleware.py
│   └── openapi.py
├── infra/
│   ├── docker-compose.yml
│   ├── docker-compose.test.yml
│   ├── k8s/                   # Optional k8s manifests
│   └── terraform/             # Optional cloud infra
├── scripts/
│   ├── seed.py                # Demo data generator
│   ├── migrate.py             # Schema migrations
│   └── backup.sh              # Backup scripts
├── docs/
│   ├── v2-ops-version.md      # Product blueprint
│   ├── v2-ops-architecture.md # This document
│   ├── v2-ops-execution-plan.md
│   └── adrs/                  # Architecture Decision Records
├── .pre-commit-config.yaml
├── pyproject.toml
├── Makefile
└── VERSION
```

### 10.2 Development Workflow

```
┌─────────────┐
│ Local Dev   │
└──────┬──────┘
       │
       │ 1. make up (start stack)
       │ 2. make seed (load test data)
       │ 3. Edit code
       │ 4. pre-commit runs on staged files
       │ 5. make test
       │ 6. git commit
       │
       v
┌─────────────┐
│ Git Push    │
└──────┬──────┘
       │
       │ GitHub Actions CI
       │ - Lint (ruff, black, mypy)
       │ - Test (pytest)
       │ - Security (bandit, pip-audit)
       │ - Build Docker images
       │ - Integration tests
       │
       v
┌─────────────┐
│ PR Review   │
└──────┬──────┘
       │
       │ Merge to main
       │
       v
┌─────────────┐
│ Release     │
└──────┬──────┘
       │
       │ - Tag version (v2.x.y)
       │ - Build release images
       │ - Deploy to staging
       │ - Deploy to production
       │
       v
┌─────────────┐
│ Monitor     │
└─────────────┘
```

### 10.3 Testing Strategy

| Type | Scope | Tools | Coverage Target |
|------|-------|-------|----------------|
| **Unit** | Pure functions, domain logic | pytest, hypothesis | >90% |
| **Integration** | Service + dependencies | pytest + docker-compose | >80% |
| **Contract** | API schemas, event schemas | Pydantic, OpenAPI snapshot | 100% |
| **E2E** | Full user flows | Playwright, Cypress | Critical paths |
| **Performance** | Load, stress, spike | Locust, k6 | SLA validation |
| **Security** | Vulns, secrets, OWASP Top 10 | Bandit, pip-audit, OWASP ZAP | No high/critical |

---

## Appendix

### A. Glossary

- **Aggregate**: DDD pattern - cluster of domain objects treated as a single unit
- **CQRS**: Command Query Responsibility Segregation - separate read/write models
- **Event Sourcing**: Persist state changes as immutable events
- **Saga**: Long-running transaction spanning multiple aggregates/services
- **Materialized View**: Pre-computed query result, incrementally updated
- **RAG**: Retrieval-Augmented Generation - LLM + vector search
- **DLQ**: Dead Letter Queue - failed events for manual retry
- **Idempotency**: Same request produces same result, safe to retry

### B. References

- [Event Sourcing Patterns](https://www.eventstore.com/blog/event-sourcing-patterns)
- [Materialize Documentation](https://materialize.com/docs/)
- [Qdrant Vector DB](https://qdrant.tech/documentation/)
- [FastAPI Best Practices](https://github.com/zhanymkanov/fastapi-best-practices)
- [Structlog Documentation](https://www.structlog.org/)

### C. ADRs (Architecture Decision Records)

To be populated in `docs/adrs/`:
- ADR-001: Event-First Architecture
- ADR-002: Materialize for CQRS Read Models
- ADR-003: Local-First Deployment with Docker Compose
- ADR-004: Row-Level Security for Multi-Tenancy
- ADR-005: Scoped RAG Collections per Client

---

**Document Status**: Blueprint
**Next Review**: Before Phase 1 execution
**Approval**: Pending
