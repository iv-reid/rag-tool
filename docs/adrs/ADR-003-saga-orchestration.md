# ADR-003: Saga Orchestration Pattern

**Status**: Accepted
**Date**: 2025-10-21
**Decision Makers**: Tech Lead, Architecture Team
**Related**: [ADR-001-event-first-architecture.md](./ADR-001-event-first-architecture.md), [v2-ops-architecture.md](../v2-ops-architecture.md)

---

## Context

Agency OS v2.0 requires multi-step workflows that span multiple aggregates and bounded contexts. Examples include:

1. **Contract Signing Workflow**: When a contract is signed → create project → issue invoice → notify team → update opportunity status
2. **Deliverable Approval Workflow**: When deliverable submitted → notify reviewers → wait for approval → update project progress → index in Qdrant → send completion notification
3. **Payment Processing Workflow**: When payment received → update invoice → check if fully paid → update project status → send receipt

These workflows have several challenges:

### Challenges

- **Distributed transactions** - Each step modifies different aggregates (Project, Invoice, Opportunity)
- **Partial failures** - What if step 3 fails but steps 1-2 succeeded?
- **Compensation logic** - Need to undo completed steps if workflow fails (e.g., cancel created project, void issued invoice)
- **Long-running workflows** - Some steps wait for external events (approval from client)
- **Visibility** - Need to track workflow progress for debugging and monitoring
- **Idempotency** - Must handle retries without duplicate side effects

### Why Not Simple Event Handlers?

Event handlers work well for **single-step reactions**:
- `ProposalSigned` → Create Contract (1 step)
- `InvoicePaid` → Send Receipt (1 step)

But multi-step workflows need:
- **Ordered execution** - Step 2 depends on Step 1 output
- **State tracking** - Remember what steps completed
- **Compensation** - Undo steps in reverse order on failure
- **Timeouts** - Fail if workflow takes too long

### Requirements

- **Atomicity**: Either all steps complete or all compensate
- **Fault tolerance**: Resume from failure without repeating completed steps
- **Observability**: Track workflow state for debugging
- **Testability**: Easy to test each step in isolation
- **Flexibility**: Add/remove steps without major refactoring

---

## Decision

We will implement **Orchestration-based Sagas** using a centralized `SagaStateMachine` base class. Each saga is a coordinator that explicitly invokes each step in sequence and handles compensation on failure.

### Orchestration vs Choreography

We chose **orchestration** over **choreography**:

| Aspect | Orchestration (Chosen) | Choreography (Rejected) |
|--------|----------------------|------------------------|
| **Control Flow** | Centralized in saga coordinator | Distributed across event handlers |
| **Visibility** | Single place to see workflow logic | Must trace events across services |
| **Debugging** | Easy - follow saga code | Hard - distributed tracing required |
| **Compensation** | Explicit reverse order | Implicit - each handler decides |
| **State Management** | Saga tracks state | Each service tracks own state |
| **Complexity** | Simple for 3+ steps | Simple for 2 steps, complex for 3+ |

**Verdict**: Orchestration provides better visibility and debuggability for complex workflows.

---

### Saga State Machine

```
┌─────────┐
│ STARTED │ ─────► Saga created, not yet executing
└────┬────┘
     │ execute()
     ↓
┌─────────┐
│ RUNNING │ ─────► Executing steps sequentially
└────┬────┘
     │
     ├──────► Success ──────► ┌───────────┐
     │                        │ COMPLETED │
     │                        └───────────┘
     │
     ├──────► Failure ──────► ┌─────────┐
     │                        │ FAILED  │
     │                        └────┬────┘
     │                             │ compensate()
     │                             ↓
     │                        ┌──────────────┐
     │                        │ COMPENSATING │
     │                        └──────┬───────┘
     │                               │
     │                               ├──► Success ──► ┌─────────────┐
     │                               │                │ COMPENSATED │
     │                               │                └─────────────┘
     │                               │
     │                               └──► Failure ──► ┌─────────┐
     │                                                │ FAILED  │
     │                                                └─────────┘
     │
     └──────► Timeout ──────► ┌───────────┐
                              │ TIMED_OUT │
                              └─────┬─────┘
                                    │ compensate()
                                    ↓
                              ┌──────────────┐
                              │ COMPENSATING │
                              └──────────────┘
```

