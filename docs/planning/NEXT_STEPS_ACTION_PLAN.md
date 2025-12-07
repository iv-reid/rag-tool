# Next Steps - Prioritized Action Plan

**Created**: October 20, 2025
**Based On**: Combined gap analysis (User + Claude)
**Goal**: Production-ready v2 in 6-8 weeks

---

## Quick Reference

**Current Status**:
- ✅ Phase 0 (Foundation): Complete
- 🟡 Phase 1 (Domain): 90% - pending JWT + legacy test alignment
- 🟡 Phase 2 (CQRS): Infrastructure ready - needs Materialize schema + saga deployment
- 🟡 Phase 3 (RAG): Functional - needs embedder durability + integration tests
- 🔴 Testing: 10% - Phase 3 kickoff in progress (domain + authorization suites next)
- 🟡 Observability: Infrastructure 60% - needs dashboards

**Critical Path**: Testing Foundation → Materialize Alignment → Remaining P0s → Production

---

## Week 1 Recap (Completed)

- ✅ Authorization integrated across all command handlers (`accounts`, `opportunities`, `proposals`, `projects`, `invoices`)
- ✅ Event store hardened with SQLite durability + restart coverage
- ✅ Documentation updated (Gap plan, paired summary) to reflect completed Phase 1/2 work
- 🔄 Remaining Week 1 items rolled forward (Materialize alignment, JWT, embedder, saga worker)

---

## Week 2: Phase 3 Testing Kickoff

### Monday (6 hours)

**Morning: Domain Test Harness Setup** (3 hours)
- [x] Create pytest fixtures for durable event store + Kafka doubles
- [x] Add factory helpers for aggregates and command payloads
- [ ] Configure coverage thresholds for domain package (>85%)

- **Afternoon: Aggregate Unit Tests** (3 hours)
- [x] Implement tests for `Account`, `Opportunity`, `Proposal`, `Project`, `Invoice`
- [x] Validate business rule enforcement + version increments
- [x] Ensure regression cases (invalid transitions, concurrency)

---

### Tuesday (6 hours)

**Morning: Authorization + JWT** (3 hours)
- [x] Implement JWT helper (`libs/auth/jwt.py`) + env configuration
- [x] Update `get_actor()` to validate tokens + roles
- [x] Write positive/negative authorization tests using real JWTs

**Afternoon: Authorization Policy Tests** (3 hours)
- [x] Cover RBAC mappings for each role (admin, sales, client, etc.)
- [x] Add ABAC policy tests (proposal share, deliverable approval, invoice payments)
- [x] Add rate-limit test for unauthorized access attempts

---

### Wednesday (6 hours)

**Morning: Materialize Schema Alignment** (3 hours)
- [ ] Update `mz/sources/02_crm_sources.sql` – `05_finance_sources.sql`
- [ ] Verify ACL columns + occurred_at meta fields
- [ ] Run smoke query for each view after publishing sample events

**Afternoon: Materialize Integration Tests** (3 hours)
- [ ] Create `tests/integration/test_materialize_views.py`
- [ ] Validate event propagation + ACL filtering per role
- [ ] Add teardown to reset Materialize state between tests

---

### Thursday (6 hours)

**Morning: Saga Worker Deployment** (3 hours)
- [ ] Add Dockerfile + docker-compose service for saga worker
- [ ] Run migration `mz/migrations/01_saga_state.sql`
- [ ] Smoke test saga execution end-to-end (Proposal → Project → Invoice)

**Afternoon: Embedder Durability** (3 hours)
- [ ] Configure Qdrant persistent volume + offsets
- [ ] Convert embedder to Kafka consumer with at-least-once semantics
- [ ] Add crash recovery test (kill + restart embedder)

---

### Friday (4 hours)

**Morning: Legacy Test Alignment** (2 hours)
- [ ] Update existing API/E2E tests to hit v2 flows + durable store
- [ ] Ensure tests assert authorization + event emission
- [ ] Run `pytest` to capture regressions

