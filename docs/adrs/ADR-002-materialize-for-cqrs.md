# ADR-002: Materialize for CQRS Read Models

**Status**: Accepted
**Date**: 2025-10-21
**Decision Makers**: Tech Lead, Architecture Team
**Related**: [ADR-001-event-first-architecture.md](./ADR-001-event-first-architecture.md), [v2-ops-architecture.md](../v2-ops-architecture.md)

---

## Context

Agency OS v2.0 implements CQRS (Command Query Responsibility Segregation) to separate write operations (commands that generate events) from read operations (queries for dashboards and reports). While the event-first architecture provides excellent write scalability and audit trails, we need a solution for:

1. **Real-time materialized views** - Dashboard queries require pre-aggregated data, not raw event streams
2. **Complex analytical queries** - Business intelligence requires joins across multiple event streams
3. **Sub-5 second freshness** - Users expect near real-time data updates in the UI
4. **SQL familiarity** - Business analysts and support teams need SQL access for ad-hoc queries
5. **Automatic incremental updates** - Views must update automatically as new events arrive
6. **Multi-stream joins** - Combine data from CRM, Sales, PM, and Finance event streams

### Current Challenges

- **Event streams are append-only logs** - Not optimized for queries like "show me all overdue invoices"
- **Ad-hoc queries on Kafka are impractical** - Require consumer code for each query
- **PostgreSQL with triggers doesn't scale** - Triggers add latency to write path, full table scans are slow
- **Manual view maintenance is error-prone** - Forgetting to update a view causes stale data

### Requirements

- **Freshness**: Views must reflect events within 5 seconds
- **Consistency**: Views must be internally consistent (no partial updates visible)
- **Performance**: Dashboard queries (p95) must complete under 200ms
- **SQL Compatibility**: Standard SQL syntax for ease of use
- **Incrementality**: Process only new events, not full re-scans
- **Fault Tolerance**: Recover from crashes without data loss

---

## Decision

We will use **Materialize** as our streaming SQL database to power CQRS read models. Materialize continuously incrementally maintains materialized views over Kafka event streams.

### Architecture

```
┌─────────────────┐
│  Command API    │ ──► Emits events to Kafka
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│    Redpanda     │ ──► Event streams (source of truth)
│    (Kafka)      │     Topics: crm.accounts, sales.proposals,
└────────┬────────┘             pm.projects, finance.invoices
         │
         │ (Kafka Consumer)
         ↓
┌─────────────────┐
│   Materialize   │ ──► Streaming SQL engine
│                 │     - Kafka sources ingest events
│  ┌───────────┐  │     - Materialized views (MVs) maintain state
│  │ mv_pipeline│  │     - Incremental updates (dataflow graph)
│  │ mv_project │  │     - Standard SQL queries
│  │  _health   │  │
│  │ mv_ar_aging│  │
│  │ mv_client  │  │
│  │  _portal   │  │
│  └───────────┘  │
└────────┬────────┘
         │
         ↓
┌─────────────────┐
│   Query API     │ ──► Fast reads from materialized views
│  (Read Models)  │     Standard SQL SELECT queries
└─────────────────┘     Sub-200ms latency
```

### Key Materialized Views

1. **mv_pipeline** (mz/views/01_pipeline_view.sql)
   - Real-time sales pipeline with opportunity stages
   - Joins: opportunities, accounts, proposals, contracts
   - Metrics: weighted amount, days in stage, pipeline status
   - Use case: Sales dashboard, forecast reports

2. **mv_project_health** (mz/views/02_project_health_view.sql)
   - Project health dashboard with deliverable tracking
   - Joins: projects, deliverables, approvals
   - Metrics: completion %, days active/remaining, health status (Red/Yellow/Green)
   - Use case: PM dashboard, resource allocation

3. **mv_ar_aging** (mz/views/03_ar_aging_view.sql)
   - Accounts receivable aging report
   - Joins: invoices, payments
   - Metrics: aging buckets (Current, 1-30, 31-60, 61-90, 90+ days), risk levels
   - Use case: Finance dashboard, collections prioritization

