# Detailed Technical Gaps - User + Claude Analysis

**Date**: October 20, 2025
**Combined Analysis**: User's domain expertise + Claude's implementation review
**Status**: Consolidated technical debt inventory

---

## Phase 0: Foundation - ✅ STRONG

### ✅ Confirmed Strengths
- Pre-commit hooks configured
- Modern Python packaging (pyproject.toml)
- Docker Compose infrastructure
- Comprehensive documentation
- Structured logging
- Observability stack (Prometheus, Grafana, Loki)

### ⚠️ No Major Gaps
Foundation is solid - proceed to higher layers.

---

## Phase 1: Domain Core - 🟡 GOOD, Needs Hardening

### ✅ Completed (This Session)
- Value objects (Money, Email, PhoneNumber, etc.)
- Event-sourced repository pattern
- 5 aggregates with business rules
- Command handlers refactored to use aggregates
- Authorization service (RBAC + ABAC)
- Domain unit tests in progress

### ❌ Critical Gaps (User-Identified)

#### ✅ 1. EventStore Durable Read Path (Resolved Oct 21, 2025)
**Outcome**: Aggregates now persist to a SQLite-backed event log before Kafka publish, enabling restart-safe reconstruction.

**Implementation Highlights**:
- Added durable persistence in `services/api_command/infra/event_store.py` (SQLite + WAL, thread-safe writes)
- Wired FastAPI lifespan to close the store cleanly (`services/api_command/main.py`)
- Added regression tests covering restart scenarios (`services/api_command/infra/tests/test_event_store.py`)

**Follow-up**:
- Configure `EVENT_STORE_DB_PATH` per environment for persistent volumes
- Monitor file growth; consider snapshotting/compaction once Kafka-based replay is implemented

---

#### 2. Legacy Tests Bypass Domain Layer (P0 - BREAKING)
**Issue**: Integration/contract tests expect old behavior

**Affected Tests**:
```
tests/api/test_rag_app.py
tests/e2e/test_rag_pipeline.py
# ... others that directly call old APIs
```

**Problem**: Tests will fail after domain refactor or pass while bypassing aggregates

**Solution**:
1. Update API tests to hit new v2 endpoints
2. Assert on event store contents (events published)
3. Verify aggregate state transitions
4. Test authorization enforcement

**Pattern**:
```python
# OLD - bypasses aggregates
async def test_create_opportunity_old():
    response = await client.post("/opportunities", json={...})
    assert response.status_code == 201

# NEW - verifies domain layer
async def test_create_opportunity_new():
    # 1. Call API
    response = await client.post("/v2/opportunities", json={...})

    # 2. Verify response
    assert response.status_code == 201
    opportunity_id = response.json()["opportunity_id"]

    # 3. Verify event published
    events = await event_store.load_events(opportunity_id)
    assert len(events) == 1
    assert events[0]["type"] == "OpportunityCreated"

    # 4. Verify aggregate state
    repo = OpportunityRepository(event_store)
    opportunity = await repo.get(opportunity_id)
    assert opportunity.stage == "Prospecting"
```

**Effort**: 2-3 days (update all existing tests)
**Risk**: High - tests may be passing while code is broken

---

#### ✅ 3. Authorization Placeholders (Resolved Oct 21, 2025)
**Outcome**: JWT helper module added (`libs/auth/jwt.py`) and `get_actor()` now enforces Bearer tokens, extracting role/account/client claims. Unit tests cover valid, missing, and refresh-token scenarios.

**Next Enhancements**:
- Extend authorization policies with ownership checks using aggregate lookups (tracked under aggregate completeness work)
- Replace shared in-memory revocation list with Redis in production deployment

---

#### 4. Incomplete Aggregate Implementations (P1 - FEATURES)
**Missing Business Logic**:

**Account Aggregate**:
- ⬜ Update account details (not just contact)
- ⬜ Archive/deactivate account
- ⬜ Transfer ownership

**Opportunity Aggregate**:
- ⬜ Recalculate probability based on stage
- ⬜ Update estimated value
- ⬜ Add/remove stakeholders

