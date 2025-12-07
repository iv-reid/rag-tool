"""
Event schemas for Agency OS.

Provides EventEnvelope base class and domain event models
following event sourcing patterns.
"""

import html
import re
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from uuid import UUID, uuid4

from pydantic import BaseModel, Field, field_validator


def sanitize_string(value: str, allow_newlines: bool = False) -> str:
    """
    Sanitize string input to prevent XSS attacks.

    Removes/escapes HTML tags, script content, and dangerous characters.

    Args:
        value: Input string to sanitize
        allow_newlines: Whether to preserve newlines (for multi-line content)

    Returns:
        Sanitized string safe for storage and display
    """
    if not value:
        return value

    # Remove any script tags and their content
    value = re.sub(r'<script[^>]*>.*?</script>', '', value, flags=re.IGNORECASE | re.DOTALL)

    # Remove any event handlers (onclick, onerror, etc.)
    value = re.sub(r'\bon\w+\s*=\s*["\']?[^"\'>\s]*["\']?', '', value, flags=re.IGNORECASE)

    # Remove javascript: protocol
    value = re.sub(r'javascript:', '', value, flags=re.IGNORECASE)

    # Escape HTML entities
    value = html.escape(value)

    # Remove excessive whitespace but preserve single spaces (and newlines if allowed)
    if allow_newlines:
        value = re.sub(r'[ \t]+', ' ', value)  # Multiple spaces/tabs -> single space
    else:
        value = re.sub(r'\s+', ' ', value)  # All whitespace -> single space

    return value.strip()


class PrivacyLevel(str, Enum):
    """Privacy level for events."""
    PUBLIC = "public"
    INTERNAL = "internal"
    CONFIDENTIAL = "confidential"
    RESTRICTED = "restricted"


class AggregateInfo(BaseModel):
    """Aggregate identity information."""
    type: str = Field(..., description="Aggregate type (e.g., 'account', 'proposal')")
    id: UUID = Field(..., description="Aggregate unique identifier")
    version: int = Field(..., ge=0, description="Aggregate version number")


class ActorInfo(BaseModel):
    """Actor (user/system) information."""
    user_id: Optional[UUID] = Field(None, description="User identifier if human actor")
    role: str = Field(..., description="Role of the actor (e.g., 'admin', 'client', 'system')")

    @field_validator('role')
    @classmethod
    def validate_role(cls, v: str) -> str:
        """Validate role is not empty."""
        if not v or not v.strip():
            raise ValueError("Role cannot be empty")
        return v.strip()


