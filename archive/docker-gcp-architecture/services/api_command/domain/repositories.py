"""Event-sourced repositories for command service aggregates."""

from __future__ import annotations

from libs.domain.aggregate import EventSourcedRepository

from .aggregates.account import AccountAggregate
from .aggregates.opportunity import OpportunityAggregate
from .aggregates.proposal import ProposalAggregate
from .aggregates.project import ProjectAggregate
from .aggregates.invoice import InvoiceAggregate


class AccountRepository(EventSourcedRepository):
    def __init__(self, event_store):
        super().__init__(event_store, AccountAggregate)


class OpportunityRepository(EventSourcedRepository):
    def __init__(self, event_store):
        super().__init__(event_store, OpportunityAggregate)


class ProposalRepository(EventSourcedRepository):
    def __init__(self, event_store):
        super().__init__(event_store, ProposalAggregate)


class ProjectRepository(EventSourcedRepository):
    def __init__(self, event_store):
        super().__init__(event_store, ProjectAggregate)


class InvoiceRepository(EventSourcedRepository):
    def __init__(self, event_store):
        super().__init__(event_store, InvoiceAggregate)


__all__ = [
    "AccountRepository",
    "OpportunityRepository",
    "ProposalRepository",
    "ProjectRepository",
    "InvoiceRepository",
]
