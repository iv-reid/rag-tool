# Authorization Completion Guide

**Quick Reference for Finishing Phase 1**

---

## 📋 Checklist

- [x] ✅ `opportunities.py` - 2 endpoints authorized
- [x] ✅ `accounts.py` - 1 endpoint authorized
- [ ] ⬜ `proposals.py` - 3 endpoints (15 min)
- [ ] ⬜ `projects.py` - 3 endpoints (15 min)
- [ ] ⬜ `invoices.py` - 2 endpoints (15 min)

**Total Time**: 30-45 minutes

---

## File 1: proposals.py

### Step 1: Update Imports (Line 14)
```python
from libs.auth import PermissionService, Resource, Action
from services.api_command.deps import (
    Actor,
    get_actor,
    get_correlation_id,
    get_event_store,
    get_permission_service_dep,  # ADD THIS
)
```

### Step 2: Add to `draft_proposal()` (Line ~78)
```python
async def draft_proposal(
    request: DraftProposalRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],  # ADD THIS
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> DraftProposalResponse:
    """Draft a new proposal"""

    # ADD THIS AT START
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.PROPOSAL,
        action=Action.CREATE,
    )

    # ... rest of existing code
```

### Step 3: Add to `share_proposal()` (Line ~122)
```python
async def share_proposal(
    proposal_id: str,
    request: ShareProposalRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],  # ADD THIS
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> ShareProposalResponse:
    """Share proposal with client"""

    # LOAD AGGREGATE FIRST
    repo = ProposalRepository(event_store)
    aggregate = await repo.get(proposal_id)

    # ADD AUTHORIZATION CHECK
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.PROPOSAL,
        action=Action.SHARE,
        resource_data={
            "id": proposal_id,
            "status": aggregate.status,
        },
    )

    # ... rest of existing code (using aggregate)
```

### Step 4: Add to `sign_proposal()` (Line ~163)
```python
async def sign_proposal(
    proposal_id: str,
    request: SignProposalRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],  # ADD THIS
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> SignProposalResponse:
    """Sign proposal"""

    # LOAD AGGREGATE FIRST
    repo = ProposalRepository(event_store)
    aggregate = await repo.get(proposal_id)

    # ADD AUTHORIZATION CHECK
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.PROPOSAL,
        action="sign",
        resource_data={
            "id": proposal_id,
            "status": aggregate.status,
            "shared_with": [],  # TODO: Load from aggregate in production
        },
    )

    # ... rest of existing code (using aggregate)
```

---

## File 2: projects.py

### Step 1: Update Imports
```python
from libs.auth import PermissionService, Resource, Action
from services.api_command.deps import (
    Actor,
    get_actor,
    get_correlation_id,
    get_event_store,
    get_permission_service_dep,  # ADD THIS
)
```

### Step 2: Add to `start_project()` (Line ~82)
```python
async def start_project(
    request: StartProjectRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],  # ADD THIS
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> StartProjectResponse:
    """Start a new project"""

    # ADD AUTHORIZATION CHECK
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.PROJECT,
        action=Action.CREATE,
    )

    # ... rest of existing code
```

### Step 3: Add to `submit_deliverable()` (Line ~132)
```python
async def submit_deliverable(
    project_id: str,
    request: SubmitDeliverableRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],  # ADD THIS
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> SubmitDeliverableResponse:
    """Submit deliverable for review"""

    # ADD AUTHORIZATION CHECK
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.DELIVERABLE,
        action="submit",
    )

    # ... rest of existing code
```

### Step 4: Add to `approve_deliverable()` (Line ~174)
```python
async def approve_deliverable(
    project_id: str,
    deliverable_id: str,
    request: ApproveDeliverableRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],  # ADD THIS
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> ApproveDeliverableResponse:
    """Approve deliverable (client only)"""

    # LOAD AGGREGATE FIRST
    repo = ProjectRepository(event_store)
    aggregate = await repo.get(project_id)

    # ADD AUTHORIZATION CHECK (Client only!)
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.DELIVERABLE,
        action="approve",
        resource_data={
            "id": deliverable_id,
            "client_id": aggregate.client_id,  # Must match actor
            "status": "submitted",
        },
    )

    # ... rest of existing code (using aggregate)
```

---

## File 3: invoices.py

### Step 1: Update Imports
```python
from libs.auth import PermissionService, Resource, Action
from services.api_command.deps import (
    Actor,
    get_actor,
    get_correlation_id,
    get_event_store,
    get_permission_service_dep,  # ADD THIS
)
```

### Step 2: Add to `issue_invoice()` (Line ~67)
```python
async def issue_invoice(
    request: IssueInvoiceRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],  # ADD THIS
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> IssueInvoiceResponse:
    """Issue invoice (finance/admin only)"""

    # ADD AUTHORIZATION CHECK
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.INVOICE,
        action=Action.CREATE,
    )

    # ... rest of existing code
```

