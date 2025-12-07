# Phase 1 Status - Domain Layer Implementation

**Date**: October 20, 2025
**Status**: 🟡 90% Complete - Authorization integration in progress

---

## Completed Tasks ✅

### Task 1.1: Event-Sourced Repository Pattern ✅
**Status**: COMPLETE (Done by user)

**Files Created:**
- `libs/domain/aggregate.py` - AggregateRoot base class with event sourcing
- `libs/domain/exceptions.py` - Domain exceptions
- `libs/domain/value_objects.py` - Money, Email, PhoneNumber, Address, DateRange, Percentage

**Features:**
- ✅ Event sourcing with `_raise_event()` and `_apply()` methods
- ✅ Optimistic concurrency control with version tracking
- ✅ Event uncommitted tracking and commit marking
- ✅ `from_history()` for aggregate reconstruction
- ✅ Correlation ID generation
- ✅ Value objects with validation and rich behavior

---

### Task 1.2: Aggregate Implementations ✅
**Status**: COMPLETE (Done by user)

**Files Created:**
- `services/api_command/domain/aggregates/account.py` - Account aggregate
- `services/api_command/domain/aggregates/opportunity.py` - Opportunity with stage transitions
- `services/api_command/domain/aggregates/proposal.py` - Proposal lifecycle
- `services/api_command/domain/aggregates/project.py` - Project with deliverables
- `services/api_command/domain/aggregates/invoice.py` - Invoice with payments
- `services/api_command/domain/repositories.py` - Repository implementations
- `services/api_command/domain/exceptions.py` - Domain-specific exceptions

**Business Rules Implemented:**

1. **Account** ✅
   - Create with validation
   - Update primary contact (Email validation)

2. **Opportunity** ✅
   - Must start in "Prospecting" stage
   - Stage transitions must be sequential
   - Cannot go from Lost/Won to other stages
   - Must be in Negotiation before Won
   - Can fall to Lost from any stage

3. **Proposal** ✅
   - Must have non-empty content
   - Can only share Draft proposals
   - Can only sign Shared proposals
   - Lifecycle: Draft → Shared → Signed

4. **Project** ✅
   - End date cannot precede start date
   - Manages deliverable submissions
   - Tracks deliverable status (Submitted → Approved)
   - Validates deliverable exists before approval

5. **Invoice** ✅
   - Amount must be > 0
   - Payment validation (no overpayment)
   - Automatic status updates (Pending → PartiallyPaid → Paid)
   - Tracks total paid amount

---

### Task 1.3: Value Objects ✅
**Status**: COMPLETE (Done by user)

All value objects implemented in `libs/domain/value_objects.py`:

- ✅ **Money** - Amount + currency with arithmetic operations
- ✅ **Email** - Validation and normalization
- ✅ **PhoneNumber** - Validation and formatting
- ✅ **Address** - Complete address with validation
- ✅ **DateRange** - Start/end with overlap detection
- ✅ **Percentage** - 0-100 validation

---

### Task 1.4: Refactor Command Handlers ⚠️
**Status**: 90% COMPLETE - Authorization integration in progress

**Completed:**
- ✅ All command handlers use aggregates
- ✅ All handlers use EventSourcedRepository pattern
- ✅ Removed hard-coded event creation
- ✅ Proper error handling
- ✅ Authorization added to: `opportunities.py` (2 endpoints), `accounts.py` (1 endpoint)

**Files Updated:**
- ✅ `services/api_command/deps.py` - Added PermissionService dependency
- ✅ `services/api_command/commands/opportunities.py` - Full authorization
- ✅ `services/api_command/commands/accounts.py` - Full authorization
- 🟡 `services/api_command/commands/proposals.py` - NEEDS authorization
- 🟡 `services/api_command/commands/projects.py` - NEEDS authorization
- 🟡 `services/api_command/commands/invoices.py` - NEEDS authorization

---

## Remaining Work 🔧

### High Priority (P0)

#### 1. Complete Authorization Integration
**Estimated Time**: 30-60 minutes

**Remaining Files:**
- [ ] `services/api_command/commands/proposals.py`
  - [ ] draft_proposal() - Add authorization check
  - [ ] share_proposal() - Add authorization check
  - [ ] sign_proposal() - Add authorization check

- [ ] `services/api_command/commands/projects.py`
  - [ ] start_project() - Add authorization check
  - [ ] submit_deliverable() - Add authorization check
  - [ ] approve_deliverable() - Add authorization check (client-only)

- [ ] `services/api_command/commands/invoices.py`
  - [ ] issue_invoice() - Add authorization check (finance/admin)
  - [ ] record_payment() - Add authorization check (finance/admin)

**Pattern to Follow:**
```python
# Add to imports
from libs.auth import PermissionService, Resource, Action
from services.api_command.deps import get_permission_service_dep

# Add to endpoint dependencies
permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)]

# Add authorization check at start of endpoint
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.PROPOSAL,  # or PROJECT, INVOICE, etc.
    action=Action.CREATE,  # or UPDATE, APPROVE, etc.
    resource_data={...}  # Optional, for ownership checks
)
```

---

### Medium Priority (P1)

#### 2. Add Domain Layer Tests
**Estimated Time**: 4-6 hours

**Test Files to Create:**
- [ ] `services/api_command/domain/aggregates/tests/test_account.py`
- [ ] `services/api_command/domain/aggregates/tests/test_opportunity.py`
- [ ] `services/api_command/domain/aggregates/tests/test_proposal.py`
- [ ] `services/api_command/domain/aggregates/tests/test_project.py`
- [ ] `services/api_command/domain/aggregates/tests/test_invoice.py`