**Afternoon: Week 2 Review & Phase 3 Expansion Plan** (2 hours)
- [ ] Review coverage + test metrics
- [ ] Prioritize remaining Phase 3 backlog (integration, E2E, RAG repos)
- [ ] Update stakeholders on progress + blockers
- [ ] Capture status for critical P0s (EventStore, JWT, Materialize, Embedder, Sagas, Legacy tests)
- [ ] Document any blockers or tech debt
- [ ] Update `V2_GAP_REMEDIATION_PLAN.md` with progress
- [ ] Draft Week 3 priorities

**Deliverable**: Consolidated Phase 3 kickoff report ✅

---

## Week 2: Core Testing

### Focus: Domain Unit Tests + Saga Tests

**Target**: >80% coverage for domain layer

**Files to Create** (~2,000 lines):
```
services/api_command/domain/aggregates/tests/
├── __init__.py
├── conftest.py                     (fixtures)
├── test_account.py                 (~200 lines)
├── test_opportunity.py             (~300 lines)
├── test_proposal.py                (~200 lines)
├── test_project.py                 (~250 lines)
└── test_invoice.py                 (~200 lines)

libs/domain/tests/
├── __init__.py
├── test_value_objects.py           (~300 lines)
├── test_aggregate.py               (~200 lines)
└── test_repository.py              (~200 lines)

libs/saga/tests/
├── __init__.py
├── conftest.py
├── test_state_machine.py           (~400 lines)
├── test_repository.py              (~200 lines)
└── test_compensation.py            (~300 lines)
```

**Daily Breakdown**:
- **Mon-Tue**: Account, Opportunity aggregates + value objects
- **Wed**: Proposal, Project aggregates
- **Thu**: Invoice aggregate + base classes
- **Fri**: Saga framework tests

**Test Patterns**:
```python
# Domain aggregate tests
def test_opportunity_stage_transition_validates_sequence():
    opp = OpportunityAggregate.create(...)
    opp.advance_stage(new_stage="Negotiation")  # Skip stages
    # Should raise StageTransitionError

def test_invoice_payment_rejects_overpayment():
    inv = InvoiceAggregate.issue(amount=Money(1000, "USD"))
    with pytest.raises(PaymentValidationError):
        inv.record_payment(amount=Money(1500, "USD"))

# Saga tests
async def test_saga_compensates_on_step_failure():
    saga = TestSaga(saga_id="test")
    saga.steps[1].action = mock_failing_action
    with pytest.raises(SagaStateError):
        await saga.execute()
    assert saga.state == SagaState.COMPENSATED
    assert compensation_action_called
```

---

## Week 3: Integration & Authorization Tests

### Focus: Command Handler Integration + Auth Policy Tests

**Target**: Verify end-to-end flows

**Files to Create** (~2,000 lines):
```
services/api_command/tests/integration/
├── __init__.py
├── conftest.py                     (fixtures, DB setup)
├── test_account_commands.py        (~300 lines)
├── test_opportunity_commands.py    (~350 lines)
├── test_proposal_commands.py       (~350 lines)
├── test_project_commands.py        (~400 lines)
└── test_invoice_commands.py        (~300 lines)

libs/auth/tests/
├── __init__.py
├── test_rbac.py                    (~200 lines)
├── test_policies.py                (~500 lines)
└── test_permission_service.py      (~300 lines)

services/sagas/tests/
├── __init__.py
├── test_contract_signing.py        (~300 lines)
├── test_deliverable_workflow.py    (~350 lines)
└── test_worker.py                  (~400 lines)
```

**Daily Breakdown**:
- **Mon**: Account, Opportunity integration tests
- **Tue**: Proposal, Project integration tests
- **Wed**: Invoice integration + Auth RBAC tests
- **Thu**: Auth policy tests (all 5 resources)
- **Fri**: Saga integration tests

---

## Week 4: E2E Business Workflows

### Focus: Critical Business Paths

**Target**: >70% critical path coverage

**Files to Create** (~1,700 lines):
```
tests/e2e/v2/
├── __init__.py
├── conftest.py                     (full stack fixtures)
├── test_sales_workflow.py          (~500 lines)
├── test_project_workflow.py        (~500 lines)
├── test_deliverable_workflow.py    (~400 lines)
└── test_authorization.py           (~300 lines)
```

