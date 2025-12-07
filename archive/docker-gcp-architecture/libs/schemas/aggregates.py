"""
Aggregate root schemas for Agency OS.

Provides AggregateRoot base class and domain aggregate models
following DDD patterns.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator


class AggregateRoot(BaseModel, ABC):
    """
    Base class for all aggregate roots.

    Aggregates are consistency boundaries that encapsulate
    domain entities and value objects, ensuring invariants
    are maintained.
    """
    id: UUID = Field(default_factory=uuid4, description="Aggregate unique identifier")
    version: int = Field(default=0, ge=0, description="Aggregate version for optimistic locking")
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

    @abstractmethod
    def apply(self, event: dict[str, Any]) -> None:
        """
        Apply an event to update aggregate state.

        Args:
            event: Event data to apply to the aggregate

        This method should be implemented by each aggregate to
        handle its domain events and update internal state accordingly.
        """
        pass

    def increment_version(self) -> None:
        """Increment the aggregate version."""
        self.version += 1
        self.updated_at = datetime.utcnow()

    class Config:
        validate_assignment = True


# Domain Aggregates

class AccountStatus(str, Enum):
    """Account status enumeration."""
    ACTIVE = "active"
    SUSPENDED = "suspended"
    CLOSED = "closed"
    PENDING = "pending"


class Account(AggregateRoot):
    """
    Account aggregate root.

    Represents a customer account in the system, which is the
    primary organizational unit for all business operations.
    """
    account_name: str = Field(..., min_length=1, max_length=255)
    account_type: str = Field(..., description="Type: individual, agency, enterprise")
    status: AccountStatus = Field(default=AccountStatus.PENDING)
    owner_id: UUID
    settings: dict[str, Any] = Field(default_factory=dict)
    billing_info: Optional[dict[str, Any]] = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    def apply(self, event: dict[str, Any]) -> None:
        """Apply account events to update state."""
        event_type = event.get("type", "")

        if event_type == "account.created":
            self.status = AccountStatus.ACTIVE
        elif event_type == "account.suspended":
            self.status = AccountStatus.SUSPENDED
        elif event_type == "account.reactivated":
            self.status = AccountStatus.ACTIVE
        elif event_type == "account.closed":
            self.status = AccountStatus.CLOSED
        elif event_type == "account.updated":
            data = event.get("data", {})
            if "settings" in data:
                self.settings.update(data["settings"])
            if "billing_info" in data:
                self.billing_info = data["billing_info"]

        self.increment_version()


class OpportunityStage(str, Enum):
    """Opportunity stage enumeration."""
    DISCOVERY = "discovery"
    QUALIFICATION = "qualification"
    PROPOSAL = "proposal"
    NEGOTIATION = "negotiation"
    CLOSED_WON = "closed_won"
    CLOSED_LOST = "closed_lost"


class Opportunity(AggregateRoot):
    """
    Opportunity aggregate root.

    Represents a potential business opportunity or deal.
    """
    account_id: UUID
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    client_name: str
    client_contact: dict[str, str] = Field(default_factory=dict)
    estimated_value: Optional[float] = Field(None, ge=0)
    probability: int = Field(default=50, ge=0, le=100)
    stage: OpportunityStage = Field(default=OpportunityStage.DISCOVERY)
    created_by: UUID
    assigned_to: Optional[UUID] = None
    tags: list[str] = Field(default_factory=list)
    custom_fields: dict[str, Any] = Field(default_factory=dict)

    def apply(self, event: dict[str, Any]) -> None:
        """Apply opportunity events to update state."""
        event_type = event.get("type", "")
        data = event.get("data", {})

        if event_type == "opportunity.created":
            pass  # Initial state already set
        elif event_type == "opportunity.stage_changed":
            if "stage" in data:
                self.stage = OpportunityStage(data["stage"])
        elif event_type == "opportunity.assigned":
            if "assigned_to" in data:
                self.assigned_to = data["assigned_to"]
        elif event_type == "opportunity.updated":
            if "probability" in data:
                self.probability = data["probability"]
            if "estimated_value" in data:
                self.estimated_value = data["estimated_value"]

        self.increment_version()


class ProposalStatus(str, Enum):
    """Proposal status enumeration."""
    DRAFT = "draft"
    SHARED = "shared"
    VIEWED = "viewed"
    SIGNED = "signed"
    EXPIRED = "expired"
    WITHDRAWN = "withdrawn"


class Proposal(AggregateRoot):
    """
    Proposal aggregate root.

    Represents a formal proposal sent to a client.
    """
    account_id: UUID
    opportunity_id: UUID
    title: str = Field(..., min_length=1, max_length=500)
    content: str
    scope: list[str] = Field(default_factory=list)
    deliverables: list[dict[str, Any]] = Field(default_factory=list)
    pricing: dict[str, Any] = Field(default_factory=dict)
    status: ProposalStatus = Field(default=ProposalStatus.DRAFT)
    valid_until: Optional[datetime] = None
    drafted_by: UUID
    shared_at: Optional[datetime] = None
    signed_at: Optional[datetime] = None
    signature_data: Optional[dict[str, Any]] = None

    def apply(self, event: dict[str, Any]) -> None:
        """Apply proposal events to update state."""
        event_type = event.get("type", "")
        data = event.get("data", {})

        if event_type == "proposal.drafted":
            self.status = ProposalStatus.DRAFT
        elif event_type == "proposal.shared":
            self.status = ProposalStatus.SHARED
            self.shared_at = data.get("shared_at", datetime.utcnow())
        elif event_type == "proposal.viewed":
            if self.status == ProposalStatus.SHARED:
                self.status = ProposalStatus.VIEWED
        elif event_type == "proposal.signed":
            self.status = ProposalStatus.SIGNED
            self.signed_at = data.get("signed_at", datetime.utcnow())
            self.signature_data = data.get("signature_data")
        elif event_type == "proposal.expired":
            self.status = ProposalStatus.EXPIRED
        elif event_type == "proposal.withdrawn":
            self.status = ProposalStatus.WITHDRAWN

        self.increment_version()


class ContractStatus(str, Enum):
    """Contract status enumeration."""
    ACTIVE = "active"
    COMPLETED = "completed"
    TERMINATED = "terminated"
    SUSPENDED = "suspended"


class Contract(AggregateRoot):
    """
    Contract aggregate root.

    Represents a formal contract issued from a signed proposal.
    """
    account_id: UUID
    proposal_id: UUID
    contract_number: str
    terms: dict[str, Any] = Field(default_factory=dict)
    status: ContractStatus = Field(default=ContractStatus.ACTIVE)
    start_date: datetime
    end_date: Optional[datetime] = None
    value: float = Field(..., ge=0)
    payment_schedule: list[dict[str, Any]] = Field(default_factory=list)
    issued_by: UUID
    issued_at: Optional[datetime] = None
    custom_clauses: list[str] = Field(default_factory=list)

    def apply(self, event: dict[str, Any]) -> None:
        """Apply contract events to update state."""
        event_type = event.get("type", "")
        data = event.get("data", {})

        if event_type == "contract.issued":
            self.status = ContractStatus.ACTIVE
            self.issued_at = data.get("issued_at", datetime.utcnow())
        elif event_type == "contract.completed":
            self.status = ContractStatus.COMPLETED
        elif event_type == "contract.terminated":
            self.status = ContractStatus.TERMINATED
        elif event_type == "contract.suspended":
            self.status = ContractStatus.SUSPENDED
        elif event_type == "contract.reactivated":
            self.status = ContractStatus.ACTIVE

        self.increment_version()


class ProjectStatus(str, Enum):
    """Project status enumeration."""
    PLANNING = "planning"
    IN_PROGRESS = "in_progress"
    ON_HOLD = "on_hold"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class Project(AggregateRoot):
    """
    Project aggregate root.

    Represents an active project being executed under a contract.
    """
    account_id: UUID
    contract_id: UUID
    project_name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    status: ProjectStatus = Field(default=ProjectStatus.PLANNING)
    start_date: datetime
    planned_end_date: Optional[datetime] = None
    actual_end_date: Optional[datetime] = None
    team_members: list[UUID] = Field(default_factory=list)
    milestones: list[dict[str, Any]] = Field(default_factory=list)
    budget: Optional[dict[str, Any]] = None
    actual_costs: float = Field(default=0.0, ge=0)
    progress_percentage: int = Field(default=0, ge=0, le=100)

    def apply(self, event: dict[str, Any]) -> None:
        """Apply project events to update state."""
        event_type = event.get("type", "")
        data = event.get("data", {})

        if event_type == "project.started":
            self.status = ProjectStatus.IN_PROGRESS
        elif event_type == "project.paused":
            self.status = ProjectStatus.ON_HOLD
        elif event_type == "project.resumed":
            self.status = ProjectStatus.IN_PROGRESS
        elif event_type == "project.completed":
            self.status = ProjectStatus.COMPLETED
            self.actual_end_date = data.get("completed_at", datetime.utcnow())
            self.progress_percentage = 100
        elif event_type == "project.cancelled":
            self.status = ProjectStatus.CANCELLED
        elif event_type == "project.progress_updated":
            if "progress_percentage" in data:
                self.progress_percentage = min(100, max(0, data["progress_percentage"]))

        self.increment_version()


class DeliverableStatus(str, Enum):
    """Deliverable status enumeration."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    UNDER_REVIEW = "under_review"
    APPROVED = "approved"
    REJECTED = "rejected"
    REVISED = "revised"


