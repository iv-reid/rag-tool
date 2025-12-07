"""Project aggregate persistence and deliverable workflow tests."""

from datetime import datetime

import pytest

from services.api_command.domain.aggregates.project import ProjectAggregate
from services.api_command.domain.exceptions import DeliverableStateError
from libs.domain.exceptions import DomainValidationError
from services.api_command.domain.repositories import ProjectRepository


def _start_project(actor: dict[str, str], project_id: str) -> ProjectAggregate:
    project = ProjectAggregate.start(
        project_id,
        opportunity_id="opp-1",
        name="Website",
        start_date=datetime(2025, 1, 1),
        end_date=datetime(2025, 3, 1),
        client_id=actor["client_id"],
        account_id=actor["account_id"],
        actor=actor,
        correlation_id=None,
    )
    return project


@pytest.mark.asyncio
async def test_submit_and_approve_deliverable(event_store, actor_factory):
    repo = ProjectRepository(event_store)
    actor = actor_factory("pm")

    project = _start_project(actor, "proj-1")
    await repo.save(project)

    loaded = await repo.get("proj-1")
    deliverable_id = loaded.submit_deliverable(
        milestone_id="mile-1",
        title="Homepage",
        artifact_uri="s3://example",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(loaded)

    loaded = await repo.get("proj-1")
    loaded.approve_deliverable(
        deliverable_id,
        comment="Looks good",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(loaded)

    assert loaded.deliverables[deliverable_id].status == "Approved"


@pytest.mark.asyncio
async def test_approve_missing_deliverable_raises(event_store, actor_factory):
    repo = ProjectRepository(event_store)
    actor = actor_factory("pm")

    project = _start_project(actor, "proj-2")
    await repo.save(project)

    loaded = await repo.get("proj-2")
    with pytest.raises(DeliverableStateError):
        loaded.approve_deliverable(
            "missing",
            comment=None,
            actor=actor,
            correlation_id=None,
        )


@pytest.mark.asyncio
async def test_approve_only_once(event_store, actor_factory):
    repo = ProjectRepository(event_store)
    actor = actor_factory("pm")

    project = _start_project(actor, "proj-3")
    await repo.save(project)

    loaded = await repo.get("proj-3")
    deliverable_id = loaded.submit_deliverable(
        milestone_id="mile-1",
        title="Homepage",
        artifact_uri="s3://example",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(loaded)

    loaded = await repo.get("proj-3")
    loaded.approve_deliverable(
        deliverable_id,
        comment="Approved",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(loaded)

    with pytest.raises(DeliverableStateError):
        loaded.approve_deliverable(
            deliverable_id,
            comment="Second approval",
            actor=actor,
            correlation_id=None,
        )


def test_start_project_validates_dates(actor_factory):
    actor = actor_factory("pm")

    with pytest.raises(DomainValidationError):
        ProjectAggregate.start(
            "proj-invalid",
            opportunity_id="opp-1",
            name="Website",
            start_date=datetime(2025, 5, 1),
            end_date=datetime(2025, 4, 30),
            client_id=actor["client_id"],
            account_id=actor["account_id"],
            actor=actor,
            correlation_id=None,
        )


@pytest.mark.asyncio
async def test_progress_snapshot_counts(event_store, actor_factory):
    repo = ProjectRepository(event_store)
    actor = actor_factory("pm")

    project = _start_project(actor, "proj-progress")
    await repo.save(project)

    loaded = await repo.get("proj-progress")
    d1 = loaded.submit_deliverable(
        milestone_id="m1",
        title="Homepage",
        artifact_uri="s3://example",
        actor=actor,
        correlation_id=None,
    )
    d2 = loaded.submit_deliverable(
        milestone_id="m2",
        title="Dashboard",
        artifact_uri="s3://example",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(loaded)

    loaded = await repo.get("proj-progress")
    loaded.approve_deliverable(
        d1,
        comment="Looks good",
        actor=actor,
        correlation_id=None,
    )
    await repo.save(loaded)

    metrics = loaded.progress_snapshot()
    assert metrics["total_deliverables"] == 2
    assert metrics["approved_deliverables"] == 1
    assert metrics["pending_deliverables"] == 1
    assert metrics["completion_percentage"] == 50.0