4. **mv_client_portal** (mz/views/04_client_portal_view.sql)
   - Client-facing data (filtered for account_id)
   - Joins: projects, deliverables, invoices
   - Use case: Client self-service portal

### CQRS Pattern Implementation

```
┌──────────────────────────────────────────────────────────┐
│                    CQRS Separation                       │
├──────────────────────┬───────────────────────────────────┤
│   WRITE SIDE         │        READ SIDE                  │
│   (Commands)         │        (Queries)                  │
├──────────────────────┼───────────────────────────────────┤
│                      │                                   │
│  Command Handler     │      Query Service                │
│       ↓              │           ↓                       │
│  Aggregate (load     │      SELECT * FROM                │
│   from EventStore)   │        mv_pipeline                │
│       ↓              │        WHERE ...                  │
│  Business Logic      │                                   │
│       ↓              │      (Materialize handles         │
│  Emit Events         │       incremental updates)        │
│       ↓              │                                   │
│  EventStore (append) │                                   │
│       ↓              │                                   │
│  Publish to Kafka    │                                   │
│       ↓              │           ↑                       │
│       └──────────────┼───────────┘                       │
│         (async)      │      Real-time ingestion          │
│                      │                                   │
└──────────────────────┴───────────────────────────────────┘
```

**Key Characteristics**:
- **Write model** optimizes for command validation and event generation
- **Read model** optimizes for query performance
- **Eventual consistency**: Small lag (target <5s) between write and read
- **Independent scaling**: Add read replicas without affecting write throughput

---

## Consequences

### Positive

✅ **Sub-5 second freshness** - Events appear in views within seconds, not minutes/hours
✅ **SQL familiarity** - Standard SQL queries, no learning curve for analysts
✅ **Incremental computation** - Only processes new events, not full table scans
✅ **Complex joins made simple** - Multi-stream joins using standard SQL JOIN syntax
✅ **Consistent snapshots** - Queries see consistent view across all sources
✅ **Automatic updates** - No manual trigger/stored procedure maintenance
✅ **Ad-hoc queries** - Business users can write custom SQL without engineering help
✅ **Dashboard performance** - Pre-aggregated views eliminate slow group-by queries

### Negative

⚠️ **Operational complexity** - New component to monitor and maintain
⚠️ **Eventual consistency** - UI shows slightly stale data (mitigated: <5s target)
⚠️ **Memory requirements** - Materialized views held in memory (plan for RAM)
⚠️ **Cost** - Commercial product (Materialize Cloud) or self-hosting overhead
⚠️ **View definition complexity** - Complex SQL can be hard to debug
⚠️ **Schema evolution** - Changing event schemas requires view updates

### Risks and Mitigations

| Risk | Impact | Mitigation |
|------|--------|------------|
| **View lag exceeds 5 seconds** | Medium | Index optimization, dedicated CPU/RAM, alerting on lag metrics |
| **Memory exhaustion** | High | Memory limits per view, monitoring, horizontal scaling with replicas |
| **Kafka source misconfiguration** | Critical | Automated setup scripts (mz/sources/\*.sql), integration tests |
| **View SQL bugs** | Medium | Comprehensive test fixtures (mz/test_fixtures.sql), staging environment |
| **Breaking event schema changes** | High | Schema registry validation, versioned views (mv_pipeline_v1, v2) |
| **Query latency spikes** | Medium | View indexes (CREATE INDEX), query caching, performance testing |
| **Materialize service failure** | Critical | Multi-replica deployment, health checks, fallback to event store |

---

## Alternatives Considered

### 1. PostgreSQL with Triggers

**Approach**: Write events to Kafka and PostgreSQL, use triggers to maintain aggregated tables.

**Pros**:
- Familiar technology
- ACID transactions
- No eventual consistency