**States** (libs/saga/state_machine.py):
- **STARTED**: Saga initialized, ready to execute
- **RUNNING**: Executing steps sequentially
- **COMPLETED**: All steps completed successfully
- **FAILED**: A step failed, ready to compensate
- **COMPENSATING**: Executing compensation actions in reverse order
- **COMPENSATED**: All compensations completed successfully
- **TIMED_OUT**: Saga exceeded timeout, will compensate

---

### Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    Saga Orchestration                        │
└──────────────────────────────────────────────────────────────┘

                        ┌─────────────────┐
                        │  Event Triggers │
                        │  (Kafka topic)  │
                        └────────┬────────┘
                                 │ ProposalSigned event
                                 ↓
                        ┌─────────────────┐
                        │  Saga Worker    │ ────► Consumes events
                        │  (Kafka Consumer)│      Creates saga instances
                        └────────┬────────┘
                                 │
                                 ↓
                   ┌─────────────────────────────┐
                   │  SagaStateMachine           │
                   │  (Base Class)               │
                   │                             │
                   │  - execute()                │
                   │  - _execute_step()          │
                   │  - _compensate()            │
                   │  - to_dict() / from_dict()  │
                   └──────────┬──────────────────┘
                              │ extends
                              │
                 ┌────────────┴────────────┐
                 │                         │
       ┌─────────▼─────────┐    ┌─────────▼─────────┐
       │ ContractSigning   │    │ Deliverable       │
       │ Saga              │    │ Workflow          │
       │                   │    │                   │
       │ Steps:            │    │ Steps:            │
       │ 1. create_project │    │ 1. notify_reviewers│
       │ 2. issue_invoice  │    │ 2. wait_approval  │
       │ 3. notify_team    │    │ 3. update_progress│
       │ 4. update_opp     │    │ 4. index_qdrant   │
       │                   │    │ 5. notify_complete│
       └─────────┬─────────┘    └─────────┬─────────┘
                 │                        │
                 │ publishes events       │
                 ↓                        ↓
         ┌────────────────┐      ┌────────────────┐
         │ pm.projects    │      │ pm.projects    │
         │ finance.invoices│     │ vectors.qdrant │
         │ crm.opportunities│    └────────────────┘
         └────────────────┘

                 ↓ state persistence
         ┌────────────────────┐
         │   Materialize      │
         │   saga_state table │ ────► Track saga execution
         │                    │       Resume on crash
         │   Columns:         │       Monitor progress
         │   - saga_id        │
         │   - saga_type      │
         │   - state          │
         │   - context (JSON) │
         │   - completed_steps│
         │   - current_step   │
         │   - error          │
         │   - started_at     │
         │   - completed_at   │
         └────────────────────┘
```

---

## Examples

### Example 1: ContractSigningSaga

**Triggered by**: `ProposalSigned` event on `sales.proposals` topic

**Workflow** (services/sagas/contract_signing_saga.py):

```
1. create_project
   ├─► Action: Publish ProjectStarted event → pm.projects
   └─► Compensation: Publish ProjectCanceled event

2. issue_invoice
   ├─► Action: Publish InvoiceIssued event → finance.invoices
   └─► Compensation: Publish InvoiceVoided event

3. notify_team
   ├─► Action: Send email/Slack notifications
   └─► Compensation: Send cancellation notice

4. update_opportunity
   ├─► Action: Publish OpportunityStageChanged (stage=won) → crm.opportunities
   └─► Compensation: None (status update is idempotent)
