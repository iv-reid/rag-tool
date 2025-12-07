# Agency OS Schemas Library

A comprehensive schemas library providing shared data models for events, commands, and aggregates across the Agency OS platform. Built with Pydantic v2 for robust validation and type safety.

## Overview

This library implements Domain-Driven Design (DDD) and Event Sourcing patterns, providing:

- **Event Envelope**: Base structure for all domain events with metadata, tracing, and audit support
- **Domain Events**: Pre-defined events for the agency workflow lifecycle
- **Commands**: CQRS-style command objects for state changes
- **Aggregates**: Domain aggregate roots following DDD patterns

## Installation

```bash
pip install -e .
```

Or install from requirements:

```bash
pip install -r requirements.txt
```

## Features

### Event Envelope

The `EventEnvelope` provides a standardized wrapper for all domain events:

```python
from schemas import EventEnvelope, AggregateInfo, ActorInfo, EventMeta
from uuid import uuid4

event = EventEnvelope(
    type="account.created",
    aggregate=AggregateInfo(
        type="account",
        id=uuid4(),
        version=1
    ),
    actor=ActorInfo(
        user_id=uuid4(),
        role="admin"
    ),
    data={
        "account_name": "Acme Corp",
        "account_type": "enterprise"
    },
    meta=EventMeta(
        account_id=uuid4(),
        client_id="web-app",
        privacy="internal"
    )
)
```

### Domain Events

11 pre-configured domain events covering the complete agency workflow:

1. **AccountCreated** - New account registration
2. **OpportunityCreated** - New business opportunity
3. **ProposalDrafted** - Proposal creation
4. **ProposalShared** - Proposal sent to client
5. **ProposalSigned** - Client signature received
6. **ContractIssued** - Contract generation
7. **ProjectStarted** - Project kickoff
8. **DeliverableSubmitted** - Work submission
9. **DeliverableApproved** - Work acceptance
10. **InvoiceIssued** - Invoice creation
11. **PaymentReceived** - Payment recording

Example usage:

```python
from schemas import ProposalDrafted
from uuid import uuid4
from datetime import datetime, timedelta

proposal_event = ProposalDrafted(
    proposal_id=uuid4(),
    opportunity_id=uuid4(),
    account_id=uuid4(),
    title="Website Redesign Proposal",
    content="...",
    scope=["Design", "Development", "Testing"],
    deliverables=[
        {"name": "Wireframes", "deadline": "Week 2"},
        {"name": "Final Design", "deadline": "Week 6"}
    ],
    pricing={
        "total": 50000.00,
        "currency": "USD",
        "breakdown": {...}
    },
    valid_until=datetime.utcnow() + timedelta(days=30),
    drafted_by=uuid4()
)
```

### Commands

CQRS-style commands for state changes, with built-in validation:

```python
from schemas import DraftProposal
from uuid import uuid4

command = DraftProposal(
    actor={"user_id": str(uuid4()), "role": "sales"},
    account_id=uuid4(),
    opportunity_id=uuid4(),
    title="Website Redesign",
    content="Complete redesign of corporate website",
    pricing={"total": 50000.00},
    valid_days=30
)
```

Available commands:
- CreateAccount
- CreateOpportunity
- DraftProposal
- ShareProposal
- SignProposal
- IssueContract
- StartProject
- SubmitDeliverable
- ApproveDeliverable
- IssueInvoice
- RecordPayment

### Aggregates

Domain aggregate roots with event sourcing support:

```python
from schemas import Proposal, ProposalStatus
from uuid import uuid4

proposal = Proposal(
    account_id=uuid4(),
    opportunity_id=uuid4(),
    title="Website Redesign",
    content="...",
    pricing={"total": 50000.00},
    drafted_by=uuid4()
)

# Apply an event to update state
event = {
    "type": "proposal.shared",
    "data": {"shared_at": "2025-01-20T10:30:00Z"}
}
proposal.apply(event)

assert proposal.status == ProposalStatus.SHARED
assert proposal.version == 1
```

Available aggregates:
- Account
- Opportunity
- Proposal
- Contract
- Project
- Deliverable
- Invoice

## Validation Rules

All models include comprehensive validation:

### Events
- Required fields enforcement
- Email format validation (where applicable)
- Date range validation (end dates after start dates)
- Numeric constraints (non-negative amounts, percentages 0-100)
- Total calculation verification (subtotal + tax = total)

### Commands
- Idempotency key support
- Actor information validation
- Business rule enforcement (e.g., terms must be accepted to sign)
- Referential integrity checks

### Aggregates
- State transition validation
- Version management for optimistic locking
- Automatic timestamp updates
- Domain invariant enforcement

## Privacy Levels

Events support four privacy levels via the `PrivacyLevel` enum:

- `PUBLIC` - Publicly shareable data
- `INTERNAL` - Internal use only
- `CONFIDENTIAL` - Sensitive business data
- `RESTRICTED` - Highly restricted access

## Type Safety

Full type hints throughout for IDE support and static analysis:

```python
from schemas import EventEnvelope, Command, AggregateRoot
from typing import List
from uuid import UUID

def process_events(events: List[EventEnvelope]) -> None:
    for event in events:
        print(f"Processing {event.type} for {event.aggregate.type}")

def handle_command(cmd: Command) -> UUID:
    return cmd.command_id
```

## Development

### Running Tests

```bash
pytest tests/ -v --cov=schemas
```

### Code Quality

```bash
# Format code
black schemas/
isort schemas/

# Type checking
mypy schemas/

# Linting
ruff check schemas/
```

## Architecture

This library follows:

- **Domain-Driven Design (DDD)**: Aggregates, entities, value objects
- **Event Sourcing**: Events as source of truth
- **CQRS**: Separation of commands and queries
- **Clean Architecture**: Framework-independent domain models

## Dependencies

- `pydantic>=2.5.0` - Data validation and settings
- `pydantic-settings>=2.5.0` - Extended settings management

## License

MIT License - see LICENSE file for details

## Contributing

1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## Version

Current version: 1.0.0

## Support

For issues and questions, please open a GitHub issue or contact the Agency OS team.