**Workflows to Test**:

**1. Sales Workflow** (~500 lines):
```python
async def test_full_sales_cycle():
    # 1. Create account
    account = await create_account(name="Acme Corp")

    # 2. Create opportunity
    opp = await create_opportunity(account_id=account.id)

    # 3. Advance through stages
    await advance_stage(opp.id, "Qualified")
    await advance_stage(opp.id, "Proposal")

    # 4. Draft proposal
    proposal = await draft_proposal(opportunity_id=opp.id)

    # 5. Share with client
    await share_proposal(proposal.id, client_email="client@acme.com")

    # 6. Client signs
    await sign_proposal(proposal.id, actor=client_actor)

    # 7. Verify saga triggered
    await wait_for_saga_complete("contract_signing")

    # 8. Verify project created
    project = await get_project_by_proposal(proposal.id)
    assert project is not None

    # 9. Verify invoice issued
    invoice = await get_invoice_by_project(project.id)
    assert invoice.status == "Pending"
```

**2. Deliverable Workflow** (~400 lines):
```python
async def test_deliverable_approval_to_rag_query():
    # 1. Create project
    project = await create_project(...)

    # 2. Submit deliverable
    deliverable = await submit_deliverable(
        project_id=project.id,
        content="Important document content"
    )

    # 3. Client approves
    await approve_deliverable(deliverable.id, actor=client_actor)

    # 4. Wait for saga to index in Qdrant
    await wait_for_vector_indexed(deliverable.id)

    # 5. RAG query should find it
    results = await rag_query("document content")
    assert any(r["deliverable_id"] == deliverable.id for r in results)
```

**3. Authorization Scenarios** (~300 lines):
```python
async def test_client_cannot_approve_other_clients_deliverable():
    # Create two projects with different clients
    project1 = await create_project(client_id=client1_id)
    project2 = await create_project(client_id=client2_id)

    deliverable = await submit_deliverable(project2.id)

    # Client 1 tries to approve Client 2's deliverable
    with pytest.raises(AuthorizationError):
        await approve_deliverable(
            deliverable.id,
            actor=Actor(user_id=client1_id, role="client")
        )
```

**Daily Breakdown**:
- **Mon-Tue**: Sales workflow (Account → Invoice)
- **Wed**: Deliverable workflow (Submit → RAG)
- **Thu**: Authorization enforcement scenarios
- **Fri**: Edge cases, error scenarios

---

## Week 5-6: Observability & Final Polish

### Week 5: Observability Configuration

**Grafana Dashboards** (6 dashboards, ~2-3 days):
1. Sales Pipeline Metrics
2. Project Health Overview
3. Event Bus Throughput
4. Vector Search Performance
5. LLM Request Rates
6. Saga Monitoring

**Alerting Rules** (2 days):
- Critical alerts (service down, high error rate, Kafka lag)
- Warning alerts (slow response, DLQ messages)
- Configure Alertmanager notifications (Slack/email)

**Business Metrics** (1 day):
- Add Prometheus counters/histograms to command handlers
- Track opportunities_created, proposals_signed, deliverables_approved
- Track saga execution times and success rates

---

### Week 6: Operations & Production Readiness

**Operational Tools** (2-3 days):
- Comprehensive `scripts/init.sh` (one-command setup)
- Backup/restore script for Materialize & Qdrant
- Troubleshooting runbook
- Incident response procedures

**Missing Aggregate Operations** (2 days):
- Account: update details, archive
- Opportunity: recalculate probability, update value
- Deliverable: reject, resubmit, versioning
- Invoice: void, refund, discount

**Final Review** (1 day):
- Run full test suite (>80% coverage)
- Verify all P0 gaps closed
- Load test (simulate 1000 req/min)
- Security audit
- Documentation review

---

## Success Metrics

### After Week 1 (Critical Path)
- [ ] EventStore loads aggregates from durable storage
- [ ] JWT authentication enforced
- [ ] Materialize views populate from aggregate events
- [ ] Embedder uses Kafka consumer with offset management
- [ ] Saga worker deployed and executing