```

**Example Execution**:

```python
saga = ContractSigningSaga(
    saga_id="saga_abc123",
    contract_id="ctr_xyz789",
    proposal_id="prp_def456",
    account_id="acc_001",
    event_producer=kafka_producer,
    notification_service=notification_svc,
)

# Execute all steps
result = await saga.execute()
# Returns: {"saga_id": "saga_abc123", "state": "completed", "context": {...}}

# On failure at step 2 (issue_invoice):
# 1. State → FAILED
# 2. State → COMPENSATING
# 3. Execute: _void_invoice() (step 2 compensation)
# 4. Execute: _cancel_project() (step 1 compensation)
# 5. State → COMPENSATED
```

**Compensation Example** (failure at step 3):

```
Step 1 (create_project) ✓ completed → project_id = prj_123
Step 2 (issue_invoice) ✓ completed → invoice_id = inv_456
Step 3 (notify_team) ✗ FAILED (notification service down)

→ State: COMPENSATING

Compensate step 2: _void_invoice(ctx) → InvoiceVoided published
Compensate step 1: _cancel_project(ctx) → ProjectCanceled published

→ State: COMPENSATED
```

---

### Example 2: DeliverableWorkflow

**Triggered by**: `DeliverableSubmitted` event on `pm.deliverables` topic

**Workflow** (services/sagas/deliverable_workflow.py):

```
1. notify_reviewers
   ├─► Action: Email client that deliverable is ready for review
   └─► Compensation: Send error notification

2. wait_for_approval
   ├─► Action: Poll saga_state table for approval_data (set by DeliverableApproved event)
   └─► Compensation: None (waiting has no side effects)

3. update_project_progress
   ├─► Action: Publish ProjectProgressUpdated event → pm.projects
   └─► Compensation: Publish ProjectProgressRolledBack event

4. index_in_qdrant
   ├─► Action: Embed deliverable text → upsert to Qdrant vector DB
   └─► Compensation: Delete vector from Qdrant

5. send_completion_notification
   ├─► Action: Email stakeholders that deliverable is approved and searchable
   └─► Compensation: None
```

**Long-Running Workflow**:

```python
# Step 1: Create saga when deliverable submitted
saga = DeliverableWorkflow(
    saga_id="saga_dlv001",
    deliverable_id="dlv_789",
    project_id="prj_123",
    account_id="acc_001",
    qdrant_service=qdrant,
    embedder_service=embedder,
)

# Step 2: Execute (will block at wait_for_approval)
asyncio.create_task(saga.execute())  # Run in background

# Step 3: Save saga state to Materialize
saga_repo.save(saga.to_dict())

# ... hours later ...

# Step 4: Client approves deliverable → DeliverableApproved event published
# Event handler updates saga_state.context with approval_data

