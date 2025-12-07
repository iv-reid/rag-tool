"""
Agency OS Schemas Library

Provides shared data models for events, commands, and aggregates
used across the Agency OS platform.
"""

from .events import (
    EventEnvelope,
    AccountCreated,
    OpportunityCreated,
    ProposalDrafted,
    ProposalShared,
    ProposalSigned,
    ContractIssued,
    ProjectStarted,
    DeliverableSubmitted,
    DeliverableApproved,
    InvoiceIssued,
    PaymentReceived,
)

from .commands import (
    Command,
    CreateAccount,
    CreateOpportunity,
    DraftProposal,
    ShareProposal,
    SignProposal,
    IssueContract,
    StartProject,
    SubmitDeliverable,
    ApproveDeliverable,
    IssueInvoice,
    RecordPayment,
)

from .aggregates import (
    AggregateRoot,
    Account,
    Opportunity,
    Proposal,
    Contract,
    Project,
    Deliverable,
    Invoice,
)

__version__ = "1.0.0"

__all__ = [
    # Events
    "EventEnvelope",
    "AccountCreated",
    "OpportunityCreated",
    "ProposalDrafted",
    "ProposalShared",
    "ProposalSigned",
    "ContractIssued",
    "ProjectStarted",
    "DeliverableSubmitted",
    "DeliverableApproved",
    "InvoiceIssued",
    "PaymentReceived",
    # Commands
    "Command",
    "CreateAccount",
    "CreateOpportunity",
    "DraftProposal",
    "ShareProposal",
    "SignProposal",
    "IssueContract",
    "StartProject",
    "SubmitDeliverable",
    "ApproveDeliverable",
    "IssueInvoice",
    "RecordPayment",
    # Aggregates
    "AggregateRoot",
    "Account",
    "Opportunity",
    "Proposal",
    "Contract",
    "Project",
    "Deliverable",
    "Invoice",
]