**Cons**:
- Triggers slow down write path (adds latency to commands)
- Full table scans for aggregations (slow for large datasets)
- Manual trigger maintenance (easy to miss edge cases)
- Doesn't scale horizontally
- No incremental computation

**Rejected**: Triggers add unacceptable latency to the critical write path, and manual maintenance is error-prone.

---

### 2. DynamoDB Streams + Lambda

**Approach**: Store aggregates in DynamoDB, use DynamoDB Streams + Lambda to update read tables.

**Pros**:
- Fully managed AWS service
- Auto-scaling
- Event-driven updates

**Cons**:
- Lambda cold starts add latency spikes
- Limited to simple aggregations (no complex joins)
- DynamoDB query limitations (no full SQL)
- High cost for frequent updates
- Difficult to debug Lambda functions

**Rejected**: Lambda latency unpredictability and lack of SQL make it unsuitable for complex dashboards.

---

### 3. Custom View Builder Service

**Approach**: Write a custom service that consumes Kafka events and updates read tables.

**Pros**:
- Full control over logic
- Can use any database (PostgreSQL, MySQL, etc.)
- Customizable performance tuning

**Cons**:
- Significant development effort (months)
- Must handle exactly-once processing, checkpointing, failure recovery
- Manual optimization for each view
- Operational burden (monitoring, scaling, debugging)
- Reinventing the wheel

**Rejected**: Building a streaming SQL engine is a multi-year project. Materialize is battle-tested and handles complex edge cases.

---

### 4. ksqlDB (Kafka Streams SQL)

**Approach**: Use Confluent's ksqlDB for streaming SQL over Kafka.

**Pros**:
- Native Kafka integration
- Streaming SQL syntax
- Push and pull queries

**Cons**:
- Limited SQL feature set (no window functions, CTEs limited)
- Push queries require persistent connections (not HTTP REST friendly)
- Less mature than Materialize for complex joins
- Tied to Confluent ecosystem

**Rejected**: ksqlDB's SQL limitations and push query model don't fit our REST API architecture.

---

## Implementation Notes

### Kafka Source Configuration

Materialize connects to Redpanda (Kafka-compatible) to ingest event streams:

```sql
-- mz/sources/01_kafka_connection.sql
CREATE CONNECTION kafka_connection TO KAFKA (
    BROKER 'redpanda:9092',
    SECURITY PROTOCOL PLAINTEXT
);

-- mz/sources/02_crm_sources.sql
CREATE SOURCE src_crm_accounts
FROM KAFKA CONNECTION kafka_connection (
    TOPIC 'crm.accounts'
)
FORMAT JSON;
```

**Key points**:
- One Kafka connection shared across all sources
- Sources created per Kafka topic (crm.accounts, sales.proposals, etc.)
- JSON format with schema inference
- Partitioning by aggregate_id ensures ordering

### Materialized View Definitions

Views use standard SQL with CTEs (Common Table Expressions) for readability:

```sql
-- mz/views/01_pipeline_view.sql
CREATE MATERIALIZED VIEW mv_pipeline AS
WITH latest_stages AS (
    SELECT DISTINCT ON (opportunity_id)
        opportunity_id,
        new_stage AS current_stage,
        changed_at AS stage_changed_at
    FROM v_opportunity_stage_changes
    ORDER BY opportunity_id, changed_at DESC
)
SELECT
    o.opportunity_id,
    o.account_id,
    a.name AS account_name,
    o.amount,
    COALESCE(ls.current_stage, o.stage) AS stage,
    CAST(o.amount * o.probability / 100.0 AS NUMERIC(10,2)) AS weighted_amount
FROM v_opportunities_created o
LEFT JOIN v_accounts_created a ON o.account_id = a.account_id
LEFT JOIN latest_stages ls ON o.opportunity_id = ls.opportunity_id;
```

**Best practices**:
- Use CTEs to break complex logic into readable chunks
- `DISTINCT ON` for "latest state" queries (deduplication)
- `COALESCE` for handling null defaults
- Explicit type casting for precision (NUMERIC for money)