# Step 5: Saga worker polls saga_state, sees approval_data, resumes saga
saga = saga_repo.load("saga_dlv001")
await saga.resume()  # Continues from step 3 (update_project_progress)
```

---

## Implementation

### SagaStateMachine Base Class

**Location**: libs/saga/state_machine.py

**Key Methods**:

```python
class SagaStateMachine:
    def __init__(
        self,
        saga_id: str,
        saga_type: str,
        context: Dict[str, Any] | None = None,
        timeout_seconds: int | None = None,
    ):
        self.saga_id = saga_id
        self.saga_type = saga_type
        self.state = SagaState.STARTED
        self.context = context or {}
        self.steps: List[SagaStep] = []
        self.completed_steps: List[str] = []
        self.current_step: str | None = None
        self.error: str | None = None
        self.started_at = datetime.now(timezone.utc)
        self.completed_at: datetime | None = None
        self._compensation_actions: List[CompensationAction] = []

    def add_step(self, step: SagaStep) -> None:
        """Add a step to the saga workflow."""
        self.steps.append(step)

    async def execute(self) -> Dict[str, Any]:
        """Execute all steps sequentially."""
        self.state = SagaState.RUNNING
        try:
            for step in self.steps:
                await self._execute_step(step)
            self.state = SagaState.COMPLETED
            return self.to_dict()
        except Exception as e:
            self.state = SagaState.FAILED
            self.error = str(e)
            await self._compensate()
            raise

    async def _execute_step(self, step: SagaStep) -> None:
        """Execute a single step with retry logic."""
        self.current_step = step.name
        for attempt in range(step.max_retries + 1):
            try:
                result = await step.action(self.context)
                if result:
                    self.context[step.name] = result
                self.completed_steps.append(step.name)
                if step.compensation:
                    self._compensation_actions.append(
                        CompensationAction(
                            step_name=step.name,
                            action=step.compensation,
                            context=self.context.copy(),
                        )
                    )
                break  # Success, exit retry loop
            except Exception as e:
                if attempt == step.max_retries:
                    raise  # Exhausted retries
                await asyncio.sleep(min(2**attempt, 10))  # Exponential backoff

    async def _compensate(self) -> None:
        """Execute compensation actions in reverse order (LIFO)."""
        self.state = SagaState.COMPENSATING
        for compensation in reversed(self._compensation_actions):
            await compensation.action(compensation.context)
        self.state = SagaState.COMPENSATED
```

**SagaStep Definition**:

```python
@dataclass
class SagaStep:
    name: str
    action: Callable[..., Any]  # Async function to execute
    compensation: Callable[..., Any] | None  # Async function to undo
    timeout_seconds: int | None = None
    max_retries: int = 3
```

---

### State Persistence in Materialize

**Location**: mz/migrations/01_saga_state.sql

**Schema**:

```sql
CREATE TABLE saga_state (
    saga_id TEXT PRIMARY KEY,
    saga_type TEXT NOT NULL,  -- 'contract_signing', 'deliverable_workflow'
    state TEXT NOT NULL,      -- 'started', 'running', 'completed', 'failed', 'compensating', 'compensated', 'timed_out'
    context JSONB DEFAULT '{}'::jsonb,  -- Saga execution context
    completed_steps TEXT[] DEFAULT ARRAY[]::TEXT[],
    current_step TEXT,
    error TEXT,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL
);
```

**Why Materialize for state storage?**
- **Queryable**: Find all failed sagas for manual intervention
- **Real-time monitoring**: Dashboard showing running sagas
- **Crash recovery**: Saga worker can resume from persisted state
- **Auditing**: Full history of saga executions

**Example Queries**:

```sql
-- Find all running sagas (for monitoring)
SELECT saga_id, saga_type, current_step, started_at
FROM saga_state
WHERE state = 'running'
ORDER BY started_at DESC;

-- Find timed-out sagas (for alerting)
SELECT saga_id, saga_type, started_at, error
FROM saga_state
WHERE state = 'timed_out'
  AND started_at < NOW() - INTERVAL '1 hour';

-- Saga completion metrics (for dashboards)
SELECT
    saga_type,
    COUNT(*) FILTER (WHERE state = 'completed') AS completed,
    COUNT(*) FILTER (WHERE state = 'failed') AS failed,
    COUNT(*) FILTER (WHERE state = 'compensated') AS compensated,
    AVG(EXTRACT(EPOCH FROM (completed_at - started_at))) AS avg_duration_seconds