**Test Coverage Goals:**
- [ ] Business rule validation (happy path)
- [ ] Business rule violations (should raise DomainError)
- [ ] Invalid state transitions
- [ ] Event application (`_apply_*` methods)
- [ ] Edge cases and boundary conditions

**Target**: >80% code coverage for domain layer

---

#### 3. Integration Tests for Command Handlers
**Estimated Time**: 3-4 hours

**Test Files to Create:**
- [ ] `services/api_command/tests/integration/test_account_commands.py`
- [ ] `services/api_command/tests/integration/test_opportunity_commands.py`
- [ ] `services/api_command/tests/integration/test_proposal_commands.py`
- [ ] `services/api_command/tests/integration/test_project_commands.py`
- [ ] `services/api_command/tests/integration/test_invoice_commands.py`

**Test Scenarios:**
- [ ] Command → Aggregate → Repository → EventStore → Kafka
- [ ] Concurrent modifications (version conflicts)
- [ ] Authorization enforcement (403 responses)
- [ ] Domain error handling (400 responses)

---

## Next Steps

### Immediate (Next 1 hour)
1. ✅ Add authorization to `proposals.py` (3 endpoints)
2. ✅ Add authorization to `projects.py` (3 endpoints)
3. ✅ Add authorization to `invoices.py` (2 endpoints)
4. ✅ Update `V2_GAP_REMEDIATION_PLAN.md` with Phase 1 completion
5. ✅ Test authorization integration

### Short-term (Next 1-2 days)
1. Write domain layer unit tests (>80% coverage)
2. Write integration tests for command handlers
3. Test end-to-end with authorization

### Integration with Phase 2
Once Phase 1 authorization is complete:
- ✅ Command handlers will enforce authorization
- ✅ Sagas can be triggered by domain events
- ✅ Full clean architecture pattern implemented

---

## Authorization Quick Reference

### Resources and Actions

| Resource | Actions | Who Can Do It |
|----------|---------|---------------|
| **Account** | CREATE | Any authenticated user |
| | READ, UPDATE | Owner or admin |
| | DELETE | Admin only |
| **Opportunity** | CREATE | Sales or admin |
| | READ | Sales, admin, account members |
| | UPDATE, ADVANCE_STAGE | Creator, sales, admin |
| **Proposal** | CREATE | Sales or admin |
| | READ | Sales, admin, client if shared |
| | UPDATE | Creator (if not signed) |
| | SHARE | Sales or admin |
| | SIGN | Client (if shared with them) |
| **Project** | CREATE | PM or admin |
| | READ, UPDATE | PM, admin, team members |
| **Deliverable** | CREATE, SUBMIT | Team, PM, admin |
| | READ | Team, client, PM |
| | UPDATE | Creator/PM (if not approved) |
| | APPROVE | **Client only** (must be project client) |
| **Invoice** | CREATE | Finance or admin |
| | READ | Finance, admin, client |
| | UPDATE | Finance/admin (if not paid) |
| | RECORD_PAYMENT | Finance or admin |

---

## Commands to Add Authorization To

### proposals.py
```python
# Endpoint 1: Draft Proposal
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.PROPOSAL,
    action=Action.CREATE,
)

# Endpoint 2: Share Proposal
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.PROPOSAL,
    action=Action.SHARE,
    resource_data={"id": proposal_id, "status": aggregate.status}
)

# Endpoint 3: Sign Proposal
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.PROPOSAL,
    action="sign",
    resource_data={
        "id": proposal_id,
        "status": aggregate.status,
        "shared_with": [...],  # Load from aggregate
    }
)
```

### projects.py
```python
# Endpoint 1: Start Project
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.PROJECT,
    action=Action.CREATE,
)

# Endpoint 2: Submit Deliverable
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.DELIVERABLE,
    action="submit",
)

# Endpoint 3: Approve Deliverable
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.DELIVERABLE,
    action="approve",
    resource_data={
        "id": deliverable_id,
        "client_id": aggregate.client_id,
        "status": "submitted",
    }
)
```

### invoices.py
```python
# Endpoint 1: Issue Invoice
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.INVOICE,
    action=Action.CREATE,
)

# Endpoint 2: Record Payment
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.INVOICE,
    action="record_payment",
    resource_data={
        "id": invoice_id,
        "status": aggregate.status,
    }
)
```

---

## Success Criteria

Phase 1 will be considered **100% COMPLETE** when:

- [x] All aggregates implement business rules
- [x] All value objects created
- [x] Event-sourced repository pattern implemented
- [x] All command handlers use aggregates
- [ ] **Authorization integrated in ALL command handlers** (90% done)
- [ ] Domain layer tests (>80% coverage) (Deferred to Phase 3)
- [ ] Integration tests for command handlers (Deferred to Phase 3)

**Current Status**: 90% Complete - Just need to add authorization to 3 more files!

---

## Files to Update (Summary)

**Total Remaining**: 3 files, ~8 endpoints

1. `services/api_command/commands/proposals.py` - 3 endpoints
2. `services/api_command/commands/projects.py` - 3 endpoints
3. `services/api_command/commands/invoices.py` - 2 endpoints

**Estimated Time**: 30-60 minutes

**Pattern**: Import PermissionService → Add to dependencies → Add authorize() call at start

---

**Last Updated**: October 20, 2025
**Next Review**: After authorization integration complete
**Status**: 🟡 90% Complete - Final authorization push needed!