### Indexing Strategy

Indexes optimize query performance:

```sql
-- mz/views/01_pipeline_view.sql
CREATE INDEX idx_pipeline_account ON mv_pipeline(account_id);
CREATE INDEX idx_pipeline_stage ON mv_pipeline(stage);
CREATE INDEX idx_pipeline_status ON mv_pipeline(pipeline_status);
CREATE INDEX idx_pipeline_created ON mv_pipeline(created_at DESC);
```

**Index guidelines**:
- Index foreign keys (account_id, project_id) for joins
- Index filter columns (status, stage) for WHERE clauses
- Index sort columns (created_at DESC) for ORDER BY
- Avoid over-indexing (each index consumes memory)

### Base Views (Event Extractors)

Before creating materialized views, define base views to extract typed events:

```sql
-- Example: Extract AccountCreated events
CREATE VIEW v_accounts_created AS
SELECT
    (data->>'account_id')::text AS account_id,
    (data->>'name')::text AS name,
    (data->>'industry')::text AS industry,
    (occurred_at)::timestamptz AS created_at
FROM src_crm_accounts
WHERE type = 'AccountCreated';
```

**Pattern**:
1. Filter by event type (WHERE type = 'AccountCreated')
2. Extract fields from JSON (data->>'field_name')
3. Cast to proper types (::text, ::numeric, ::timestamptz)
4. Create non-materialized view (fast, no storage)

### View Freshness Calculation

Track how fresh each view is:

```sql
-- mz/views/05_aggregate_latest_state.sql
SELECT
    view_name,
    last_event_timestamp,
    NOW() - last_event_timestamp AS lag
FROM mz_internal.mz_materialized_view_refreshes
ORDER BY lag DESC;
```

**Monitoring**:
- Alert if lag > 10 seconds (WARNING)
- Alert if lag > 30 seconds (CRITICAL)
- Dashboard showing lag trend over time

---

## Monitoring and Observability

### Key Metrics

1. **View Lag** - Time between event occurrence and view update
   - Source: `mz_internal.mz_materialized_view_refreshes`
   - Target: p95 < 5 seconds
   - Alert: WARNING at 10s, CRITICAL at 30s

2. **Query Latency** - Time to execute SELECT queries
   - Source: Application logs (measure query time)
   - Target: p95 < 200ms
   - Alert: WARNING at 500ms, CRITICAL at 1s

3. **Memory Usage** - RAM consumption per view
   - Source: `mz_internal.mz_storage_usage`
   - Target: < 80% of allocated memory
   - Alert: WARNING at 80%, CRITICAL at 90%

4. **Kafka Consumer Lag** - Events waiting to be processed
   - Source: `mz_internal.mz_kafka_consumer_partitions`
   - Target: < 100 messages
   - Alert: WARNING at 1000, CRITICAL at 10000

5. **Query Rate** - Queries per second per view
   - Source: Application metrics
   - Use case: Capacity planning, caching decisions

### Alerting Thresholds

```yaml
# Prometheus alerting rules
- alert: MaterializeViewLagHigh
  expr: materialize_view_lag_seconds > 10
  for: 2m
  labels:
    severity: warning
  annotations:
    summary: "Materialize view {{ $labels.view_name }} lag is {{ $value }}s"

- alert: MaterializeViewLagCritical
  expr: materialize_view_lag_seconds > 30
  for: 1m
  labels:
    severity: critical
  annotations:
    summary: "Materialize view {{ $labels.view_name }} lag is {{ $value }}s"

- alert: MaterializeMemoryHigh
  expr: materialize_memory_usage_percent > 80
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Materialize memory usage is {{ $value }}%"
```

### Dashboards

**View Health Dashboard** (Grafana):
- View lag by view (time series)
- Memory usage by view (pie chart)
- Query latency histogram (p50/p95/p99)
- Kafka consumer lag (time series)

