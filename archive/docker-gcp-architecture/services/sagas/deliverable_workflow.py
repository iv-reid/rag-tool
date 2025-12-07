"""
Deliverable Workflow Saga.

Orchestrates the multi-step workflow for deliverable approval:
1. Notify reviewers when deliverable is submitted
2. Wait for approval event (external trigger)
3. Update project progress/milestones
4. Index deliverable content in Qdrant vector store
5. Send completion notification

On failure, compensates by:
- Sending error notifications
- Removing from vector index (if indexed)
- Rolling back project progress
"""

from datetime import datetime, timezone
from typing import Any, Dict
from uuid import UUID, uuid4
import structlog

from libs.saga import SagaStateMachine, SagaStep

logger = structlog.get_logger()


class DeliverableWorkflow(SagaStateMachine):
    """
    Saga for handling deliverable submission and approval workflow.

    Triggered by: DeliverableSubmitted event
    Waits for: DeliverableApproved event
    Produces: NotificationSent, ProjectProgressUpdated, VectorIndexed events
    """

    def __init__(
        self,
        saga_id: str,
        deliverable_id: str,
        project_id: str,
        account_id: str,
        context: Dict[str, Any] | None = None,
        event_producer: Any | None = None,
        notification_service: Any | None = None,
        qdrant_service: Any | None = None,
        embedder_service: Any | None = None,
    ):
        super().__init__(
            saga_id=saga_id,
            saga_type="deliverable_workflow",
            context=context or {},
            timeout_seconds=3600,  # 1 hour timeout (includes waiting for approval)
        )

        # Store identifiers in context
        self.context.update({
            "deliverable_id": deliverable_id,
            "project_id": project_id,
            "account_id": account_id,
        })

        # Store dependencies
        self.event_producer = event_producer
        self.notification_service = notification_service
        self.qdrant_service = qdrant_service
        self.embedder_service = embedder_service

        # Define saga steps
        self.add_step(
            SagaStep(
                name="notify_reviewers",
                action=self._notify_reviewers,
                compensation=self._send_error_notification,
                timeout_seconds=20,
                max_retries=2,
            )
        )

        self.add_step(
            SagaStep(
                name="wait_for_approval",
                action=self._wait_for_approval,
                compensation=None,  # No compensation for waiting
                timeout_seconds=3300,  # 55 minutes (most of the saga timeout)
                max_retries=0,  # Don't retry waiting
            )
        )

        self.add_step(
            SagaStep(
                name="update_project_progress",
                action=self._update_project_progress,
                compensation=self._rollback_project_progress,
                timeout_seconds=30,
                max_retries=3,
            )
        )

        self.add_step(
            SagaStep(
                name="index_in_qdrant",
                action=self._index_in_qdrant,
                compensation=self._remove_from_index,
                timeout_seconds=60,
                max_retries=3,
            )
        )

        self.add_step(
            SagaStep(
                name="send_completion_notification",
                action=self._send_completion_notification,
                compensation=None,  # No compensation for notifications
                timeout_seconds=20,
                max_retries=2,
            )
        )

    async def _notify_reviewers(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Send notification to reviewers that deliverable is ready."""
        logger.info(
            "deliverable_workflow.notifying_reviewers",
            saga_id=self.saga_id,
            deliverable_id=ctx["deliverable_id"],
        )

        # Simulate reviewer notification
        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "deliverable_submitted",
            "recipients": ctx.get("reviewers", ["client@example.com"]),
            "subject": f"Deliverable Ready for Review: {ctx['deliverable_id'][:8]}",
            "message": "A new deliverable has been submitted and is ready for your review",
            "deliverable_url": f"/projects/{ctx['project_id']}/deliverables/{ctx['deliverable_id']}",
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }

        # Send actual notifications
        if self.notification_service:
            await self.notification_service.send(notification_data)

        logger.info(
            "deliverable_workflow.reviewers_notified",
            saga_id=self.saga_id,
        )

        return notification_data

    async def _send_error_notification(self, ctx: Dict[str, Any]) -> None:
        """Compensation: Send error notification."""
        logger.info(
            "deliverable_workflow.sending_error_notification",
            saga_id=self.saga_id,
        )

        # Send error notification
        if self.notification_service:
            notification_data = {
                "notification_id": f"ntf_{uuid4().hex}",
                "type": "deliverable_workflow_failed",
                "recipients": ctx.get("stakeholders", ["pm@example.com"]),
                "subject": "Deliverable Workflow Failed",
                "message": f"Deliverable workflow failed for {ctx.get('deliverable_id')}",
                "sent_at": datetime.now(timezone.utc).isoformat(),
            }
            await self.notification_service.send(notification_data)

    async def _wait_for_approval(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """
        Wait for deliverable approval.

        In practice, this would poll the saga repository or wait for
        an event to update the saga context with approval data.
        """
        logger.info(
            "deliverable_workflow.waiting_for_approval",
            saga_id=self.saga_id,
            deliverable_id=ctx["deliverable_id"],
        )

        approval_data = ctx.get("approval_data")
        if not approval_data:
            logger.error(
                "deliverable_workflow.approval_missing",
                saga_id=self.saga_id,
                deliverable_id=ctx["deliverable_id"],
            )
            raise RuntimeError("Approval data not available for deliverable workflow")

        logger.info(
            "deliverable_workflow.approval_received",
            saga_id=self.saga_id,
        )

        return approval_data

    async def _update_project_progress(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Update project progress based on approved deliverable."""
        logger.info(
            "deliverable_workflow.updating_project_progress",
            saga_id=self.saga_id,
            project_id=ctx["project_id"],
        )

        # Calculate progress (simplified)
        progress_update = {
            "project_id": ctx["project_id"],
            "deliverable_id": ctx["deliverable_id"],
            "completion_percentage": ctx.get("completion_percentage", 25),
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }

        # Publish ProjectProgressUpdated event
        if self.event_producer:
            event = {
                "event_id": str(uuid4()),
                "type": "ProjectProgressUpdated",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "aggregate": {
                    "type": "project",
                    "id": ctx["project_id"],
                    "version": 1,
                },
                "actor": {
                    "user_id": None,
                    "role": "system",
                },
                "data": progress_update,
                "meta": {
                    "account_id": ctx["account_id"],
                    "correlation_id": self.saga_id,
                    "privacy": "internal",
                },
            }
            self.event_producer.publish(
                topic="pm.projects",
                event=event,
                partition_key=ctx["project_id"],
            )

        logger.info(
            "deliverable_workflow.project_progress_updated",
            saga_id=self.saga_id,
            progress=progress_update["completion_percentage"],
        )

        return progress_update

    async def _rollback_project_progress(self, ctx: Dict[str, Any]) -> None:
        """Compensation: Rollback project progress update."""
        logger.info(
            "deliverable_workflow.rolling_back_progress",
            saga_id=self.saga_id,
        )

        # Publish ProjectProgressRolledBack event
        if self.event_producer:
            event = {
                "event_id": str(uuid4()),
                "type": "ProjectProgressRolledBack",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "aggregate": {
                    "type": "project",
                    "id": ctx["project_id"],
                    "version": 2,
                },
                "actor": {
                    "user_id": None,
                    "role": "system",
                },
                "data": {
                    "project_id": ctx["project_id"],
                    "reason": "saga_compensation",
                    "rolled_back_at": datetime.now(timezone.utc).isoformat(),
                },
                "meta": {
                    "account_id": ctx["account_id"],
                    "correlation_id": self.saga_id,
                    "privacy": "internal",
                },
            }
            self.event_producer.publish(
                topic="pm.projects",
                event=event,
                partition_key=ctx["project_id"],
            )

    async def _index_in_qdrant(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Index deliverable content in Qdrant vector store for RAG."""
        logger.info(
            "deliverable_workflow.indexing_in_qdrant",
            saga_id=self.saga_id,
            deliverable_id=ctx["deliverable_id"],
        )

        # Get deliverable content
        deliverable_content = ctx.get("deliverable_content", {
            "title": ctx.get("title", "Deliverable"),
            "description": ctx.get("description", ""),
            "artifacts": ctx.get("artifacts", []),
        })

        # Extract text content and generate embeddings
        content_text = f"{deliverable_content['title']} {deliverable_content['description']}"

        vector_id = f"vec_{uuid4().hex}"
        index_data = {
            "vector_id": vector_id,
            "deliverable_id": ctx["deliverable_id"],
            "project_id": ctx["project_id"],
            "account_id": ctx["account_id"],
            "indexed_at": datetime.now(timezone.utc).isoformat(),
            "collection": "deliverables",
        }

        # Index in Qdrant
        if self.qdrant_service and self.embedder_service:
            # Generate embedding
            embedding = await self.embedder_service.embed(content_text)

            # Prepare metadata payload
            payload = {
                "deliverable_id": ctx["deliverable_id"],
                "project_id": ctx["project_id"],
                "account_id": ctx["account_id"],
                "title": deliverable_content["title"],
                "description": deliverable_content["description"],
                "indexed_at": index_data["indexed_at"],
            }

            # Upsert to Qdrant
            await self.qdrant_service.upsert_point(
                collection_name="deliverables",
                point_id=vector_id,
                vector=embedding,
                payload=payload,
            )

        logger.info(
            "deliverable_workflow.indexed_in_qdrant",
            saga_id=self.saga_id,
            vector_id=vector_id,
        )

        return index_data

    async def _remove_from_index(self, ctx: Dict[str, Any]) -> None:
        """Compensation: Remove deliverable from vector index."""
        index_data = ctx.get("index_in_qdrant", {})
        vector_id = index_data.get("vector_id")

        if not vector_id:
            logger.warning(
                "deliverable_workflow.no_vector_to_remove",
                saga_id=self.saga_id,
            )
            return

        logger.info(
            "deliverable_workflow.removing_from_index",
            saga_id=self.saga_id,
            vector_id=vector_id,
        )

        # Remove from Qdrant
        if self.qdrant_service:
            await self.qdrant_service.delete_points(
                collection_name="deliverables",
                point_ids=[vector_id],
            )

    async def _send_completion_notification(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Send completion notification to stakeholders."""
        logger.info(
            "deliverable_workflow.sending_completion_notification",
            saga_id=self.saga_id,
        )

        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "deliverable_completed",
            "recipients": ctx.get("stakeholders", ["pm@example.com", "team@example.com"]),
            "subject": f"Deliverable Approved and Indexed: {ctx['deliverable_id'][:8]}",
            "message": "The deliverable has been approved and is now searchable in the knowledge base",
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }

        # Send notification
        if self.notification_service:
            await self.notification_service.send(notification_data)

        logger.info(
            "deliverable_workflow.completion_notification_sent",
            saga_id=self.saga_id,
        )

        return notification_data


__all__ = ["DeliverableWorkflow"]
