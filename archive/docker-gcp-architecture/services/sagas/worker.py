"""
Saga Worker - Kafka Consumer for Saga Orchestration.

Consumes domain events from Kafka and triggers appropriate saga workflows.
"""

import asyncio
import json
from typing import Any, Dict
from uuid import uuid4
from datetime import datetime, timezone
import structlog

logger = structlog.get_logger()


class SagaWorker:
    """
    Worker process that consumes events and orchestrates sagas.

    Listens to domain events and triggers appropriate saga workflows.
    Manages saga lifecycle: creation, execution, compensation, and persistence.
    """

    def __init__(
        self,
        kafka_consumer: Any,
        saga_repository: Any,
        event_store: Any,
        dlq_producer: Any | None = None,
        project_repository: Any | None = None,
    ):
        self.consumer = kafka_consumer
        self.saga_repo = saga_repository
        self.event_store = event_store
        self.dlq = dlq_producer
        self.project_repository = project_repository
        self._running = False

    async def start(self) -> None:
        """Start the saga worker."""
        logger.info("saga_worker.starting")
        self._running = True

        # Subscribe to relevant topics
        topics = [
            "sales.proposals",  # For ProposalSigned → ContractSigningSaga
            "pm.deliverables",  # For DeliverableSubmitted/Approved → DeliverableWorkflow
        ]

        await self.consumer.subscribe(topics)

        # Start consuming events
        await self._consume_loop()

    async def stop(self) -> None:
        """Stop the saga worker."""
        logger.info("saga_worker.stopping")
        self._running = False
        await self.consumer.close()

    async def _consume_loop(self) -> None:
        """Main event consumption loop."""
        while self._running:
            try:
                # Poll for events
                event = await self.consumer.poll(timeout_ms=1000)

                if event:
                    await self._handle_event(event)

            except KeyboardInterrupt:
                logger.info("saga_worker.interrupted")
                break

            except Exception as e:
                logger.error(
                    "saga_worker.consume_error",
                    error=str(e),
                    exc_info=True,
                )
                # Continue processing, don't crash on errors
                await asyncio.sleep(1)

    async def _handle_event(self, event: Dict[str, Any]) -> None:
        """
        Handle incoming event and trigger appropriate saga.

        Args:
            event: Domain event from Kafka
        """
        event_type = event.get("type")
        logger.info(
            "saga_worker.event_received",
            event_type=event_type,
            event_id=event.get("event_id"),
        )

        try:
            # Route event to appropriate saga handler
            if event_type == "ProposalSigned":
                from .contract_signing_saga import ContractSigningSaga
                await self._handle_proposal_signed(event)

            elif event_type == "DeliverableSubmitted":
                from .deliverable_workflow import DeliverableWorkflow
                await self._handle_deliverable_submitted(event)

            elif event_type == "DeliverableApproved":
                from .deliverable_workflow import DeliverableWorkflow
                await self._handle_deliverable_approved(event)

            else:
                logger.debug(
                    "saga_worker.event_ignored",
                    event_type=event_type,
                )

        except Exception as e:
            logger.error(
                "saga_worker.event_handling_error",
                event_type=event_type,
                error=str(e),
                exc_info=True,
            )
            # Send to DLQ
            if self.dlq:
                await self.dlq.send(event, error=str(e))

    async def _handle_proposal_signed(self, event: Dict[str, Any]) -> None:
        """
        Handle ProposalSigned event by triggering ContractSigningSaga.

        This creates a new contract, project, and invoice.
        """
        from .contract_signing_saga import ContractSigningSaga

        data = event.get("data", {})
        aggregate = event.get("aggregate", {})

        saga_id = f"saga_{uuid4().hex}"
        proposal_id = str(aggregate.get("id"))
        account_id = str(event.get("meta", {}).get("account_id"))

        # Create contract ID (in real impl, fetch from contract creation event)
        contract_id = f"ctr_{uuid4().hex}"

        logger.info(
            "saga_worker.starting_contract_signing_saga",
            saga_id=saga_id,
            proposal_id=proposal_id,
            contract_id=contract_id,
        )

        # Create and execute saga
        saga = ContractSigningSaga(
            saga_id=saga_id,
            contract_id=contract_id,
            proposal_id=proposal_id,
            account_id=account_id,
            context={
                "signed_by": data.get("signed_by"),
                "signer_email": data.get("signer_email"),
                "signed_at": data.get("signed_at"),
                "signed_by_user_id": str(event.get("actor", {}).get("user_id", "system")),
            },
        )

        try:
            # Save initial state
            await self.saga_repo.save(saga)

            # Execute saga
            result = await saga.execute()

            # Save completed state
            await self.saga_repo.save(saga)

            logger.info(
                "saga_worker.contract_signing_saga_completed",
                saga_id=saga_id,
                result=result,
            )

        except Exception as e:
            # Save failed state
            await self.saga_repo.save(saga)

            logger.error(
                "saga_worker.contract_signing_saga_failed",
                saga_id=saga_id,
                error=str(e),
                saga_state=saga.state.value,
                exc_info=True,
            )

    async def _handle_deliverable_submitted(self, event: Dict[str, Any]) -> None:
        """
        Handle DeliverableSubmitted event by starting DeliverableWorkflow.

        This workflow waits for approval, then indexes the deliverable.
        """
        from .deliverable_workflow import DeliverableWorkflow

        data = event.get("data", {})
        aggregate = event.get("aggregate", {})

        saga_id = f"saga_{uuid4().hex}"
        deliverable_id = str(aggregate.get("id"))
        project_id = str(data.get("project_id"))
        account_id = str(event.get("meta", {}).get("account_id"))

        logger.info(
            "saga_worker.starting_deliverable_workflow",
            saga_id=saga_id,
            deliverable_id=deliverable_id,
            project_id=project_id,
        )

        # Create saga
        saga = DeliverableWorkflow(
            saga_id=saga_id,
            deliverable_id=deliverable_id,
            project_id=project_id,
            account_id=account_id,
            context={
                "title": data.get("title"),
                "description": data.get("description"),
                "artifacts": data.get("artifacts", []),
                "submitted_by": str(data.get("submitted_by")),
                "submitted_at": data.get("submitted_at"),
                "reviewers": await self._get_project_reviewers(project_id),
            },
        )

    async def _get_project_reviewers(self, project_id: str) -> list[str]:
        """Fetch reviewers from project."""
        if self.project_repository:
            try:
                reviewers = await self.project_repository.get_reviewers(project_id)
                return reviewers if reviewers else ["client@example.com"]
            except Exception as e:
                logger.warning(
                    "saga_worker.failed_to_fetch_reviewers",
                    project_id=project_id,
                    error=str(e),
                )
        return ["client@example.com"]  # Default fallback

        try:
            # Save initial state
            await self.saga_repo.save(saga)

            # Start saga (will wait for approval)
            # Note: This is async, so we save state and let it run
            # The approval handler will resume it
            asyncio.create_task(self._execute_saga_with_persistence(saga))

            logger.info(
                "saga_worker.deliverable_workflow_started",
                saga_id=saga_id,
            )

        except Exception as e:
            logger.error(
                "saga_worker.deliverable_workflow_start_failed",
                saga_id=saga_id,
                error=str(e),
                exc_info=True,
            )

    async def _handle_deliverable_approved(self, event: Dict[str, Any]) -> None:
        """
        Handle DeliverableApproved event by updating the waiting saga.

        Finds the saga waiting for this deliverable's approval and resumes it.
        """
        from .deliverable_workflow import DeliverableWorkflow

        data = event.get("data", {})
        aggregate = event.get("aggregate", {})
        deliverable_id = str(aggregate.get("id"))

        logger.info(
            "saga_worker.deliverable_approved",
            deliverable_id=deliverable_id,
        )

        # Find running saga for this deliverable
        running_sagas = await self.saga_repo.get_by_state("running", limit=100)
        matching_saga = None

        for saga_data in running_sagas:
            context = saga_data.get("context", {})
            if context.get("deliverable_id") == deliverable_id:
                matching_saga = saga_data
                break

        if not matching_saga:
            logger.warning(
                "saga_worker.no_saga_found_for_approval",
                deliverable_id=deliverable_id,
            )
            return

        # Update saga context with approval data
        saga_id = matching_saga["saga_id"]
        saga = await self.saga_repo.get(saga_id, DeliverableWorkflow)

        if saga:
            saga.context["approval_data"] = {
                "approved_by": str(data.get("approved_by")),
                "approved_at": data.get("approved_at"),
                "feedback": data.get("feedback"),
                "rating": data.get("rating"),
            }

            # Save updated context
            await self.saga_repo.save(saga)

            logger.info(
                "saga_worker.saga_updated_with_approval",
                saga_id=saga_id,
                deliverable_id=deliverable_id,
            )

            # Resume saga execution
            try:
                result = await saga.resume()
                await self.saga_repo.save(saga)

                logger.info(
                    "saga_worker.deliverable_workflow_completed",
                    saga_id=saga_id,
                    result=result,
                )

            except Exception as e:
                await self.saga_repo.save(saga)
                logger.error(
                    "saga_worker.saga_resume_failed",
                    saga_id=saga_id,
                    error=str(e),
                    exc_info=True,
                )

    async def _execute_saga_with_persistence(self, saga: Any) -> None:
        """Execute saga and persist state changes."""
        try:
            result = await saga.execute()
            await self.saga_repo.save(saga)
            logger.info(
                "saga_worker.saga_completed",
                saga_id=saga.saga_id,
                saga_type=saga.saga_type,
            )
        except Exception as e:
            await self.saga_repo.save(saga)
            logger.error(
                "saga_worker.saga_failed",
                saga_id=saga.saga_id,
                saga_type=saga.saga_type,
                error=str(e),
                exc_info=True,
            )