### After Week 4 (Core Testing)
- [ ] >80% unit test coverage for domain layer
- [ ] >70% integration test coverage
- [ ] >70% E2E coverage for critical workflows
- [ ] All tests passing

### Production Ready (Week 6)
- [ ] All P0 gaps closed
- [ ] All P1 gaps closed or documented
- [ ] Observability dashboards operational
- [ ] Alerting configured
- [ ] Operational runbooks complete
- [ ] Load tested to 1000 req/min
- [ ] Security review complete

---

## Daily Standup Template

**What I did yesterday**:
- [ ] Completed tasks from plan
- [ ] Blockers encountered

**What I'm doing today**:
- [ ] Tasks from action plan
- [ ] Estimated hours

**Blockers**:
- [ ] None / List blockers

**Metrics**:
- Test coverage: X%
- P0 gaps remaining: X
- P1 gaps remaining: X

---

## Risk Register

| Risk | Impact | Mitigation | Owner |
|------|--------|------------|-------|
| EventStore implementation complex | High | Use Materialize snapshots + fallback to full replay | User |
| Materialize schema changes break existing code | High | Smoke tests for each view, gradual rollout | User |
| Test writing takes longer than estimated | Medium | Parallelize with implementation, use TDD | User |
| Qdrant performance issues at scale | Medium | Load test early, consider batching | User |
| JWT implementation security gaps | High | Use well-tested PyJWT library, security review | User |

---

## Tools & Resources

**Testing**:
- pytest: `pip install pytest pytest-asyncio pytest-cov`
- Test fixtures: Use `conftest.py` for shared fixtures
- Coverage: `pytest --cov=services --cov=libs --cov-report=html`

**Database**:
- Materialize: `psql -h localhost -p 6875 -U materialize`
- Check views: `SELECT * FROM information_schema.views WHERE table_schema = 'public';`

**Monitoring**:
- Grafana: http://localhost:3000
- Prometheus: http://localhost:9090
- Redpanda Console: http://localhost:8080

**Documentation**:
- Update `V2_GAP_REMEDIATION_PLAN.md` daily
- Track decisions in `docs/adrs/` (create as needed)
- Keep `DETAILED_TECHNICAL_GAPS.md` updated with progress

---

## Communication Plan

**Weekly Summary** (Every Friday):
- Update plan documents with progress
- Document blockers and decisions
- Adjust timeline if needed
- Share with stakeholders

**Milestone Notifications**:
- Week 1 complete: Critical path operational
- Week 4 complete: Testing comprehensive
- Week 6 complete: Production ready

---

## Next Immediate Action

**Monday Morning (first task)**:
1. Open [AUTHORIZATION_COMPLETION_GUIDE.md](AUTHORIZATION_COMPLETION_GUIDE.md)
2. Add authorization to `proposals.py` (15 min)
3. Add authorization to `projects.py` (15 min)
4. Add authorization to `invoices.py` (15 min)
5. Test with different roles
6. ✅ Phase 1 authorization complete!

Then proceed to EventStore durable read path design.

---

**Good luck! You have a solid plan and excellent foundation. The next 6 weeks will transform this into a production-grade system.** 🚀

**Questions? Refer to**:
- [COMPREHENSIVE_GAPS_ANALYSIS.md](COMPREHENSIVE_GAPS_ANALYSIS.md) - Overview
- [DETAILED_TECHNICAL_GAPS.md](DETAILED_TECHNICAL_GAPS.md) - Technical details
- [AUTHORIZATION_COMPLETION_GUIDE.md](AUTHORIZATION_COMPLETION_GUIDE.md) - Quick wins
- [PHASE_1_STATUS.md](PHASE_1_STATUS.md) - Phase 1 details
- [PHASE_2_IMPLEMENTATION_SUMMARY.md](PHASE_2_IMPLEMENTATION_SUMMARY.md) - Phase 2 details

**Last Updated**: October 20, 2025
**Timeline**: 6-8 weeks to production
**Confidence**: High (excellent foundation)