**Deliverable (in Project) Aggregate**:
- ⬜ Reject deliverable (with feedback)
- ⬜ Resubmit after rejection
- ⬜ Request changes
- ⬜ Deliverable versioning

**Proposal Aggregate**:
- ⬜ Update draft (before sharing)
- ⬜ Expire proposal
- ⬜ Clone proposal

**Invoice Aggregate**:
- ⬜ Void invoice
- ⬜ Partial refund
- ⬜ Apply discount

**Effort**: 3-5 days (implement missing operations)
**Risk**: Low - can add incrementally

---

## Phase 2: CQRS & Read Models - 🟡 INFRASTRUCTURE READY, INTEGRATION NEEDED

### ✅ Completed
- Materialize sources configured (01-05)
- Materialize views defined (01-04)
- Init script exists

### ❌ Critical Gaps (User-Identified)

#### 1. Domain Events Not Wired to Materialize (P0 - BLOCKING)
**Issue**: New aggregate events don't match Materialize schema

**Problem**: After domain refactor, event shape changed:
- Old: Flat event with account_id at top level
- New: EventEnvelope with nested `data`, `meta`, `actor`, `aggregate`

**Example**:
```json
// OLD event shape
{
  "event_id": "...",
  "type": "OpportunityCreated",
  "account_id": "...",
  "name": "Big Deal"
}

// NEW event shape (from aggregates)
{
  "event_id": "...",
  "type": "OpportunityCreated",
  "occurred_at": "...",
  "aggregate": {"type": "Opportunity", "id": "...", "version": 1},
  "actor": {"user_id": "...", "role": "sales"},
  "data": {
    "opportunity_id": "...",
    "account_id": "...",
    "name": "Big Deal"
  },
  "meta": {
    "account_id": "...",
    "privacy": "internal",
    "correlation_id": "..."
  }
}
```

**Materialize Sources Need Update**:
```sql
-- OLD (mz/sources/02_crm_sources.sql)
CREATE SOURCE opportunities_source
FROM KAFKA CONNECTION kafka_connection (TOPIC 'crm.opportunities')
FORMAT JSON;

CREATE VIEW opportunities AS
SELECT
    (data->>'opportunity_id')::uuid as opportunity_id,
    data->>'account_id' as account_id,  -- WRONG PATH!
    data->>'name' as name
FROM opportunities_source;
```

**Fixed Version**:
```sql
CREATE VIEW opportunities AS
SELECT
    (data->'aggregate'->>'id')::uuid as opportunity_id,
    (data->'data'->>'account_id')::uuid as account_id,  -- CORRECT PATH
    data->'data'->>'name' as name,
    (data->'data'->>'stage') as stage,
    (data->'data'->>'amount')::decimal as amount,
    (data->>'occurred_at')::timestamp as created_at,
    (data->'actor'->>'user_id')::uuid as created_by,
    (data->'meta'->>'correlation_id')::uuid as correlation_id
FROM opportunities_source;
```

**Action Required**:
1. Review ALL Materialize source files (02-05)
2. Update JSON path extractors to match EventEnvelope structure
3. Test with actual events from aggregates
4. Update init script if schema changes

**Files to Update**:
- `mz/sources/02_crm_sources.sql` - Accounts, Opportunities
- `mz/sources/03_sales_sources.sql` - Proposals
- `mz/sources/04_pm_sources.sql` - Projects, Deliverables
- `mz/sources/05_finance_sources.sql` - Invoices, Payments

**Effort**: 1-2 days
**Risk**: High - read models will be empty/incorrect

---

#### 2. No Integration Tests for Materialize Views (P0 - VERIFICATION)
**Issue**: No smoke tests verify event → view flow

