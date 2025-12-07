# Stream Lakehouse RAG — Agency OS

A detailed, end‑to‑end blueprint for a digital agency operating system built on a local‑first, event‑driven stack (Redpanda → Materialize → FastAPI → Qdrant → Ollama). This document is the single source of truth for product scope, architecture, interfaces, schemas, code patterns, and repo structure.

## Related Documentation

This document is part of the v2 Ops Version documentation suite:

- **[v2-ops-version.md](v2-ops-version.md)** (this document): Product blueprint and functional specifications
- **[v2-ops-architecture.md](v2-ops-architecture.md)**: Detailed solution architecture and technical design
- **[v2-ops-project-plan.md](v2-ops-project-plan.md)**: High-level project milestones and workstreams
- **[v2-ops-execution-plan.md](v2-ops-execution-plan.md)**: Detailed sprint-by-sprint execution roadmap

**Foundation Documents**:
- [MIGRATION_GUIDE.md](MIGRATION_GUIDE.md): v1.x to v2.0 upgrade guide
- [V2_RELEASE_SUMMARY.md](V2_RELEASE_SUMMARY.md): v2.0 platform capabilities
- [CHANGELOG.md](CHANGELOG.md): Complete version history

---

## 0) Vision & Scope

**Goal:** Operate an agency from pre‑sales to case studies using an immutable event log, real‑time views, and privacy‑first AI.

**Outcomes**

* Predictable delivery and billing using canonical events and CQRS views.
* Client‑visible portal with live status, deliverables, and invoice ledger.
* RAG assistants to draft proposals/SOWs, status reports, retros, and FAQs, grounded in source documents.

**Non‑Goals (for v1)**

* Complex resource scheduling optimization.
* Cross‑client search in RAG (v1 is strictly client/project‑scoped).

---

## 1) Functional Requirements

### 1.1 Pre‑Sales & Contracting

* Create/manage **Accounts**, **Contacts**, **Opportunities**.
* Draft/share/sign **Proposals** and **Contracts/SOWs**.
* Mark opportunity stages; auto‑create **Project** on signing.

### 1.2 Delivery & QA

* Plan **Milestones**, **Tasks**, **Deliverables**.
* Submit deliverables, collect client feedback/approval.
* Log risks, decisions, quality checks, and bugs.

### 1.3 Finance

* Issue **Invoices** (deposit/milestone/time & materials).
* Record **Payments**, compute **AR aging**.

### 1.4 Closure & Marketing

* Generate retros, NPS surveys.
* Draft and publish **Case Studies** with client approval.

### 1.5 Client Visibility

* Client portal with status, recent deliverables, upcoming milestones, open invoices, and a project‑scoped **Ask‑AI**.

---

## 2) Non‑Functional Requirements

* **Local‑first**: All services run via Docker Compose, option to move to k8s later.
* **Event sourcing** with exactly‑once semantics at the handler level.
* **CQRS** via Materialize materialized views.
* **Security**: Row‑level access by `client_id` or `account_id`; signed URLs for artifacts.
* **Observability**: Health, metrics, traces; dead‑letter topics.
* **Hermetic builds**: Version‑pinned containers.

---

## 3) System Architecture

```
┌─────────────┐        JSON Commands     ┌───────────────┐
│   Frontend  │  ─────────────────────▶  │   FastAPI     │
│  (Next.js)  │   (REST/WS, OAuth)       │  (Commands)   │
└──────┬──────┘                           └──────┬────────┘
       │  Client Portal / Admin                  │ emits Events
       ▼                                         ▼
┌─────────────────┐  Kafka‑compatible     ┌─────────────────┐
│    Redpanda     │◀──────────────────────│ Command Handlers │
│ (Event Log)     │  topics per domain    │  (Workers)       │
└────┬────────┬───┘                       └──────┬───────────┘
     │        │                                   │
     │        └──────────────▶  Embedding Worker  │  (files→Qdrant)
     │                                            ▼
     ▼                                    ┌───────────────┐
┌──────────────┐ SQL over streams         │    Qdrant     │
│ Materialize  │◀────────────────────────▶│ (Vectors/RAG) │
│ (Read Views) │                          └──────┬────────┘
└──────┬───────┘                                 │
       │ REST (readonly)                         │ RAG
       ▼                                         ▼
   ┌─────────┐                             ┌──────────────┐
   │  API    │  ─────────────────────────▶ │  RAG/Ollama  │
   │ (FastAPI read)                        │  (LLM Q&A)   │
   └─────────┘                             └──────────────┘
```