class EventMeta(BaseModel):
    """Event metadata."""
    account_id: UUID = Field(..., description="Account this event belongs to")
    client_id: Optional[str] = Field(None, description="Client application identifier")
    privacy: PrivacyLevel = Field(default=PrivacyLevel.RESTRICTED, description="Privacy level (default: RESTRICTED)")
    correlation_id: UUID = Field(default_factory=uuid4, description="Correlation ID for tracing")
    causation_id: Optional[UUID] = Field(None, description="ID of event that caused this event")

    @field_validator('client_id')
    @classmethod
    def validate_client_id(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize client_id to prevent XSS."""
        if v is None:
            return v
        # Client ID should be alphanumeric with dashes/underscores only
        sanitized = re.sub(r'[^a-zA-Z0-9_-]', '', v)
        if not sanitized:
            raise ValueError("Client ID must contain alphanumeric characters, dashes, or underscores")
        return sanitized[:100]  # Limit length


class EventEnvelope(BaseModel):
    """
    Base event envelope for all domain events.

    Wraps domain event data with metadata for event sourcing,
    tracing, and audit purposes.
    """
    event_id: UUID = Field(default_factory=uuid4, description="Unique event identifier")
    type: str = Field(..., description="Event type identifier")
    occurred_at: datetime = Field(default_factory=datetime.utcnow, description="Event occurrence timestamp")
    aggregate: AggregateInfo = Field(..., description="Aggregate this event affects")
    actor: ActorInfo = Field(..., description="Actor who triggered this event")
    data: dict[str, Any] = Field(default_factory=dict, description="Event-specific data")
    meta: EventMeta = Field(..., description="Event metadata")

    @field_validator('type')
    @classmethod
    def validate_type(cls, v: str) -> str:
        """Validate event type is not empty."""
        if not v or not v.strip():
            raise ValueError("Event type cannot be empty")
        return v.strip()

    @field_validator('data')
    @classmethod
    def validate_data(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate event data for XSS."""
        import json

        # Check size
        serialized = json.dumps(v)
        if len(serialized) > 1_000_000:  # 1MB
            raise ValueError("Event data too large")

        # Check for XSS patterns
        def check_xss(obj):
            if isinstance(obj, str):
                dangerous = [r'<script', r'javascript:', r'onerror=', r'onclick=']
                for pattern in dangerous:
                    if re.search(pattern, obj, re.IGNORECASE):
                        raise ValueError("Potential XSS detected in event data")
            elif isinstance(obj, dict):
                for value in obj.values():
                    check_xss(value)
            elif isinstance(obj, list):
                for item in obj:
                    check_xss(item)

        check_xss(v)
        return v

    class Config:
        json_schema_extra = {
            "example": {
                "event_id": "123e4567-e89b-12d3-a456-426614174000",
                "type": "account.created",
                "occurred_at": "2025-01-20T10:30:00Z",
                "aggregate": {
                    "type": "account",
                    "id": "123e4567-e89b-12d3-a456-426614174001",
                    "version": 1
                },
                "actor": {
                    "user_id": "123e4567-e89b-12d3-a456-426614174002",
                    "role": "admin"
                },
                "data": {
                    "account_name": "Acme Corp",
                    "account_type": "enterprise"
                },
                "meta": {
                    "account_id": "123e4567-e89b-12d3-a456-426614174001",
                    "client_id": "web-app",
                    "privacy": "internal",
                    "correlation_id": "123e4567-e89b-12d3-a456-426614174003",
                    "causation_id": None
                }
            }
        }


# Domain Events

class AccountCreated(BaseModel):
    """Account creation event data."""
    account_id: UUID
    account_name: str = Field(..., min_length=1, max_length=255)
    account_type: str = Field(..., description="Type: 'individual', 'agency', 'enterprise'")
    owner_id: UUID
    settings: dict[str, Any] = Field(default_factory=dict)

    @field_validator('account_name')
    @classmethod
    def validate_account_name(cls, v: str) -> str:
        """Validate and sanitize account name to prevent XSS."""
        if not v.strip():
            raise ValueError("Account name cannot be empty")
        return sanitize_string(v)[:255]

    @field_validator('account_type')
    @classmethod
    def validate_account_type(cls, v: str) -> str:
        """Validate account type is one of allowed values."""
        allowed = ['individual', 'agency', 'enterprise']
        if v.lower() not in allowed:
            raise ValueError(f"Account type must be one of: {', '.join(allowed)}")
        return v.lower()


class OpportunityCreated(BaseModel):
    """Opportunity creation event data."""
    opportunity_id: UUID
    account_id: UUID
    title: str = Field(..., min_length=1, max_length=500)
    description: Optional[str] = None
    client_name: str = Field(..., min_length=1)
    estimated_value: Optional[float] = Field(None, ge=0)
    probability: int = Field(..., ge=0, le=100, description="Win probability percentage")
    stage: str = Field(default="discovery")
    created_by: UUID

    @field_validator('title')
    @classmethod
    def validate_title(cls, v: str) -> str:
        """Sanitize title to prevent XSS."""
        return sanitize_string(v)[:500]

    @field_validator('description')
    @classmethod
    def validate_description(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize description to prevent XSS."""
        if v is None:
            return v
        return sanitize_string(v, allow_newlines=True)[:2000]

    @field_validator('client_name')
    @classmethod
    def validate_client_name(cls, v: str) -> str:
        """Sanitize client name to prevent XSS."""
        return sanitize_string(v)[:255]

    @field_validator('estimated_value')
    @classmethod
    def validate_value(cls, v: Optional[float]) -> Optional[float]:
        """Validate estimated value is non-negative."""
        if v is not None and v < 0:
            raise ValueError("Estimated value cannot be negative")
        return v


class ProposalDrafted(BaseModel):
    """Proposal drafted event data."""
    proposal_id: UUID
    opportunity_id: UUID
    account_id: UUID
    title: str = Field(..., min_length=1, max_length=500)
    content: str = Field(..., min_length=1)
    scope: list[str] = Field(default_factory=list)
    deliverables: list[dict[str, Any]] = Field(default_factory=list)
    pricing: dict[str, Any] = Field(..., description="Pricing structure and amounts")
    valid_until: datetime
    drafted_by: UUID

    @field_validator('title')
    @classmethod
    def validate_title(cls, v: str) -> str:
        """Sanitize title to prevent XSS."""
        return sanitize_string(v)[:500]

    @field_validator('content')
    @classmethod
    def validate_content(cls, v: str) -> str:
        """Sanitize content to prevent XSS (allows newlines for formatting)."""
        return sanitize_string(v, allow_newlines=True)[:50000]

    @field_validator('pricing')
    @classmethod
    def validate_pricing(cls, v: dict[str, Any]) -> dict[str, Any]:
        """Validate pricing contains required fields."""
        if not v:
            raise ValueError("Pricing information is required")
        if 'total' not in v:
            raise ValueError("Pricing must include 'total' field")
        return v


class ProposalShared(BaseModel):
    """Proposal shared with client event data."""
    proposal_id: UUID
    account_id: UUID
    shared_with: list[str] = Field(..., min_length=1, description="Email addresses")
    message: Optional[str] = None
    shared_by: UUID
    shared_at: datetime = Field(default_factory=datetime.utcnow)
    access_url: str = Field(..., description="Secure access URL for the proposal")

    @field_validator('message')
    @classmethod
    def validate_message(cls, v: Optional[str]) -> Optional[str]:
        """Sanitize message to prevent XSS."""
        if v is None:
            return v
        return sanitize_string(v, allow_newlines=True)[:1000]

    @field_validator('shared_with')
    @classmethod
    def validate_emails(cls, v: list[str]) -> list[str]:
        """Validate email list is not empty."""
        if not v:
            raise ValueError("Must share with at least one recipient")
        return v


class ProposalSigned(BaseModel):
    """Proposal signed by client event data."""
    proposal_id: UUID
    account_id: UUID
    signed_by: str = Field(..., description="Signer name")
    signer_email: str = Field(..., description="Signer email address")
    signed_at: datetime = Field(default_factory=datetime.utcnow)
    signature_data: dict[str, Any] = Field(..., description="Digital signature information")
    ip_address: Optional[str] = None


class ContractIssued(BaseModel):
    """Contract issued event data."""
    contract_id: UUID
    proposal_id: UUID
    account_id: UUID
    contract_number: str = Field(..., min_length=1)
    terms: dict[str, Any] = Field(..., description="Contract terms and conditions")
    start_date: datetime
    end_date: Optional[datetime] = None
    value: float = Field(..., ge=0)
    issued_by: UUID

    @field_validator('end_date')
    @classmethod
    def validate_dates(cls, v: Optional[datetime], info) -> Optional[datetime]:
        """Validate end date is after start date."""
        if v is not None and 'start_date' in info.data:
            if v <= info.data['start_date']:
                raise ValueError("End date must be after start date")
        return v


class ProjectStarted(BaseModel):
    """Project started event data."""
    project_id: UUID
    contract_id: UUID
    account_id: UUID
    project_name: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    start_date: datetime
    planned_end_date: Optional[datetime] = None
    team_members: list[UUID] = Field(default_factory=list)
    milestones: list[dict[str, Any]] = Field(default_factory=list)
    started_by: UUID


class DeliverableSubmitted(BaseModel):
    """Deliverable submitted for review event data."""
    deliverable_id: UUID
    project_id: UUID
    account_id: UUID
    title: str = Field(..., min_length=1, max_length=255)
    description: Optional[str] = None
    artifacts: list[dict[str, str]] = Field(default_factory=list, description="URLs/references to deliverable artifacts")
    submitted_by: UUID
    submitted_at: datetime = Field(default_factory=datetime.utcnow)
    notes: Optional[str] = None


class DeliverableApproved(BaseModel):
    """Deliverable approved event data."""
    deliverable_id: UUID
    project_id: UUID
    account_id: UUID
    approved_by: UUID
    approved_at: datetime = Field(default_factory=datetime.utcnow)
    feedback: Optional[str] = None
    rating: Optional[int] = Field(None, ge=1, le=5, description="Quality rating 1-5")


class InvoiceIssued(BaseModel):
    """Invoice issued event data."""
    invoice_id: UUID
    contract_id: UUID
    account_id: UUID
    invoice_number: str = Field(..., min_length=1)
    line_items: list[dict[str, Any]] = Field(..., min_length=1)
    subtotal: float = Field(..., ge=0)
    tax: float = Field(default=0.0, ge=0)
    total: float = Field(..., ge=0)
    due_date: datetime
    issued_by: UUID
    issued_at: datetime = Field(default_factory=datetime.utcnow)

    @field_validator('total')
    @classmethod
    def validate_total(cls, v: float, info) -> float:
        """Validate total matches subtotal + tax."""
        if 'subtotal' in info.data and 'tax' in info.data:
            expected = info.data['subtotal'] + info.data['tax']
            if abs(v - expected) > 0.01:  # Allow for floating point precision
                raise ValueError(f"Total {v} does not match subtotal + tax {expected}")
        return v


class PaymentReceived(BaseModel):
    """Payment received event data."""
    payment_id: UUID
    invoice_id: UUID
    account_id: UUID
    amount: float = Field(..., gt=0)
    payment_method: str = Field(..., description="Payment method: 'card', 'bank_transfer', 'check', etc.")
    transaction_id: Optional[str] = None
    received_at: datetime = Field(default_factory=datetime.utcnow)
    recorded_by: UUID
    notes: Optional[str] = None

    @field_validator('payment_method')
    @classmethod
    def validate_payment_method(cls, v: str) -> str:
        """Validate payment method is not empty."""
        if not v or not v.strip():
            raise ValueError("Payment method cannot be empty")
        return v.strip()