**Missing Test**:
```python
# tests/integration/test_materialize_views.py

async def test_opportunity_created_appears_in_view():
    # 1. Create opportunity via API
    response = await client.post("/v2/opportunities", json={
        "account_id": str(uuid.uuid4()),
        "name": "Test Opportunity",
        "amount": 100000,
        "stage": "Prospecting",
        "probability": 10,
    })
    opportunity_id = response.json()["opportunity_id"]

    # 2. Wait for event to propagate
    await asyncio.sleep(2)

    # 3. Query Materialize view
    async with materialize_connection() as conn:
        result = await conn.fetchrow(
            "SELECT * FROM opportunities WHERE opportunity_id = $1",
            uuid.UUID(opportunity_id)
        )

    # 4. Assert view populated correctly
    assert result is not None
    assert result["name"] == "Test Opportunity"
    assert result["stage"] == "Prospecting"
    assert result["amount"] == 100000
```

**Also Test**:
- Pipeline view aggregations
- Project health view joins
- AR aging calculations
- Client portal ACL filtering

**Effort**: 2-3 days (one test per view)
**Risk**: High - views may be broken without knowing

---

#### 3. ACL Columns in Views (P1 - SECURITY)
**Issue**: Materialize sources must populate client_id/project_id from event metadata

**Current View Queries**:
```sql
-- mz/views/04_client_portal_view.sql
SELECT
    p.project_id,
    p.client_id,  -- WHERE DOES THIS COME FROM?
    ...
```

**Problem**: Event meta has client_id, but is it extracted into source?

**Verify**:
```sql
-- Check if client_id is in the source
SELECT
    data->'meta'->>'client_id' as client_id
FROM projects_source
LIMIT 1;
```

**If NULL**:
- Update source creation to extract client_id
- Update all views that filter by client_id

**Files to Check**:
- `mz/views/02_project_health_view.sql`
- `mz/views/04_client_portal_view.sql`

**Effort**: 1 day (verification + fixes)
**Risk**: Medium - ACL bypass if missing

---

## Phase 3: RAG & Knowledge - 🟡 FUNCTIONAL, NEEDS DURABILITY

### ✅ Completed
- Enhanced embedder with client/project scoping
- RAG API with streaming/draft endpoints
- API tests exist

### ❌ Critical Gaps (User-Identified)

#### 1. Embedder Storage Not Durable (P0 - DATA LOSS)
**Issue**: Embedder stores events in stubbed Qdrant via synchronous producer

**Current Flow**:
```
Event → Embedder → Synchronous Store → Qdrant (in-memory?)
```

**Problems**:
1. If embedder crashes, events are lost
2. No Kafka offset management
3. Can't replay/reprocess events
4. Qdrant might be in-memory (check config)

**Should Be**:
```
Event → Kafka → Embedder Consumer (with offset management) → Qdrant (persistent)
```

**Check Qdrant Config**:
```bash
# Is Qdrant using in-memory or disk storage?
grep -n "storage" docker-compose.yml
# Should see volume mount for Qdrant data
```

**Fix**:
1. Embedder should be proper Kafka consumer (like saga worker)
2. Commit offsets only after successful Qdrant write
3. Qdrant must use persistent volume

**Effort**: 1-2 days
**Risk**: High - embeddings could be lost

---

#### 2. RAG Service Uses In-Memory Repos (P1 - TESTING GAP)
**Issue**: Integration coverage against live Materialize/Qdrant missing

**Current Tests**:
```python
# rag/tests/unit/test_rag_orchestrator.py
# Uses mocked repositories - doesn't test real DB
```

**Need**:
```python
# rag/tests/integration/test_rag_with_materialize.py

async def test_rag_query_with_real_acl():
    # 1. Insert test data into Materialize
    async with materialize_conn() as conn:
        await conn.execute("""
            INSERT INTO projects (project_id, client_id, name)
            VALUES ($1, $2, 'Test Project')
        """, project_id, client_id)

    # 2. Query RAG with ACL enforcement
    response = await rag_client.query(
        query="test project details",
        actor={"user_id": client_id, "role": "client"}
    )

    # 3. Verify only authorized projects returned
    assert all(r["project_id"] == project_id for r in response["results"])
```