FROM saga_state
WHERE started_at >= NOW() - INTERVAL '24 hours'
GROUP BY saga_type;
```

---

### Saga Worker

**Location**: services/sagas/worker.py

**Responsibilities**:
1. Consume events from Kafka topics
2. Trigger sagas based on event type
3. Save saga state to Materialize
4. Resume long-running sagas

**Example**:

```python
class SagaWorker:
    def __init__(self, kafka_consumer, saga_repo, notification_service):
        self.kafka_consumer = kafka_consumer
        self.saga_repo = saga_repo
        self.notification_service = notification_service

    async def run(self):
        """Main worker loop."""
        async for event in self.kafka_consumer:
            await self._handle_event(event)

    async def _handle_event(self, event: EventEnvelope):
        """Route event to appropriate saga."""
        if event.type == "ProposalSigned":
            await self._start_contract_signing_saga(event)
        elif event.type == "DeliverableSubmitted":
            await self._start_deliverable_workflow(event)
        # ... other event types

    async def _start_contract_signing_saga(self, event: EventEnvelope):
        saga = ContractSigningSaga(
            saga_id=f"saga_{uuid4().hex}",
            contract_id=event.data["contract_id"],
            proposal_id=event.aggregate.id,
            account_id=event.meta.account_id,
            event_producer=self.kafka_producer,
            notification_service=self.notification_service,
        )

        # Save initial state
        await self.saga_repo.save(saga.to_dict())

        # Execute saga
        try:
            result = await saga.execute()
            await self.saga_repo.save(saga.to_dict())
        except Exception as e:
            # Saga failed and compensated
            await self.saga_repo.save(saga.to_dict())
            logger.error("saga_failed", saga_id=saga.saga_id, error=str(e))