---

## 4) Core Domain Model (Aggregates & Events)

### 4.1 Aggregates

* **Account**: company/brand we serve.
* **Contact**: person at account.
* **Opportunity**: pre‑sales record with stage and amount.
* **Proposal** / **Contract**: artifacts and signatures.
* **Project**: container for milestones/tasks/deliverables.
* **Task** & **Deliverable**: execution units; acceptance gate.
* **Invoice**/**Payment**: finance.
* **Risk**, **Bug**, **Status Report**, **Case Study**.

### 4.2 Event Types (canonical)

`AccountCreated`, `ContactAdded`, `OpportunityCreated`, `StageChanged`, `ProposalDrafted`, `ProposalShared`, `ProposalSigned`, `ContractIssued`, `ContractSigned`, `ProjectStarted`, `MilestonePlanned`, `TaskCreated`, `DeliverableSubmitted`, `ClientFeedbackReceived`, `DeliverableApproved`, `InvoiceIssued`, `PaymentReceived`, `RiskLogged`, `QACheckRun`, `ProjectRetrospectiveRecorded`, `CaseStudyPublished`, `NPSSurveyCompleted`.

---

## 5) Kafka/Redpanda Topics

```
crm.accounts
crm.contacts
crm.opportunities
sales.proposals
legal.contracts
pm.projects
pm.milestones
pm.tasks
pm.deliverables
qa.quality
finance.invoices
finance.payments
mkt.case_studies
support.tickets
```

Partition key guideline: aggregate id. Value: event envelope (see §9.1). Use compaction + retention.

---

## 6) Materialize (Read Models)

### 6.1 Pipeline

```sql
CREATE MATERIALIZED VIEW mv_pipeline AS
SELECT o.id, a.name AS account_name, o.stage, o.amount,
       MAX(p.shared_at) AS last_proposal_shared,
       MAX(c.signed_at) AS contract_signed_at
FROM opportunities o
LEFT JOIN accounts a ON a.id = o.account_id
LEFT JOIN proposals p ON p.opportunity_id = o.id
LEFT JOIN contracts c ON c.opportunity_id = o.id
GROUP BY o.id, a.name, o.stage, o.amount;
```

### 6.2 Project Burn‑up

```sql
CREATE MATERIALIZED VIEW mv_project_burn AS
SELECT t.project_id,
       SUM(CASE WHEN t.status='Done' THEN t.estimate_hours ELSE 0 END) AS hours_done,
       SUM(t.estimate_hours) AS hours_total,
       MIN(p.started_at) AS project_start,
       MAX(CASE WHEN t.status='Done' THEN t.completed_at END) AS last_done
FROM tasks t
JOIN projects p ON p.id = t.project_id
GROUP BY t.project_id;
```

### 6.3 AR Aging

```sql
CREATE MATERIALIZED VIEW mv_ar_aging AS
SELECT i.account_id, a.name,
       SUM(CASE WHEN age<=30 THEN i.amount ELSE 0 END) AS d0_30,
       SUM(CASE WHEN age BETWEEN 31 AND 60 THEN i.amount ELSE 0 END) AS d31_60,
       SUM(CASE WHEN age>60 THEN i.amount ELSE 0 END) AS d60_plus
FROM (
  SELECT id, account_id, amount,
         DATE_PART('day', now() - issued_at) AS age
  FROM invoices WHERE status='Open'
) i
JOIN accounts a ON a.id = i.account_id
GROUP BY i.account_id, a.name;
```

### 6.4 Client Portal Summary

```sql
CREATE MATERIALIZED VIEW mv_client_portal AS
SELECT p.client_id, p.id AS project_id, p.name AS project_name,
       latest_status.status_text, latest_status.reported_at,
       array_agg(d ORDER BY d.submitted_at DESC LIMIT 5) AS recent_deliverables
FROM projects p
LEFT JOIN LATERAL (
  SELECT status_text, reported_at FROM project_status
  WHERE project_id = p.id ORDER BY reported_at DESC LIMIT 1
) latest_status ON TRUE
LEFT JOIN deliverables d ON d.project_id = p.id
GROUP BY p.client_id, p.id, p.name, latest_status.status_text, latest_status.reported_at;
```

---

## 7) API Surface (FastAPI)

### 7.1 Authentication & Roles

* OAuth/OIDC (Auth0 or self‑hosted). Roles: `admin`, `sales`, `pm`, `finance`, `client_user`.
* Access token carries `client_id` claims for client users.

### 7.2 Command Endpoints (write)

```http
POST /opportunities/{id}/advance-stage
POST /proposals/{id}/share
POST /contracts/{id}/sign
POST /projects/{id}/plan-milestone
POST /tasks
POST /deliverables/{id}/submit
POST /deliverables/{id}/approve
POST /invoices
POST /payments
```

**Example** — Approve Deliverable

```http
POST /deliverables/deliv_123/approve
Content-Type: application/json
{
  "approved_by": "client_user_7",
  "comment": "Looks good. Ship."
}
```

### 7.3 Query Endpoints (read)

```http
GET /pipeline
GET /projects/{id}/health
GET /ar-aging
GET /clients/{id}/projects
GET /clients/{id}/status
GET /clients/{id}/deliverables
POST /rag/ask
POST /rag/draft
```

### 7.4 OpenAPI Snippet

```yaml
paths:
  /projects/{id}/health:
    get:
      summary: Project health snapshot
      responses:
        '200':
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProjectHealth'
components:
  schemas:
    ProjectHealth:
      type: object
      properties:
        project_id: { type: string }
        burn: { type: object }
        risks: { type: array, items: { $ref: '#/components/schemas/Risk' } }
```

---

## 8) Frontend Product Spec (Next.js)

### 8.1 Personas

* **Sales**: pipeline, proposals, contracts.
* **PM/Delivery**: milestones, tasks, deliverables, risks.
* **Finance**: invoices, payments, AR aging.
* **Client User**: status, deliverables, invoices, Ask‑AI.

### 8.2 App Structure (Routes)

```
/
/sales/pipeline
/opps/[opportunityId]
/projects
/projects/[projectId]
/finance/ar
/clients/[clientId]/portal
/ai/ask (scoped)
```

### 8.3 Key Screens

* **Pipeline**: table with stages, amounts, last action; filters.
* **Project Detail**: burn‑up widget, latest status, deliverables list, risks, upcoming milestones, approvals.
* **Client Portal**: summary card, deliverables timeline, invoices, Ask‑AI chat.

### 8.4 UI Components

* Cards, DataTable, StatusPill (R/A/G), Timeline, InvoiceList, ChatPanel.

### 8.5 State & Data Access

* Read: REST fetcher (SWR) against read APIs.
* Write: command POSTs; optimistic UI gated by event confirmations (WS push or poll).

### 8.6 Authorization

* Route guards by role; project pages apply `client_id` filter if client user.

---

## 9) Schemas & Code Patterns

### 9.1 Event Envelope (JSON Schema)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:schema:event-envelope",
  "type": "object",
  "required": ["event_id", "type", "occurred_at", "aggregate", "data", "meta"],
  "properties": {
    "event_id": { "type": "string" },
    "type": { "type": "string" },
    "occurred_at": { "type": "string", "format": "date-time" },
    "aggregate": {
      "type": "object",
      "properties": { "type": {"type": "string"}, "id": {"type": "string"} },
      "required": ["type", "id"]
    },
    "actor": { "type": "object", "properties": { "user_id": {"type":"string"}, "role": {"type":"string"} } },
    "data": { "type": "object" },
    "meta": { "type": "object", "properties": { "account_id": {"type":"string"}, "client_id": {"type":"string"}, "privacy": {"type":"string"} } }
  }
}
```

### 9.2 Example Events

**DeliverableSubmitted**

```json
{
  "event_id": "evt_01H...",
  "type": "DeliverableSubmitted",
  "occurred_at": "2025-10-21T10:32:00Z",
  "aggregate": { "type": "Deliverable", "id": "deliv_123" },
  "actor": { "user_id": "u_42", "role": "pm" },
  "data": {
    "project_id": "proj_9a8b",
    "milestone_id": "ms_3",
    "title": "Homepage v2.0",
    "artifact_uri": "s3://…/homepage-v2.pdf",
    "notes": "Includes A/B copy variant B"
  },
  "meta": { "account_id": "acct_acme", "client_id": "cl_acme", "privacy": "client_scoped" }
}
```

**InvoiceIssued**

```json
{
  "event_id": "evt_01I...",
  "type": "InvoiceIssued",
  "occurred_at": "2025-10-22T09:00:00Z",
  "aggregate": { "type": "Invoice", "id": "inv_001" },
  "data": {
    "project_id": "proj_9a8b",
    "account_id": "acct_acme",
    "amount": 12000,
    "currency": "USD",
    "issued_at": "2025-10-22T09:00:00Z",
    "due_days": 30
  },
  "meta": { "account_id": "acct_acme", "client_id": "cl_acme", "privacy": "client_scoped" }
}
```

### 9.3 FastAPI Command Handler (Python)

```python
# services/api/commands/deliverables.py
from fastapi import APIRouter, Depends, HTTPException
from ..deps import get_producer, require_role
from ..models import ApproveDeliverable
import uuid, datetime as dt

router = APIRouter(prefix="/deliverables", tags=["deliverables"])

@router.post("/{deliverable_id}/approve", dependencies=[Depends(require_role(["pm","client_user"]))])
async def approve_deliverable(deliverable_id: str, body: ApproveDeliverable, producer=Depends(get_producer)):
    event = {
        "event_id": str(uuid.uuid4()),
        "type": "DeliverableApproved",
        "occurred_at": dt.datetime.utcnow().isoformat()+"Z",
        "aggregate": {"type": "Deliverable", "id": deliverable_id},
        "actor": {"user_id": body.approved_by, "role": "client_user"},
        "data": {"comment": body.comment},
        "meta": {"account_id": body.account_id, "client_id": body.client_id, "privacy": "client_scoped"}
    }
    await producer.send_and_wait("pm.deliverables", value=event, key=deliverable_id.encode())
    return {"ok": True}
```

### 9.4 Pydantic Models

```python
# services/api/models.py
from pydantic import BaseModel
class ApproveDeliverable(BaseModel):
    approved_by: str
    comment: str | None = None
    account_id: str
    client_id: str
```

### 9.5 Qdrant Collections & Payload

```json
{
  "collection": "deliverables",
  "id": "deliv_123#chunk_5",
  "vector": [0.12, -0.44, ...],
  "payload": {
    "account_id": "acct_acme",
    "project_id": "proj_9a8b",
    "doc_type": "design_spec",
    "version": "2.0",
    "security_tags": ["client_scoped"]
  }
}
```

### 9.6 Embedding Worker (Python pseudocode)

```python
while True:
    evt = consume("sales.proposals", "legal.contracts", "pm.deliverables")
    if evt.type in ("ProposalShared", "ContractSigned", "DeliverableSubmitted"):
        file = fetch_artifact(evt.data["artifact_uri"])
        chunks = chunk(file, max_tokens=600)
        for i, chunk in enumerate(chunks):
            vec = embed(chunk)  # local model
            qdrant.upsert(collection=collection_for(evt.type), id=f"{evt.aggregate['id']}#{i}",
                          vector=vec, payload=build_payload(evt))
```

---

## 10) Security & RBAC

### 10.1 Role Matrix

| Capability          | sales | pm | finance | admin |        client_user |
| ------------------- | ----: | -: | ------: | ----: | -----------------: |
| Read pipeline       |     ✓ |    |         |     ✓ |                    |
| Create proposal     |     ✓ |    |         |     ✓ |                    |
| Approve deliverable |       |  ✓ |         |     ✓ |            ✓ (own) |
| View invoices       |       |    |       ✓ |     ✓ |            ✓ (own) |
| Ask‑AI (scoped)     |     ✓ |  ✓ |       ✓ |     ✓ | ✓ (project‑scoped) |

### 10.2 Row‑Level Security

* All queries include `WHERE project.client_id = :jwt.client_id` for client users.
* Embeddings carry `security_tags` enforced at query time.

---

## 11) Observability & Reliability

* `/healthz` per service; dependency checks for Redpanda, Materialize, Qdrant, Ollama.
* Metrics: consumer lag, DLQ size, request latency.
* DLQ topics per domain; replay scripts for poison events.

---

## 12) Testing Strategy

* **Unit**: command validators, adapters.
* **Contract**: API schemas via OpenAPI snapshots.
* **Integration**: docker‑compose with test profile spins full stack.
* **RAG evals**: weekly prompts with ground‑truth answers.

---

## 13) Local Dev & Ops

### 13.1 docker-compose.yml (excerpt)

```yaml
services:
  redpanda:
    image: redpandadata/redpanda:latest
  materialize:
    image: materialize/materialized:latest
  api:
    build: ./services/api
    env_file: .env
    depends_on: [redpanda, materialize]
  qdrant:
    image: qdrant/qdrant:latest
  ollama:
    image: ollama/ollama:latest
  embedder:
    build: ./services/embedder
    depends_on: [qdrant, redpanda]
```

### 13.2 Makefile (targets)

```makefile
up: ## run stack
	docker compose up -d

down: ## stop stack
	docker compose down -v

seed: ## seed demo data
	python scripts/seed.py

e2e: ## run end-to-end tests
	pytest -m e2e
```

### 13.3 .env.example

```
JWT_ISSUER=...
JWT_AUDIENCE=...
DB_URI=postgresql://materialize@materialize:6875/materialize
REDPANDA_BROKERS=redpanda:9092
QDRANT_URL=http://qdrant:6333
OLLAMA_URL=http://ollama:11434
```

---

## 14) Git Repository Structure

### 14.1 Monorepo Layout

```
repo/
├── apps/
│   ├── web/                  # Next.js client portal + admin
│   └── admin/                # (optional) separate backoffice
├── services/
│   ├── api/                  # FastAPI (read+write)
│   │   ├── commands/
│   │   ├── queries/
│   │   ├── models/
│   │   ├── deps.py
│   │   └── main.py
│   ├── embedder/             # workers to chunk/embed/upsert
│   └── workers/              # policies/sagas, schedulers
├── infra/
│   ├── docker-compose.yml
│   ├── k8s/                  # optional manifests
│   └── terraform/            # optional cloud infra
├── libs/
│   ├── eventbus/             # Kafka/Redpanda helpers
│   ├── schemas/              # JSON Schemas & Pydantic models
│   └── clients/              # SDKs for API/RAG
├── scripts/
│   └── seed.py
├── docs/
│   └── blueprint.md          # this document
├── .github/
│   └── workflows/
│       ├── ci.yml
│       └── release.yml
└── Makefile
```

### 14.2 Branching & Releases

* **main** (protected), **develop**, feature branches `feat/*`, hotfix `fix/*`.
* Semantic versioning via tags; Docker images per service tagged with git SHA and semver.

---

## 15) CI/CD (GitHub Actions)

```yaml
name: ci
on: [push, pull_request]
jobs:
  build-test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - run: pip install -e ".[dev]"
      - run: pytest -q
      - run: docker compose -f infra/docker-compose.yml config
  docker:
    needs: build-test
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: docker/setup-buildx-action@v3
      - uses: docker/login-action@v3
        with: { username: ${{ secrets.DOCKER_USER }}, password: ${{ secrets.DOCKER_PASS }} }
      - run: docker build -t org/api:${{ github.sha }} services/api
      - run: docker push org/api:${{ github.sha }}
```

---

## 16) Sagas/Policies (End‑to‑End Flows)

### 16.1 Pre‑Sales → Contract

* `OpportunityCreated` ⇒ ensure estimate within 48h, else reminder `TaskCreated`.
* `ProposalSigned` ⇒ `OpportunityWon` ⇒ `ContractIssued`.
* `ContractSigned` ⇒ `ProjectStarted` + kickoff checklist `QACheckRun` + deposit `InvoiceIssued`.

### 16.2 Delivery

* `ProjectStarted` ⇒ template milestones/tasks.
* `DeliverableSubmitted` ⇒ notify client + SLA timer; on `ClientFeedbackReceived` ⇒ approve or create change request.
* `MilestoneCompleted` ⇒ bill if billable.

### 16.3 Closure

* All invoices paid & milestones done ⇒ auto‑draft retro + case study; NPS survey; request testimonial.

---

## 17) Frontend Snippets

**Next.js data fetcher (read view)**

```ts
export async function getProjectHealth(id: string){
  const r = await fetch(`/api/projects/${id}/health`, { credentials: 'include' });
  if(!r.ok) throw new Error('Failed');
  return r.json();
}
```

**Approval Action**

```ts
export async function approveDeliverable(id: string, comment?: string){
  await fetch(`/api/deliverables/${id}/approve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ approved_by: 'me', comment })
  });
}
```

---

## 18) Security Notes

* All artifacts stored with pre‑signed URLs; never inline sensitive file data in events.
* PII minimization in embeddings; client‑scoped filtering enforced in the RAG query path.

---

## 19) Glossary

* **Aggregate**: domain entity with its own event stream.
* **Event Sourcing**: state derived from event history.
* **CQRS**: separate read (views) and write (commands) models.
* **RAG**: Retrieve relevant context chunks, generate grounded answer.

---

## 20) Roadmap Cutlines

* **Phase 1**: CRM ingestion, pipeline, proposal upload → embeddings, `/rag/ask`.
* **Phase 2**: Contract saga, client portal v1, deliverable approval loop.
* **Phase 3**: Finance integration, AR aging, milestone billing.
* **Phase 4**: QA/support, NPS, case studies, RAG across delivery artifacts.