**Also Need**:
- Integration test with real Qdrant
- Test vector search accuracy
- Test ACL filtering in vector results

**Effort**: 2-3 days
**Risk**: Medium - ACL might be bypassable

---

#### 3. Proposal/Status Drafting (P2 - FEATURE)
**Issue**: Incomplete feature mentioned

**Context**: User mentioned "Proposal/status drafting" - unclear what's missing

**Possibilities**:
1. Draft proposals not fully implemented?
2. Status updates for proposals?
3. Auto-save drafts?

**Action**: Clarify with user what's needed here

**Effort**: TBD
**Risk**: Low - seems like enhancement

---

## Consolidated Priority List

### 🔴 P0 - BLOCKING PRODUCTION (2-3 weeks)

| # | Gap | Phase | Effort | Risk |
|---|-----|-------|--------|------|
| 1 | EventStore durable read path | 1 | 1-2 days | High |
| 2 | Update legacy tests for new domain layer | 1 | 2-3 days | High |
| 3 | Wire aggregate events to Materialize | 2 | 1-2 days | High |
| 4 | Materialize view integration tests | 2 | 2-3 days | High |
| 5 | Embedder durable storage + offset management | 3 | 1-2 days | High |
| 6 | Complete authorization (3 files) | 1 | 30-45 min | Medium |
| 7 | Wire event store to sagas | 2 (from earlier) | 2-3 hours | High |
| 8 | Deploy saga worker | 2 (from earlier) | 1-2 hours | Medium |

**Total P0**: ~12-15 days

### 🟡 P1 - SHOULD FIX SOON (2-3 weeks)

| # | Gap | Phase | Effort | Risk |
|---|-----|-------|--------|------|
| 1 | JWT authentication (not placeholder) | 1 | 2-3 days | Medium |
| 2 | Ownership verification in auth | 1 | 1 day | Medium |
| 3 | Complete aggregate operations | 1 | 3-5 days | Low |
| 4 | ACL columns in Materialize views | 2 | 1 day | Medium |
| 5 | RAG integration tests (real DB) | 3 | 2-3 days | Medium |
| 6 | Domain layer unit tests | 1 (from earlier) | 4-5 days | Medium |
| 7 | Saga tests | 2 (from earlier) | 3-4 days | Medium |
| 8 | E2E workflow tests | All | 5-6 days | High |

**Total P1**: ~3-4 weeks

### 🟢 P2 - ENHANCEMENTS (1-2 weeks)

| # | Gap | Phase | Effort | Risk |
|---|-----|-------|--------|------|
| 1 | Grafana dashboards | 4 | 2-3 days | Low |
| 2 | Alerting rules | 4 | 2 days | Low |
| 3 | Operational runbooks | 4 | 2-3 days | Low |
| 4 | CI/CD pipelines | 0 | 2-3 days | Low |
| 5 | Query API v2 service | 2 | 2-3 days | Low |

**Total P2**: ~2 weeks

---

## Recommended Execution Plan

### Week 1: Critical Domain & CQRS Fixes

**Days 1-2: EventStore & Authorization**
- [ ] Implement EventStore durable read path (Materialize snapshots)
- [ ] Complete authorization in 3 command files
- [ ] Add JWT authentication
- [ ] Test aggregate loading from snapshots

**Days 3-4: Materialize Integration**
- [ ] Update all Materialize sources for EventEnvelope structure
- [ ] Verify ACL columns populated
- [ ] Write smoke tests for each view
- [ ] Run init script and verify data flows

**Day 5: Embedder Durability**
- [ ] Convert embedder to proper Kafka consumer
- [ ] Add offset management
- [ ] Verify Qdrant persistence
- [ ] Test failure recovery

### Week 2: Saga Integration & Legacy Test Updates

**Days 1-2: Saga Production Readiness**
- [ ] Wire event store into saga actions
- [ ] Create saga worker Dockerfile
- [ ] Add to docker-compose.yml
- [ ] Test end-to-end saga execution
- [ ] Verify compensation logic