class Deliverable(AggregateRoot):
    """
    Deliverable aggregate root.

    Represents a specific deliverable within a project.
    """
    account_id: UUID
    project_id: UUID
    milestone_id: Optional[UUID] = None
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    status: DeliverableStatus = Field(default=DeliverableStatus.PENDING)
    artifacts: list[dict[str, str]] = Field(default_factory=list)
    submitted_by: Optional[UUID] = None
    submitted_at: Optional[datetime] = None
    approved_by: Optional[UUID] = None
    approved_at: Optional[datetime] = None
    feedback: Optional[str] = None
    rating: Optional[int] = Field(None, ge=1, le=5)
    revision_count: int = Field(default=0, ge=0)

    def apply(self, event: dict[str, Any]) -> None:
        """Apply deliverable events to update state."""
        event_type = event.get("type", "")
        data = event.get("data", {})

        if event_type == "deliverable.created":
            self.status = DeliverableStatus.PENDING
        elif event_type == "deliverable.started":
            self.status = DeliverableStatus.IN_PROGRESS
        elif event_type == "deliverable.submitted":
            self.status = DeliverableStatus.SUBMITTED
            self.submitted_by = data.get("submitted_by")
            self.submitted_at = data.get("submitted_at", datetime.utcnow())
            if "artifacts" in data:
                self.artifacts = data["artifacts"]
        elif event_type == "deliverable.under_review":
            self.status = DeliverableStatus.UNDER_REVIEW
        elif event_type == "deliverable.approved":
            self.status = DeliverableStatus.APPROVED
            self.approved_by = data.get("approved_by")
            self.approved_at = data.get("approved_at", datetime.utcnow())
            self.feedback = data.get("feedback")
            self.rating = data.get("rating")
        elif event_type == "deliverable.rejected":
            self.status = DeliverableStatus.REJECTED
            self.feedback = data.get("feedback")
        elif event_type == "deliverable.revised":
            self.status = DeliverableStatus.REVISED
            self.revision_count += 1

        self.increment_version()