```

---

### Compensation Logic

**Key Principles**:

1. **Reverse Order** - Compensate in LIFO order (Last In, First Out)
   - If steps are [A, B, C] and C fails, compensate [B, A]
   - Ensures dependencies are respected (B might depend on A)

2. **Idempotency** - Compensation actions must be idempotent
   - Calling `_void_invoice()` twice should not error
   - Use event versioning to prevent duplicate compensation

3. **Best Effort** - Continue compensating even if one fails
   - Log compensation failures but don't stop
   - Manual intervention may be needed for failed compensations

4. **Semantic Compensation** - Undo business intent, not technical state
   - Don't: Delete database row
   - Do: Publish `InvoiceVoided` event (preserves audit trail)

**Example Compensation**:

```python
async def _create_project(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
    """Step: Create project."""
    project_id = f"prj_{uuid4().hex}"
    # Publish ProjectStarted event
    await self.event_producer.publish("pm.projects", ProjectStarted(...))
    return {"project_id": project_id}

async def _cancel_project(self, ctx: Dict[str, Any]) -> None:
    """Compensation: Cancel the created project."""
    project_id = ctx.get("create_project", {}).get("project_id")
    if not project_id:
        return  # Nothing to compensate

    # Publish ProjectCanceled event (semantic compensation)
    await self.event_producer.publish(
        "pm.projects",
        ProjectCanceled(
            project_id=project_id,
            reason="saga_compensation",
            canceled_at=datetime.now(timezone.utc),
        ),
    )
```

---

## Consequences

### Positive

✅ **Centralized control flow** - Single place to understand workflow logic
✅ **Easy debugging** - Step-by-step execution visible in saga state
✅ **Explicit compensation** - Clear what happens on failure
✅ **Fault tolerance** - Resume from crash using persisted state
✅ **Testability** - Mock each step's action/compensation independently
✅ **Observability** - Query saga_state table for real-time monitoring
✅ **Flexibility** - Add/remove steps without touching event handlers
✅ **Timeout handling** - Fail-fast for long-running sagas

### Negative

⚠️ **Requires saga worker** - New service to deploy and monitor
⚠️ **State storage overhead** - saga_state table grows over time (requires archiving)
⚠️ **Not truly transactional** - Compensation is best-effort, not atomic
⚠️ **Complexity for simple workflows** - Overkill for single-step reactions
⚠️ **Coupling** - Saga knows about multiple domains (CRM, PM, Finance)
⚠️ **Compensation bugs** - If compensation logic has bugs, manual cleanup needed

### Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| **Saga worker crashes mid-execution** | High | Persist state after each step, resume on restart |
| **Compensation fails** | Critical | Log failures, alert on-call, manual intervention playbook |
| **Duplicate saga execution** | Medium | Use saga_id as idempotency key, check if saga exists before creating |
| **Saga timeout too short** | Medium | Per-step timeouts + total saga timeout, tune based on metrics |
| **Infinite retry loops** | High | Max retries per step (default 3), exponential backoff, dead-letter queue |
| **State table grows unbounded** | Medium | Archive completed sagas >90 days old, partition table by month |
| **Saga code bugs** | High | Comprehensive unit tests, integration tests, staging environment |

---

## Alternatives Considered

### 1. Choreography-based Sagas

**Approach**: Each service listens for events and publishes new events to trigger next step.

**Example**:
```
ProposalSigned event
  → ProjectService listens → publishes ProjectStarted
  → InvoiceService listens to ProjectStarted → publishes InvoiceIssued
  → NotificationService listens to InvoiceIssued → sends notification
```

**Pros**:
- Decoupled services (each service autonomous)
- No central coordinator (no single point of failure)
- Easy to add new reactions to existing events

**Cons**:
- Difficult to trace workflow (must correlate events across services)
- Compensation logic distributed (each service decides what to undo)
- Circular dependencies possible (A → B → C → A)
- Hard to enforce ordering (events may arrive out of order)
- Testing requires running multiple services

**Rejected**: For 3+ step workflows, choreography becomes difficult to reason about and debug.

---

### 2. Temporal/Cadence Workflow Engine

**Approach**: Use dedicated workflow engine (Temporal.io or Uber Cadence).

**Pros**:
- Battle-tested workflow engine
- Built-in retries, timeouts, versioning
- Excellent debugging tools (Temporal UI)
- Durable execution (survive crashes)

**Cons**:
- Heavy dependency (new infrastructure to operate)
- Learning curve (Temporal SDK, workflow/activity distinction)
- Vendor lock-in (Temporal Cloud) or operational burden (self-hosted)
- Overkill for our use case (10-20 sagas total)

**Rejected**: Too much complexity and operational overhead for our scale. Revisit if we need 100+ complex workflows.

---

### 3. Manual Workflows (No Saga Pattern)

**Approach**: Handle failures manually, no automatic compensation.

**Example**:
```python
try:
    project_id = create_project(contract_id)
    invoice_id = issue_invoice(project_id)
    send_notification(project_id, invoice_id)
except Exception:
    # ¯\_(ツ)_/¯ Manual cleanup required
    logger.error("Workflow failed, manual cleanup needed")
```

**Pros**:
- Simple to implement
- No saga framework needed

**Cons**:
- Partial failures leave system in inconsistent state
- Manual cleanup is slow and error-prone
- No visibility into workflow state
- Difficult to test failure scenarios

**Rejected**: Unacceptable for production system handling client contracts and invoices.

---

### 4. Database Transactions (Distributed Transaction)

**Approach**: Use distributed transactions (2PC - Two-Phase Commit) across services.

**Pros**:
- True atomicity (all-or-nothing)
- Familiar transaction semantics

**Cons**:
- Requires distributed transaction coordinator (XA transactions)
- Locks resources during transaction (reduces availability)
- Not compatible with event sourcing (events are immutable)
- Performance overhead (2PC is slow)
- Many modern databases don't support XA

**Rejected**: Incompatible with event-first architecture and poor performance at scale.

---

## Monitoring and Observability

### Key Metrics

1. **Saga Completion Rate**
   - Formula: `completed / (completed + failed + compensated)`
   - Target: >95%
   - Alert: WARNING at <90%, CRITICAL at <80%

2. **Saga Compensation Frequency**
   - Formula: `compensated / total_sagas`
   - Target: <5%
   - Alert: WARNING at >10%, CRITICAL at >20%

3. **Saga Duration** (by type)
   - Metric: p50, p95, p99 duration in seconds
   - Target: contract_signing <60s, deliverable_workflow <1 hour
   - Alert: WARNING at 2x target, CRITICAL at 5x target

4. **Timeout Frequency**
   - Formula: `timed_out / total_sagas`
   - Target: <1%
   - Alert: WARNING at >5%, CRITICAL at >10%

5. **Compensation Failures**
   - Metric: Count of failed compensations
   - Target: 0
   - Alert: CRITICAL on any occurrence (requires manual intervention)

6. **Active Sagas** (currently running)
   - Metric: Count where state='running'
   - Use case: Detect stuck sagas (running >1 hour)

### Dashboards

**Saga Health Dashboard** (Grafana):

```sql
-- Saga completion over time
SELECT
    date_trunc('hour', started_at) AS hour,
    saga_type,
    COUNT(*) FILTER (WHERE state = 'completed') AS completed,
    COUNT(*) FILTER (WHERE state = 'failed') AS failed,
    COUNT(*) FILTER (WHERE state = 'compensated') AS compensated
FROM saga_state
WHERE started_at >= NOW() - INTERVAL '24 hours'
GROUP BY hour, saga_type
ORDER BY hour DESC;

-- Saga duration histogram
SELECT
    saga_type,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (completed_at - started_at))) AS p50,
    PERCENTILE_CONT(0.95) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (completed_at - started_at))) AS p95,
    PERCENTILE_CONT(0.99) WITHIN GROUP (ORDER BY EXTRACT(EPOCH FROM (completed_at - started_at))) AS p99
