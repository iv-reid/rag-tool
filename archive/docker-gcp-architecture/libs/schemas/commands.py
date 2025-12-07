"""
Command schemas for Agency OS.

Provides Command base class and domain command models
following CQRS patterns.
"""

from datetime import datetime
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator


class Command(BaseModel):
    """
    Base command class for all domain commands.

    Commands represent intentions to change system state and
    are processed by command handlers.
    """
    command_id: UUID = Field(default_factory=uuid4, description="Unique command identifier")
    actor: dict[str, Any] = Field(..., description="Actor issuing the command (user_id, role)")
    account_id: UUID = Field(..., description="Account context for this command")
    idempotency_key: Optional[str] = Field(None, description="Key for idempotent command processing")
    issued_at: datetime = Field(default_factory=datetime.utcnow, description="Command issuance timestamp")

    @field_validator('actor')
    @classmethod
    def validate_actor(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate actor contains required fields."""
        if 'role' not in v:
            raise ValueError("Actor must include 'role' field")
        if not v['role']:
            raise ValueError("Actor role cannot be empty")
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "command_id": "123e4567-e89b-12d3-a456-426614174000",
                "actor": {
                    "user_id": "123e4567-e89b-12d3-a456-426614174001",
                    "role": "admin"
                },
                "account_id": "123e4567-e89b-12d3-a456-426614174002",
                "idempotency_key": "create-account-acme-20250120",
                "issued_at": "2025-01-20T10:30:00Z"
            }
        }


# Domain Commands

class CreateAccount(Command):
    """Command to create a new account."""
    account_name: str = Field(..., min_length=1, max_length=255)
    account_type: str = Field(..., description="Type: 'individual', 'agency', 'enterprise'")
    owner_id: UUID
    settings: dict[str, Any] = Field(default_factory=dict)
    billing_info: Optional[dict[str, Any]] = None

    @field_validator('account_name')
    @classmethod
    def validate_account_name(cls, v: str) -> str:
        """Validate and normalize account name."""
        if not v.strip():
            raise ValueError("Account name cannot be empty")
        return v.strip()

    @field_validator('account_type')
    @classmethod
    def validate_account_type(cls, v: str) -> str:
        """Validate account type is allowed."""
        allowed = ['individual', 'agency', 'enterprise']
        if v not in allowed:
            raise ValueError(f"Account type must be one of: {', '.join(allowed)}")
        return v


class CreateOpportunity(Command):
    """Command to create a new opportunity."""
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    client_name: str = Field(..., min_length=1)
    client_contact: dict[str, str] = Field(..., description="Client contact information")
    estimated_value: Optional[float] = Field(None, ge=0)
    probability: int = Field(default=50, ge=0, le=100)
    stage: str = Field(default="discovery")
    tags: list[str] = Field(default_factory=list)

    @field_validator('client_contact')
    @classmethod
    def validate_client_contact(cls, v: dict[str, str]) -> dict[str, str]:
        """Validate client contact has required fields."""
        if 'email' not in v and 'phone' not in v:
            raise ValueError("Client contact must include at least email or phone")
        return v


class DraftProposal(Command):
    """Command to draft a new proposal."""
    opportunity_id: UUID
    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1)
    scope: list[str] = Field(default_factory=list)
    deliverables: list[dict[str, Any]] = Field(default_factory=list)
    pricing: dict[str, Any] = Field(..., description="Pricing structure")
    valid_days: int = Field(default=30, gt=0, description="Number of days proposal is valid")
    template_id: Optional[UUID] = None

    @field_validator('pricing')
    @classmethod
    def validate_pricing(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate pricing structure."""
        if not v:
            raise ValueError("Pricing information is required")
        if 'total' not in v:
            raise ValueError("Pricing must include 'total' field")
        if v['total'] <= 0:
            raise ValueError("Total must be greater than zero")
        return v


class ShareProposal(Command):
    """Command to share a proposal with a client."""
    proposal_id: UUID
    recipients: list[str] = Field(..., min_length=1, description="Email addresses")
    message: Optional[str] = Field(None, max_length=2000)
    expiry_days: int = Field(default=30, gt=0, description="Access link expiry in days")
    require_signature: bool = Field(default=True)
    notification_preferences: dict[str, bool] = Field(default_factory=dict)

    @field_validator('recipients')
    @classmethod
    def validate_recipients(cls, v: list[str]) -> list[str]:
        """Validate recipients list."""
        if not v:
            raise ValueError("Must specify at least one recipient")
        # Basic email format validation
        for email in v:
            if '@' not in email:
                raise ValueError(f"Invalid email format: {email}")
        return v


class SignProposal(Command):
    """Command to sign a proposal (typically issued by client)."""
    proposal_id: UUID
    signer_name: str = Field(..., min_length=1)
    signer_email: str = Field(..., description="Signer's email address")
    signature_data: dict[str, Any] = Field(..., description="Digital signature data")
    accepted_terms: bool = Field(..., description="Confirmation of terms acceptance")
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None

    @field_validator('accepted_terms')
    @classmethod
    def validate_acceptance(cls, v: bool) -> bool:
        """Ensure terms are accepted."""
        if not v:
            raise ValueError("Terms must be accepted to sign proposal")
        return v


class IssueContract(Command):
    """Command to issue a contract based on signed proposal."""
    proposal_id: UUID
    contract_number: Optional[str] = None  # Auto-generated if not provided
    terms: dict[str, Any] = Field(..., description="Contract terms and conditions")
    start_date: datetime
    end_date: Optional[datetime] = None
    value: float = Field(..., gt=0)
    payment_schedule: list[dict[str, Any]] = Field(default_factory=list)
    custom_clauses: list[str] = Field(default_factory=list)

    @field_validator('end_date')
    @classmethod
    def validate_dates(cls, v: Optional[datetime], info) -> Optional[datetime]:
        """Validate end date is after start date."""
        if v is not None and 'start_date' in info.data:
            if v <= info.data['start_date']:
                raise ValueError("End date must be after start date")
        return v


class StartProject(Command):
    """Command to start a project from a contract."""
    contract_id: UUID
    project_name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    start_date: datetime
    planned_end_date: Optional[datetime] = None
    team_members: list[UUID] = Field(default_factory=list)
    milestones: list[dict[str, Any]] = Field(default_factory=list)
    budget: Optional[dict[str, Any]] = None
    project_settings: dict[str, Any] = Field(default_factory=dict)

    @field_validator('team_members')
    @classmethod
    def validate_team(cls, v: list[UUID]) -> list[UUID]:
        """Ensure team members list has no duplicates."""
        if len(v) != len(set(v)):
            raise ValueError("Team members list contains duplicates")
        return v


class SubmitDeliverable(Command):
    """Command to submit a deliverable for review."""
    project_id: UUID
    milestone_id: Optional[UUID] = None
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    artifacts: list[dict[str, str]] = Field(
        ...,
        min_length=1,
        description="Deliverable artifacts (files, URLs, etc.)"
    )
    completion_notes: Optional[str] = None
    request_feedback_from: list[UUID] = Field(default_factory=list)

    @field_validator('artifacts')
    @classmethod
    def validate_artifacts(cls, v: list[dict[str, str]]) -> list[dict[str, str]]:
        """Validate artifacts list."""
        if not v:
            raise ValueError("Must include at least one artifact")
        for artifact in v:
            if 'url' not in artifact and 'path' not in artifact:
                raise ValueError("Each artifact must have 'url' or 'path' field")
        return v


class ApproveDeliverable(Command):
    """Command to approve a submitted deliverable."""
    deliverable_id: UUID
    feedback: Optional[str] = Field(None, max_length=2000)
    rating: Optional[int] = Field(None, ge=1, le=5, description="Quality rating 1-5")
    conditions: list[str] = Field(default_factory=list, description="Any conditions or next steps")
    mark_milestone_complete: bool = Field(default=False)

    @field_validator('rating')
    @classmethod
    def validate_rating(cls, v: Optional[int]) -> Optional[int]:
        """Validate rating is in valid range."""
        if v is not None and (v < 1 or v > 5):
            raise ValueError("Rating must be between 1 and 5")
        return v


class IssueInvoice(Command):
    """Command to issue an invoice."""
    contract_id: UUID
    invoice_number: Optional[str] = None  # Auto-generated if not provided
    line_items: list[dict[str, Any]] = Field(..., min_length=1)
    subtotal: float = Field(..., ge=0)
    tax_rate: float = Field(default=0.0, ge=0, le=1)
    tax: float = Field(default=0.0, ge=0)
    total: float = Field(..., ge=0)
    due_days: int = Field(default=30, gt=0, description="Payment due in days")
    payment_terms: Optional[str] = None
    notes: Optional[str] = None

    @field_validator('line_items')
    @classmethod
    def validate_line_items(cls, v: list[dict[str, Any]]) -> list[dict[str, Any]]:
        """Validate line items structure."""
        if not v:
            raise ValueError("Invoice must have at least one line item")
        for item in v:
            if 'description' not in item or 'amount' not in item:
                raise ValueError("Each line item must have 'description' and 'amount'")
            if item['amount'] < 0:
                raise ValueError("Line item amount cannot be negative")
        return v

    @field_validator('total')
    @classmethod
    def validate_total(cls, v: float, info) -> float:
        """Validate total matches subtotal + tax."""
        if 'subtotal' in info.data and 'tax' in info.data:
            expected = info.data['subtotal'] + info.data['tax']
            if abs(v - expected) > 0.01:
                raise ValueError(f"Total {v} does not match subtotal + tax {expected}")
        return v


class RecordPayment(Command):
    """Command to record a payment received."""
    invoice_id: UUID
    amount: float = Field(..., gt=0)
    payment_method: str = Field(..., description="Payment method used")
    transaction_id: Optional[str] = None
    reference_number: Optional[str] = None
    payment_date: Optional[datetime] = None
    notes: Optional[str] = None
    apply_to_balance: bool = Field(default=True)

    @field_validator('payment_method')
    @classmethod
    def validate_payment_method(cls, v: str) -> str:
        """Validate payment method."""
        allowed = ['card', 'bank_transfer', 'check', 'wire', 'cash', 'crypto', 'other']
        if v not in allowed:
            raise ValueError(f"Payment method must be one of: {', '.join(allowed)}")
        return v

    @field_validator('amount')
    @classmethod
    def validate_amount(cls, v: float) -> float:
        """Validate payment amount is positive."""
        if v <= 0:
            raise ValueError("Payment amount must be greater than zero")
        return v
