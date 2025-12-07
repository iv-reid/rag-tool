# ADR-001: Event-First Architecture

**Status**: Accepted
**Date**: 2025-10-21
**Decision Makers**: Tech Lead, Architecture Team
**Related**: [v2-ops-architecture.md](../v2-ops-architecture.md)

---

## Context

Agency OS v2.0 requires a system architecture that can:

1. **Provide complete audit trails** for compliance (SOC2, GDPR)
2. **Enable temporal queries** ("What was the state on date X?")
3. **Support event-driven integrations** with external systems
4. **Scale read and write operations independently**
5. **Facilitate debugging and troubleshooting** with event replay
6. **Allow multiple consumers** to process the same events differently

Traditional CRUD architectures store only current state, losing historical context and making audit trails difficult to maintain.

### Requirements

- **Immutability**: Events must never be modified or deleted
- **Ordering**: Events must be processed in order per aggregate
- **Idempotency**: Event processing must be idempotent
- **Durability**: Events must survive system failures
- **Scalability**: Support high-throughput event streams

---

## Decision

We will adopt an **Event-First Architecture** where:

1. **Events are the source of truth**, not database tables
2. **All state changes are captured as immutable events**
3. **Event streams are stored in Redpanda** (Kafka-compatible)
4. **Aggregates are reconstructed from events** via event sourcing
5. **Materialized views derive state** from event streams

### Architecture Components

```
┌─────────────┐
│ Command API │ ──► Validates commands
└──────┬──────┘     Loads aggregates from events
       │            Executes business logic
       ↓            Emits new events
┌─────────────┐
│  EventStore │ ──► SQLite-backed append-only log
└──────┬──────┘     (per-aggregate storage)
       │
       ↓
┌─────────────┐
│  Redpanda   │ ──► Distributed event stream
│  (Kafka)    │     Partitioned by aggregate_id
└──────┬──────┘     Retention: 7 days + compaction
       │
       ├───► ┌──────────────┐
       │     │ Materialize  │ ──► Streaming SQL engine
       │     │ (CQRS Read)  │     Materialized views
       │     └──────────────┘     Sub-5s freshness
       │
       ├───► ┌──────────────┐
       │     │  Embedder    │ ──► Vector indexing
       │     └──────────────┘     Qdrant upserts
       │
       └───► ┌──────────────┐
             │  Sagas       │ ──► Multi-step workflows
             └──────────────┘     Compensating transactions
```

### Event Structure

All events use the **EventEnvelope** schema:

```python
class EventEnvelope(BaseModel):
    event_id: UUID
    type: str  # e.g., "account.created"
    occurred_at: datetime
    aggregate: AggregateInfo  # type, id, version
    actor: ActorInfo  # user_id, role
    data: dict  # Event-specific payload
    meta: EventMeta  # account_id, privacy, correlation_id
```

### Event Topics

Events are published to domain-specific Kafka topics:

- `crm.accounts` - Account lifecycle events
- `crm.opportunities` - Sales pipeline events
- `sales.proposals` - Proposal drafting, sharing, signing
- `sales.contracts` - Contract issuance and execution
- `pm.projects` - Project management events
- `pm.deliverables` - Deliverable submissions and approvals
- `finance.invoices` - Invoicing and payments

---

## Consequences

### Positive

✅ **Complete Audit Trail**: Every state change is recorded with timestamp, actor, and reason
✅ **Temporal Queries**: Can reconstruct state at any point in time
✅ **Event-Driven Integrations**: External systems consume events via Kafka
✅ **Debugging**: Can replay events to reproduce bugs
✅ **CQRS Optimization**: Separate read/write models for performance
✅ **Schema Evolution**: Events are versioned, can support V1 and V2 simultaneously
✅ **Scalability**: Redpanda partitioning scales horizontally

### Negative

⚠️ **Complexity**: Steeper learning curve than CRUD
⚠️ **Eventual Consistency**: Materialized views lag behind events (mitigated: <5s target)
⚠️ **Storage Overhead**: Events stored in both EventStore and Redpanda
⚠️ **Operational Burden**: Must monitor event lag, consumer health, view freshness
⚠️ **Migration Challenge**: Existing data must be migrated to event format

### Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| **Event schema breaking changes** | High | Versioned events (V1, V2), schema registry validation |
| **Kafka topic misconfiguration** | Critical | Automation scripts for topic setup, integration tests |
| **View lag >5 seconds** | Medium | Materialize indexes, alerting on lag, performance testing |
| **Event store corruption** | Critical | Backups, event validation, checksums |
| **Consumer failure/lag** | High | Dead-letter queues, retry logic, offset management |