FROM saga_state
WHERE completed_at IS NOT NULL
  AND started_at >= NOW() - INTERVAL '24 hours'
GROUP BY saga_type;

-- Currently stuck sagas
SELECT
    saga_id,
    saga_type,
    current_step,
    started_at,
    EXTRACT(EPOCH FROM (NOW() - started_at)) / 60 AS minutes_running
FROM saga_state
WHERE state = 'running'
  AND started_at < NOW() - INTERVAL '1 hour'
ORDER BY started_at ASC;
```

**Alerting** (Prometheus):

```yaml
- alert: SagaCompletionRateLow
  expr: |
    (
      sum(rate(saga_completed_total[5m]))
      /
      sum(rate(saga_total[5m]))
    ) < 0.9
  for: 10m
  labels:
    severity: warning
  annotations:
    summary: "Saga completion rate is {{ $value | humanizePercentage }}"

- alert: SagaCompensationHigh
  expr: rate(saga_compensated_total[5m]) > 0.1
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "High saga compensation rate: {{ $value | humanize }} compensations/sec"

- alert: SagaCompensationFailed
  expr: increase(saga_compensation_failed_total[5m]) > 0
  for: 1m
  labels:
    severity: critical
  annotations:
    summary: "Saga compensation failed - manual intervention required"

- alert: SagaStuck
  expr: |
    count(
      saga_state{state="running"}
      AND (time() - saga_started_at_seconds) > 3600
    ) > 0
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "{{ $value }} sagas stuck in running state for >1 hour"
```

---

## Testing Strategy

### Unit Tests

Test saga logic in isolation with mocked dependencies:

```python
# services/sagas/tests/test_contract_signing_saga.py
@pytest.mark.asyncio
async def test_contract_signing_success():
    # Arrange
    event_producer = MockEventProducer()
    notification_service = MockNotificationService()

    saga = ContractSigningSaga(
        saga_id="saga_test_001",
        contract_id="ctr_001",
        proposal_id="prp_001",
        account_id="acc_001",
        event_producer=event_producer,
        notification_service=notification_service,
    )

    # Act
    result = await saga.execute()

    # Assert
    assert result["state"] == "completed"
    assert len(saga.completed_steps) == 4
    assert event_producer.published_events_count == 4  # ProjectStarted, InvoiceIssued, OpportunityStageChanged
    assert notification_service.notifications_sent == 1