**Days 3-5: Update Legacy Tests**
- [ ] Update API tests for v2 endpoints
- [ ] Test domain layer integration
- [ ] Verify event publishing
- [ ] Test authorization enforcement
- [ ] Ensure all tests pass

### Week 3: Core Testing

**Days 1-3: Domain Unit Tests**
- [ ] Test all 5 aggregates
- [ ] Test business rule validation
- [ ] Test state transitions
- [ ] Test event application
- [ ] Target >80% coverage

**Days 4-5: Saga & Auth Tests**
- [ ] Test saga framework
- [ ] Test both production sagas
- [ ] Test authorization policies
- [ ] Test permission service

### Week 4: Integration & E2E

**Days 1-3: Integration Tests**
- [ ] Command handler integration tests
- [ ] Materialize view integration tests
- [ ] RAG service integration tests
- [ ] Test real database interactions

**Days 4-5: E2E Workflows**
- [ ] Sales workflow (Account → Invoice)
- [ ] Deliverable workflow (Submit → RAG)
- [ ] Authorization scenarios
- [ ] Target >70% critical path coverage

### Week 5-6: Observability & Polish

**Week 5: Observability**
- [ ] Create 6 Grafana dashboards
- [ ] Configure alerting rules
- [ ] Add business metrics
- [ ] Test alert firing

**Week 6: Operations**
- [ ] Write operational runbooks
- [ ] Create comprehensive init script
- [ ] Add remaining aggregate operations
- [ ] Final production readiness review

---

## Success Criteria

### Phase 1 Complete When:
- [ ] All aggregates can load from durable event store
- [ ] Authorization enforced on all endpoints with JWT
- [ ] All legacy tests updated and passing
- [ ] Domain unit tests >80% coverage
- [ ] All planned aggregate operations implemented

### Phase 2 Complete When:
- [ ] Materialize sources match EventEnvelope structure
- [ ] All views populate correctly from aggregate events
- [ ] ACL columns verified in all views
- [ ] View integration tests passing
- [ ] Sagas publish real events to Kafka

### Phase 3 Complete When:
- [ ] Embedder uses durable Kafka consumer
- [ ] Qdrant storage is persistent
- [ ] RAG integration tests with real databases passing
- [ ] Vector search with ACL verified

### Production Ready When:
- [ ] All P0 gaps closed
- [ ] All P1 gaps closed or documented as tech debt
- [ ] >80% test coverage for critical paths
- [ ] Observability dashboards and alerts configured
- [ ] Operational runbooks complete
- [ ] Deployment automated with init script

---

## Risk Mitigation

### High-Risk Areas

1. **EventStore Read Path**
   - Risk: Aggregate loading fails in production
   - Mitigation: Implement with fallback to full replay
   - Test: Load test with 10k events per aggregate

2. **Materialize Schema Mismatch**
   - Risk: Views empty or incorrect
   - Mitigation: Smoke test each view after schema update
   - Test: End-to-end event → view verification

3. **Embedder Data Loss**
   - Risk: Vectors lost on crash
   - Mitigation: Kafka offset management + Qdrant persistence
   - Test: Crash recovery simulation

### Medium-Risk Areas

1. **JWT Authentication**: Use well-tested library (PyJWT)
2. **Authorization Ownership**: Load aggregate to verify ownership
3. **Legacy Test Updates**: Run in parallel with new tests initially

---

## Conclusion

**Assessment**: The v2 architecture is **excellent**, but has critical integration gaps that must be addressed before production.

**Key Takeaways**:
1. Domain layer is well-designed but needs durable event store
2. Materialize integration needs schema alignment
3. Embedder needs durability and proper Kafka consumer
4. Testing is the biggest overall gap
5. Observability infrastructure exists, needs configuration

**Timeline to Production**: 6-8 weeks with focused effort

**Quality After Completion**: Production-grade enterprise system

---

**Document Version**: 1.0
**Last Updated**: October 20, 2025
**Contributors**: User (domain expertise) + Claude (implementation review)
**Next Steps**: Execute Week 1 plan