class InvoiceStatus(str, Enum):
    """Invoice status enumeration."""
    DRAFT = "draft"
    ISSUED = "issued"
    SENT = "sent"
    PARTIALLY_PAID = "partially_paid"
    PAID = "paid"
    OVERDUE = "overdue"
    CANCELLED = "cancelled"


class Invoice(AggregateRoot):
    """
    Invoice aggregate root.

    Represents an invoice for services rendered.
    """
    account_id: UUID
    contract_id: UUID
    invoice_number: str
    line_items: list[dict[str, Any]] = Field(default_factory=list)
    subtotal: float = Field(..., ge=0)
    tax: float = Field(default=0.0, ge=0)
    total: float = Field(..., ge=0)
    amount_paid: float = Field(default=0.0, ge=0)
    amount_due: Optional[float] = Field(None, ge=0)
    status: InvoiceStatus = Field(default=InvoiceStatus.DRAFT)
    issued_by: UUID
    issued_at: Optional[datetime] = None
    due_date: Optional[datetime] = None
    paid_at: Optional[datetime] = None
    payment_history: list[dict[str, Any]] = Field(default_factory=list)

    def __init__(self, **data):
        """Initialize invoice with computed amount_due if not provided."""
        if 'amount_due' not in data or data['amount_due'] is None:
            total = data.get('total', 0)
            amount_paid = data.get('amount_paid', 0)
            data['amount_due'] = max(0, total - amount_paid)
        super().__init__(**data)

    def apply(self, event: dict[str, Any]) -> None:
        """Apply invoice events to update state."""
        event_type = event.get("type", "")
        data = event.get("data", {})

        if event_type == "invoice.issued":
            self.status = InvoiceStatus.ISSUED
            self.issued_at = data.get("issued_at", datetime.utcnow())
            self.amount_due = self.total
        elif event_type == "invoice.sent":
            self.status = InvoiceStatus.SENT
        elif event_type == "payment.received":
            payment_amount = data.get("amount", 0)
            self.amount_paid += payment_amount
            self.amount_due = max(0, self.total - self.amount_paid)

            # Update payment history
            payment_record = {
                "amount": payment_amount,
                "received_at": data.get("received_at", datetime.utcnow()),
                "payment_method": data.get("payment_method"),
                "transaction_id": data.get("transaction_id")
            }
            self.payment_history.append(payment_record)

            # Update status
            if self.amount_due <= 0:
                self.status = InvoiceStatus.PAID
                self.paid_at = datetime.utcnow()
            elif self.amount_paid > 0:
                self.status = InvoiceStatus.PARTIALLY_PAID
        elif event_type == "invoice.overdue":
            if self.status not in [InvoiceStatus.PAID, InvoiceStatus.CANCELLED]:
                self.status = InvoiceStatus.OVERDUE
        elif event_type == "invoice.cancelled":
            self.status = InvoiceStatus.CANCELLED

        self.increment_version()