### Step 3: Add to `record_payment()` (Line ~112)
```python
async def record_payment(
    invoice_id: str,
    request: RecordPaymentRequest,
    actor: Annotated[Actor, Depends(get_actor)],
    event_store: Annotated[EventStore, Depends(get_event_store)],
    permission_service: Annotated[PermissionService, Depends(get_permission_service_dep)],  # ADD THIS
    correlation_id: Annotated[str | None, Depends(get_correlation_id)] = None,
) -> RecordPaymentResponse:
    """Record payment (finance/admin only)"""

    # LOAD AGGREGATE FIRST
    repo = InvoiceRepository(event_store)
    aggregate = await repo.get(invoice_id)

    # ADD AUTHORIZATION CHECK
    await permission_service.authorize(
        actor=actor.to_dict(),
        resource_type=Resource.INVOICE,
        action="record_payment",
        resource_data={
            "id": invoice_id,
            "status": aggregate.status,
        },
    )

    # ... rest of existing code (using aggregate)
```

---

## Testing Authorization

After adding authorization, test with different roles:

### In `deps.py`, change the role (line 66):
```python
return Actor(
    user_id=DEVELOPMENT_ACTOR_ID,
    role="sales",  # Try: "admin", "sales", "client", "finance", "team_member"
    account_id=DEVELOPMENT_ACCOUNT_ID,
    email="dev@example.com",
)
```

### Expected Results:

| Endpoint | Admin | Sales | Client | Finance | Team |
|----------|-------|-------|--------|---------|------|
| Create Account | ✅ | ✅ | ✅ | ✅ | ✅ |
| Create Opportunity | ✅ | ✅ | ❌ | ❌ | ❌ |
| Advance Stage | ✅ | ✅ | ❌ | ❌ | ❌ |
| Draft Proposal | ✅ | ✅ | ❌ | ❌ | ❌ |
| Share Proposal | ✅ | ✅ | ❌ | ❌ | ❌ |
| Sign Proposal | ✅ | ❌ | ✅* | ❌ | ❌ |
| Start Project | ✅ | ❌ | ❌ | ❌ | ❌ |
| Submit Deliverable | ✅ | ❌ | ❌ | ❌ | ✅ |
| Approve Deliverable | ✅ | ❌ | ✅* | ❌ | ❌ |
| Issue Invoice | ✅ | ❌ | ❌ | ✅ | ❌ |
| Record Payment | ✅ | ❌ | ❌ | ✅ | ❌ |

*Client can only approve if they own the resource

---

## Common Patterns

### Pattern 1: Create Operation (No Resource Data)
```python
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.XXX,
    action=Action.CREATE,
)
```

### Pattern 2: Update/Action Operation (With Resource Data)
```python
# Load aggregate first
repo = XXXRepository(event_store)
aggregate = await repo.get(xxx_id)

# Then authorize with resource data
await permission_service.authorize(
    actor=actor.to_dict(),
    resource_type=Resource.XXX,
    action=Action.UPDATE,  # or custom action
    resource_data={
        "id": xxx_id,
        "owner_id": aggregate.owner_id,
        "status": aggregate.status,
        # ... other context for ABAC
    },
)
```

### Pattern 3: Client-Only Operations
```python
resource_data={
    "id": deliverable_id,
    "client_id": aggregate.client_id,  # Must match actor.user_id
    "status": "submitted",
}
```

---

## Troubleshooting

### Import Error
```python
# Make sure you have all imports:
from libs.auth import PermissionService, Resource, Action
from services.api_command.deps import get_permission_service_dep
```

### AuthorizationError Not Handled
The PermissionService raises `libs.domain.exceptions.AuthorizationError` which FastAPI automatically converts to 403 HTTP response.

### Role Not Working
Check `deps.py` line 66 - make sure you're using the correct role for testing.

---

## Completion Checklist

After adding authorization to all 3 files:

- [ ] Run the API server: `cd services/api_command && uvicorn main:app --reload`
- [ ] Test with Swagger UI: http://localhost:8000/docs
- [ ] Try creating resources with different roles
- [ ] Verify 403 responses for unauthorized actions
- [ ] Update `V2_GAP_REMEDIATION_PLAN.md` Task 1.4 to "Complete"
- [ ] Commit changes with message: "feat: Add authorization to all command handlers"

---

## Next Steps

Once authorization is complete:
1. **Phase 1 = 100% DONE** ✅
2. **Phase 2 = 100% DONE** ✅
3. **Phase 3 = Testing** (Next paired session)

---

**Estimated Time**: 30-45 minutes
**Difficulty**: Easy (copy-paste pattern)
**Reference**: See `opportunities.py` and `accounts.py` for working examples

Good luck! 🚀