@pytest.mark.asyncio
async def test_contract_signing_compensation():
    # Arrange
    event_producer = MockEventProducer()
    notification_service = MockNotificationService()
    notification_service.should_fail = True  # Force failure at step 3

    saga = ContractSigningSaga(
        saga_id="saga_test_002",
        contract_id="ctr_002",
        proposal_id="prp_002",
        account_id="acc_002",
        event_producer=event_producer,
        notification_service=notification_service,
    )

    # Act
    with pytest.raises(Exception):
        await saga.execute()

    # Assert
    assert saga.state == "compensated"
    assert len(saga.completed_steps) == 2  # create_project, issue_invoice
    # Verify compensation events published
    compensation_events = event_producer.get_events_by_type(["InvoiceVoided", "ProjectCanceled"])
    assert len(compensation_events) == 2
```

### Integration Tests

Test end-to-end with real Kafka and Materialize:

```python
# services/sagas/tests/test_saga_worker.py
@pytest.mark.integration
@pytest.mark.asyncio
async def test_saga_worker_triggers_contract_signing(kafka_producer, kafka_consumer, mz_client):
    # Arrange
    worker = SagaWorker(kafka_consumer, saga_repo, notification_service)
    asyncio.create_task(worker.run())  # Start worker

    # Act
    # Publish ProposalSigned event
    await kafka_producer.send(
        topic="sales.proposals",
        value={
            "event_id": "evt_001",
            "type": "ProposalSigned",
            "aggregate": {"id": "prp_001"},
            "data": {"contract_id": "ctr_001", "account_id": "acc_001"},
        },
    )

    # Wait for saga to complete
    await asyncio.sleep(5)

    # Assert
    # Verify saga state in Materialize
    result = await mz_client.query(
        "SELECT state, completed_steps FROM saga_state WHERE saga_type = 'contract_signing' ORDER BY started_at DESC LIMIT 1"
    )
    assert result[0]["state"] == "completed"
    assert result[0]["completed_steps"] == ["create_project", "issue_invoice", "notify_team", "update_opportunity"]

    # Verify events published to Kafka
    project_events = await kafka_consumer.fetch_topic("pm.projects")
    assert any(e["type"] == "ProjectStarted" for e in project_events)

    invoice_events = await kafka_consumer.fetch_topic("finance.invoices")
    assert any(e["type"] == "InvoiceIssued" for e in invoice_events)
```

### Chaos Engineering Tests

Test saga resilience to failures:

```python
@pytest.mark.chaos
@pytest.mark.asyncio
async def test_saga_resume_after_worker_crash():
    # Start saga
    saga = ContractSigningSaga(...)
    asyncio.create_task(saga.execute())

    # Wait for step 2 to complete
    await asyncio.sleep(2)
    assert saga.current_step == "issue_invoice"

    # Simulate crash (kill worker)
    await saga_worker.stop()

    # Restart worker and resume saga
    saga_worker = SagaWorker(...)
    resumed_saga = await saga_worker.resume_saga(saga.saga_id)

    # Assert saga completes from where it left off
    result = await resumed_saga.resume()
    assert result["state"] == "completed"
```

---

## References

- [Saga Pattern](https://microservices.io/patterns/data/saga.html) - Chris Richardson
- [Orchestration vs Choreography](https://temporal.io/blog/to-choreograph-or-orchestrate-your-saga-that-is-the-question) - Temporal
- [Compensating Transactions](https://docs.microsoft.com/en-us/azure/architecture/patterns/compensating-transaction) - Microsoft
- [Long-Running Workflows](https://martinfowler.com/articles/201701-event-driven.html) - Martin Fowler
- [ADR-001: Event-First Architecture](./ADR-001-event-first-architecture.md)

---

**Last Updated**: 2025-10-21
**Next Review**: 2026-01-21 (quarterly)
**Stakeholders**: Engineering, Product, Operations