---

## Alternatives Considered

### 1. Traditional CRUD with Audit Logs

**Approach**: Store current state in PostgreSQL, write audit logs separately.

**Pros**:
- Simpler mental model
- Familiar tooling
- Lower operational complexity

**Cons**:
- Audit logs can diverge from actual state
- No temporal queries
- Difficult to replay events
- Audit logs often incomplete

**Rejected**: Does not meet compliance requirements for complete audit trails.

---

### 2. Change Data Capture (CDC)

**Approach**: Use Debezium to capture database changes as events.

**Pros**:
- Automatic event generation
- No application code changes
- Works with existing CRUD

**Cons**:
- Events are database row changes, not business events
- Loses semantic meaning (e.g., "invoice paid" becomes "UPDATE invoices SET status='paid'")
- Difficult to version schemas
- CDC lag can be unpredictable

**Rejected**: Events lack business semantics, making integrations and debugging harder.

---

### 3. Hybrid: CRUD + Event Publishing

**Approach**: Update database, then publish event.

**Pros**:
- Easier migration path
- Familiar CRUD patterns
- Events available for integrations

**Cons**:
- Dual-write problem (database and Kafka can diverge)
- Events not source of truth
- Audit trail can be incomplete if event publish fails
- Requires distributed transactions or eventual consistency

**Rejected**: Dual-write problem introduces consistency risks.

---

## Implementation Notes

### EventStore Implementation

- **Technology**: SQLite per aggregate (services/api_command/infra/event_store.py)
- **Schema**: `events` table with `event_id`, `aggregate_id`, `aggregate_type`, `version`, `data`, `occurred_at`
- **Concurrency**: Optimistic locking via version checks
- **Durability**: WAL mode, synchronous commits

### Redpanda Configuration

- **Partitioning**: By `aggregate_id` to ensure ordering
- **Retention**: 7 days (configurable) + log compaction for snapshots
- **Replication Factor**: 3 (production), 1 (dev/test)
- **Compression**: Snappy

### Aggregate Reconstruction

Aggregates implement `from_history(events: List[EventEnvelope])`:

```python
class OpportunityAggregate(AggregateRoot):
    @classmethod
    def from_history(cls, events: List[EventEnvelope]) -> "OpportunityAggregate":
        """Reconstruct aggregate from event history."""
        aggregate = cls()
        for event in events:
            aggregate._apply(event)
        aggregate.mark_events_committed()
        return aggregate
```

### Event Versioning Strategy

1. **Additive Changes**: Add new fields with defaults (V1 → V1.1)
2. **Breaking Changes**: Create new event type (V1 → V2)
3. **Upcasters**: Transform old events to new format on read
4. **Deprecation**: Maintain V1 support for 6 months minimum

---

## Monitoring and Observability

### Key Metrics

- **Event publish rate** (events/second by topic)
- **Consumer lag** (messages behind per consumer group)
- **View freshness** (time since last event processed)
- **Event store write latency** (p50/p95/p99)
- **Aggregate load time** (reconstruction latency)

### Alerting Thresholds

- Consumer lag >1000 messages → WARNING
- Consumer lag >10000 messages → CRITICAL
- View freshness >10 seconds → WARNING
- Event store write p99 >1 second → WARNING

### Dashboards

- **Event Bus Throughput** (Grafana): Events/sec by topic, partition distribution
- **Consumer Health** (Grafana): Lag, offset progression, error rates
- **View Freshness** (Grafana): Lag by view, query latency

---

## Testing Strategy

### Unit Tests

- Event schema validation
- Aggregate reconstruction from events
- Event versioning and upcasting

### Integration Tests

- Command → EventStore → Kafka → Materialize
- Event ordering guarantees
- Concurrent modification conflicts

### E2E Tests

- Complete business workflows (account → opportunity → proposal → contract)
- Event replay and temporal queries
- View consistency after event processing

---

## References

- [Event Sourcing Pattern](https://martinfowler.com/eaaDev/EventSourcing.html) - Martin Fowler
- [CQRS Journey](https://docs.microsoft.com/en-us/previous-versions/msp-n-p/jj554200(v=pandp.10)) - Microsoft Patterns & Practices
- [Materialize Documentation](https://materialize.com/docs/)
- [Kafka Event Sourcing](https://www.confluent.io/blog/event-sourcing-cqrs-stream-processing-apache-kafka-whats-connection/)
- [v2-ops-architecture.md](../v2-ops-architecture.md) - Agency OS Architecture

---

**Last Updated**: 2025-10-21
**Next Review**: 2026-01-21 (quarterly)
**Stakeholders**: Engineering, Product, Compliance
