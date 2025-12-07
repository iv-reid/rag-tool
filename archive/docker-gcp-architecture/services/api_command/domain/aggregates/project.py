"""Project aggregate managing milestones and deliverables."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Dict

from libs.domain.aggregate import AggregateRoot
from libs.domain.value_objects import DateRange
from libs.domain.exceptions import DomainValidationError

from ..exceptions import DeliverableStateError


@dataclass
class DeliverableState:
    deliverable_id: str
    project_id: str
    title: str
    status: str
    submitted_at: datetime | None = None
    approved_at: datetime | None = None


class ProjectAggregate(AggregateRoot):
    aggregate_type = "Project"

    def __init__(self, aggregate_id: str, version: int = 0) -> None:
        super().__init__(aggregate_id, version)
        self.opportunity_id: str | None = None
        self.name: str | None = None
        self.timeline: DateRange | None = None
        self.client_id: str | None = None
        self.account_id: str | None = None
        self.deliverables: Dict[str, DeliverableState] = {}

    @classmethod
    def start(
        cls,
        project_id: str,
        *,
        opportunity_id: str,
        name: str,
        start_date: datetime,
        end_date: datetime,
        client_id: str | None,
        account_id: str | None,
        actor: dict,
        correlation_id: str | None,
    ) -> "ProjectAggregate":
        if end_date < start_date:
            raise DomainValidationError("Project end date cannot precede start date")

        aggregate = cls(project_id)
        meta = {
            "account_id": account_id,
            "client_id": client_id,
            "privacy": "client_scoped",
            "correlation_id": correlation_id or aggregate._generate_correlation(),
            "causation_id": None,
        }

        aggregate._raise_event(
            event_type="ProjectStarted",
            data={
                "project_id": project_id,
                "opportunity_id": opportunity_id,
                "name": name,
                "start_date": start_date.date().isoformat(),
                "end_date": end_date.date().isoformat(),
            },
            meta=meta,
            actor=actor,
            topic="pm.projects",
        )
        return aggregate

    def submit_deliverable(
        self,
        *,
        milestone_id: str,
        title: str,
        artifact_uri: str,
        actor: dict,
        correlation_id: str | None,
    ) -> str:
        deliverable_id = f"deliv_{uuid.uuid4().hex[:12]}"
        meta = {
            "account_id": self.account_id,
            "client_id": self.client_id,
            "privacy": "client_scoped",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="DeliverableSubmitted",
            data={
                "deliverable_id": deliverable_id,
                "project_id": self.id,
                "milestone_id": milestone_id,
                "title": title,
                "artifact_uri": artifact_uri,
                "submitted_at": datetime.utcnow().isoformat() + "Z",
            },
            meta=meta,
            actor=actor,
            topic="pm.deliverables",
        )
        return deliverable_id

    def approve_deliverable(
        self,
        deliverable_id: str,
        *,
        comment: str | None,
        actor: dict,
        correlation_id: str | None,
    ) -> None:
        deliverable = self.deliverables.get(deliverable_id)
        if not deliverable:
            raise DeliverableStateError("Deliverable not found for approval")
        if deliverable.status != "Submitted":
            raise DeliverableStateError("Only submitted deliverables can be approved")

        meta = {
            "account_id": self.account_id,
            "client_id": self.client_id,
            "privacy": "client_scoped",
            "correlation_id": correlation_id or self._generate_correlation(),
            "causation_id": None,
        }

        self._raise_event(
            event_type="DeliverableApproved",
            data={
                "deliverable_id": deliverable_id,
                "comment": comment,
                "approved_at": datetime.utcnow().isoformat() + "Z",
            },
            meta=meta,
            actor=actor,
            topic="pm.deliverables",
        )

    def _apply_project_started(self, event: dict) -> None:
        data = event["data"]
        self.opportunity_id = data["opportunity_id"]
        self.name = data["name"]
        self.account_id = event["meta"].get("account_id")
        self.client_id = event["meta"].get("client_id")
        self.timeline = DateRange(
            datetime.fromisoformat(data["start_date"]).date(),
            datetime.fromisoformat(data["end_date"]).date(),
        )

    def _apply_deliverable_submitted(self, event: dict) -> None:
        data = event["data"]
        deliverable = DeliverableState(
            deliverable_id=data["deliverable_id"],
            project_id=data["project_id"],
            title=data["title"],
            status="Submitted",
            submitted_at=datetime.fromisoformat(data["submitted_at"].replace("Z", "+00:00")),
        )
        self.deliverables[deliverable.deliverable_id] = deliverable

    def _apply_deliverable_approved(self, event: dict) -> None:
        deliverable_id = event["data"]["deliverable_id"]
        deliverable = self.deliverables.get(deliverable_id)
        if deliverable:
            deliverable.status = "Approved"
            deliverable.approved_at = datetime.fromisoformat(
                event["data"]["approved_at"].replace("Z", "+00:00")
            )

    def progress_snapshot(self) -> dict[str, int | float]:
        """Return a snapshot of deliverable progress metrics."""
        total = len(self.deliverables)
        approved = sum(1 for d in self.deliverables.values() if d.status == "Approved")
        pending = total - approved
        completion = (approved / total * 100.0) if total else 0.0

        return {
            "total_deliverables": total,
            "approved_deliverables": approved,
            "pending_deliverables": pending,
            "completion_percentage": round(completion, 2),
        }