**Query Performance Dashboard** (Grafana):
- Top 10 slowest queries (table)
- Query rate by view (time series)
- Cache hit rate (if caching implemented)

**Event Ingestion Dashboard** (Grafana):
- Events ingested per second by source
- Kafka consumer offset progression
- Error rate by source

---

## Testing Strategy

### Unit Tests

Test view SQL logic in isolation:

```sql
-- mz/test_fixtures.sql
-- Insert test events
INSERT INTO src_crm_accounts (event_id, type, data, occurred_at)
VALUES (
    'evt_001',
    'AccountCreated',
    '{"account_id": "acc_001", "name": "Acme Corp", "industry": "Manufacturing"}',
    '2025-10-21T10:00:00Z'
);

-- Verify view output
SELECT * FROM mv_pipeline WHERE account_id = 'acc_001';
-- Expected: 1 row with account_name = 'Acme Corp'
```

**Test cases**:
- Event ordering (latest state wins)
- Null handling (COALESCE defaults)
- Joins across streams (account + opportunity + proposal)
- Aggregations (SUM, COUNT, AVG)
- Filters (WHERE clauses)

### Integration Tests

Test end-to-end flow: Kafka → Materialize → Query

```python
# tests/integration/test_materialized_views.py
async def test_pipeline_view_freshness():
    # Publish AccountCreated event to Kafka
    await kafka_producer.send(
        topic="crm.accounts",
        value={"type": "AccountCreated", "data": {...}}
    )

    # Wait for view to update (max 10 seconds)
    await asyncio.sleep(2)

    # Query materialized view
    result = await mz_client.query("SELECT * FROM mv_pipeline WHERE account_id = 'acc_001'")

    assert len(result) == 1
    assert result[0]["account_name"] == "Acme Corp"
```

**Test cases**:
- Freshness: Events appear in views within 5 seconds
- Consistency: Views show consistent snapshots
- Idempotency: Duplicate events don't create duplicate rows
- Error handling: Malformed JSON events logged but don't crash views

### Performance Tests

Load testing with production-like data volumes:

```python
# tests/performance/test_view_latency.py
async def test_pipeline_query_latency():
    # Insert 100k opportunities
    await load_test_data(opportunities=100_000)

    # Measure query latency
    start = time.time()
    result = await mz_client.query("SELECT * FROM mv_pipeline WHERE stage = 'Proposal'")
    latency_ms = (time.time() - start) * 1000

    assert latency_ms < 200  # p95 target
```

**Test scenarios**:
- 1M+ events in Kafka topics
- 10,000+ concurrent queries
- Complex joins across 4+ event streams
- Aggregations over large datasets

---

## Migration Path

### Phase 1: Parallel Run (Weeks 1-2)

1. Deploy Materialize alongside existing system
2. Create Kafka sources for all topics
3. Create materialized views (hidden from users)
4. Monitor view lag and memory usage
5. Compare view output with existing queries (validation)

### Phase 2: Gradual Cutover (Weeks 3-4)

1. Migrate dashboard endpoints to read from Materialize (behind feature flag)
2. A/B test: 10% traffic → 50% → 100%
3. Monitor query latency and error rates
4. Rollback if issues detected

### Phase 3: Full Migration (Week 5+)

1. All queries use Materialize
2. Decommission old read tables (if applicable)
3. Optimize views based on production metrics
4. Train team on SQL query patterns

---

## References

- [Materialize Documentation](https://materialize.com/docs/)
- [CQRS Pattern](https://martinfowler.com/bliki/CQRS.html) - Martin Fowler
- [Streaming SQL with Materialize](https://materialize.com/blog/sql-stream-processing/)
- [Kafka + Materialize Integration](https://materialize.com/docs/integrations/kafka/)
- [ADR-001: Event-First Architecture](./ADR-001-event-first-architecture.md)

---

**Last Updated**: 2025-10-21
**Next Review**: 2026-01-21 (quarterly)
**Stakeholders**: Engineering, Product, Data Analytics