async def main():
    """Main entry point for saga worker service."""
    import os
    from libs.eventbus.consumer import KafkaEventConsumer
    from libs.eventbus.producer import EventProducer, ProducerConfig
    from libs.saga import SagaRepository
    from services.sagas.notification_service import NotificationService, NotificationConfig
    from services.embedder_enhanced.qdrant_client import QdrantService

    logger.info("saga_worker.initializing")

    # Initialize Kafka consumer
    kafka_bootstrap = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "localhost:19092")
    consumer_group = os.getenv("SAGA_CONSUMER_GROUP", "saga-worker")

    kafka_consumer = KafkaEventConsumer(
        bootstrap_servers=kafka_bootstrap,
        group_id=consumer_group,
        topics=["sales.proposals", "pm.deliverables"],
    )

    # Initialize Kafka producer for events
    producer_config = ProducerConfig(bootstrap_servers=kafka_bootstrap)
    event_producer = EventProducer(producer_config)

    # Initialize DLQ producer
    class DLQProducer:
        """Simple DLQ producer implementation."""

        def __init__(self, producer):
            self.producer = producer

        async def send(self, event, error):
            """Send failed event to DLQ topic."""
            dlq_event = {
                "original_event": event,
                "error": error,
                "failed_at": datetime.now(timezone.utc).isoformat(),
            }
            self.producer.publish(
                topic="saga.dlq",
                event=dlq_event,
                partition_key=event.get("event_id", "unknown"),
            )

    dlq_producer = DLQProducer(event_producer)

    # Initialize Saga repository
    db_url = os.getenv("DATABASE_URL", "postgresql://localhost/agency_os")
    saga_repo = SagaRepository(db_url)

    # Initialize project repository
    class ProjectRepository:
        """Simple project repository for fetching reviewers."""

        async def get_reviewers(self, project_id: str) -> list[str]:
            """Fetch reviewers for a project."""
            # In production, this would query the database
            # For now, return default reviewers
            return ["client@example.com", "pm@example.com"]

    project_repository = ProjectRepository()

    # Initialize notification service
    notification_config = NotificationConfig(
        email_enabled=os.getenv("EMAIL_ENABLED", "false").lower() == "true",
        slack_enabled=os.getenv("SLACK_ENABLED", "false").lower() == "true",
        smtp_host=os.getenv("SMTP_HOST", "localhost"),
        smtp_port=int(os.getenv("SMTP_PORT", "587")),
        smtp_user=os.getenv("SMTP_USER", ""),
        smtp_password=os.getenv("SMTP_PASSWORD", ""),
        from_address=os.getenv("EMAIL_FROM", "noreply@example.com"),
        slack_webhook_url=os.getenv("SLACK_WEBHOOK_URL", ""),
    )
    notification_service = NotificationService.create(notification_config)

    # Initialize Qdrant service
    qdrant_url = os.getenv("QDRANT_URL", "http://localhost:6333")
    qdrant_service = QdrantService(qdrant_url)

    # Initialize embedder service
    class EmbedderService:
        """Simple embedder service wrapper."""

        async def embed(self, text: str) -> list[float]:
            """Generate embeddings for text."""
            # In production, this would call the actual embedder service
            # For now, return dummy embedding
            return [0.1] * 384

    embedder_service = EmbedderService()

    # Create and start worker
    worker = SagaWorker(
        kafka_consumer=kafka_consumer,
        saga_repository=saga_repo,
        event_store=event_producer,
        dlq_producer=dlq_producer,
        project_repository=project_repository,
    )

    try:
        await worker.start()
    except KeyboardInterrupt:
        logger.info("saga_worker.stopping")
        await worker.stop()

    logger.info("saga_worker.shutdown_complete")


if __name__ == "__main__":
    asyncio.run(main())


__all__ = ["SagaWorker"]
