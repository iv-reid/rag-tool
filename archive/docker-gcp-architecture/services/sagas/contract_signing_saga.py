"""
Contract Signing Saga.

Orchestrates the multi-step workflow triggered when a contract is signed:
1. Create project from contract
2. Issue initial invoice
3. Notify team members
4. Update opportunity status to 'won'

On failure, compensates by:
- Canceling created project
- Voiding issued invoice
- Sending cancellation notifications
"""

from datetime import datetime, timezone, timedelta
from typing import Any, Dict
from uuid import UUID, uuid4
import structlog

from libs.saga import SagaStateMachine, SagaStep

logger = structlog.get_logger()


class ContractSigningSaga(SagaStateMachine):
    """
    Saga for handling contract signing workflow.

    Triggered by: ProposalSigned event
    Produces: ProjectStarted, InvoiceIssued, NotificationSent events
    """

    def __init__(
        self,
        saga_id: str,
        contract_id: str,
        proposal_id: str,
        account_id: str,
        context: Dict[str, Any] | None = None,
        event_producer: Any | None = None,
        notification_service: Any | None = None,
        proposal_repository: Any | None = None,
    ):
        super().__init__(
            saga_id=saga_id,
            saga_type="contract_signing",
            context=context or {},
            timeout_seconds=300,  # 5 minutes total timeout
        )

        # Store identifiers in context
        self.context.update({
            "contract_id": contract_id,
            "proposal_id": proposal_id,
            "account_id": account_id,
        })

        # Store dependencies
        self.event_producer = event_producer
        self.notification_service = notification_service
        self.proposal_repository = proposal_repository

        # Define saga steps
        self.add_step(
            SagaStep(
                name="create_project",
                action=self._create_project,
                compensation=self._cancel_project,
                timeout_seconds=30,
                max_retries=3,
            )
        )

        self.add_step(
            SagaStep(
                name="issue_invoice",
                action=self._issue_invoice,
                compensation=self._void_invoice,
                timeout_seconds=30,
                max_retries=3,
            )
        )

        self.add_step(
            SagaStep(
                name="notify_team",
                action=self._notify_team,
                compensation=self._send_cancellation_notice,
                timeout_seconds=20,
                max_retries=2,
            )
        )

        self.add_step(
            SagaStep(
                name="update_opportunity",
                action=self._update_opportunity_status,
                compensation=None,  # No compensation needed for status update
                timeout_seconds=10,
                max_retries=2,
            )
        )

    async def _create_project(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Create project from signed contract."""
        logger.info(
            "contract_signing_saga.create_project",
            saga_id=self.saga_id,
            contract_id=ctx["contract_id"],
        )

        # In a real implementation, this would:
        # 1. Fetch contract details from event store
        # 2. Create ProjectStarted event
        # 3. Publish to Kafka topic 'pm.projects'

        project_id = f"prj_{uuid4().hex}"

        # Simulate project creation
        project_data = {
            "project_id": project_id,
            "contract_id": ctx["contract_id"],
            "account_id": ctx["account_id"],
            "project_name": f"Project for Contract {ctx['contract_id'][:8]}",
            "description": "Auto-generated from contract signing",
            "start_date": datetime.now(timezone.utc).isoformat(),
            "planned_end_date": (datetime.now(timezone.utc) + timedelta(days=90)).isoformat(),
            "team_members": [],
            "milestones": [],
            "started_by": ctx.get("signed_by_user_id", "system"),
        }

        # Publish ProjectStarted event to Kafka
        if self.event_producer:
            event = {
                "event_id": str(uuid4()),
                "type": "ProjectStarted",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "aggregate": {
                    "type": "project",
                    "id": project_id,
                    "version": 1,
                },
                "actor": {
                    "user_id": ctx.get("signed_by_user_id"),
                    "role": "system",
                },
                "data": project_data,
                "meta": {
                    "account_id": ctx["account_id"],
                    "correlation_id": self.saga_id,
                    "privacy": "internal",
                },
            }
            self.event_producer.publish(
                topic="pm.projects",
                event=event,
                partition_key=project_id,
            )

        logger.info(
            "contract_signing_saga.project_created",
            project_id=project_id,
            saga_id=self.saga_id,
        )

        return {"project_id": project_id, "project_data": project_data}

    async def _cancel_project(self, ctx: Dict[str, Any]) -> None:
        """Compensation: Cancel the created project."""
        project_id = ctx.get("create_project", {}).get("project_id")
        if not project_id:
            logger.warning(
                "contract_signing_saga.no_project_to_cancel",
                saga_id=self.saga_id,
            )
            return

        logger.info(
            "contract_signing_saga.canceling_project",
            project_id=project_id,
            saga_id=self.saga_id,
        )

        # Publish ProjectCanceled event
        if self.event_producer:
            event = {
                "event_id": str(uuid4()),
                "type": "ProjectCanceled",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "aggregate": {
                    "type": "project",
                    "id": project_id,
                    "version": 2,
                },
                "actor": {
                    "user_id": None,
                    "role": "system",
                },
                "data": {
                    "project_id": project_id,
                    "reason": "saga_compensation",
                    "canceled_at": datetime.now(timezone.utc).isoformat(),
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
                partition_key=project_id,
            )

    async def _issue_invoice(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Issue initial invoice for the project."""
        project_id = ctx.get("create_project", {}).get("project_id")
        if not project_id:
            raise ValueError("Cannot issue invoice without project_id")

        logger.info(
            "contract_signing_saga.issuing_invoice",
            saga_id=self.saga_id,
            project_id=project_id,
        )

        invoice_id = f"inv_{uuid4().hex}"

        # Simulate invoice creation
        invoice_data = {
            "invoice_id": invoice_id,
            "contract_id": ctx["contract_id"],
            "account_id": ctx["account_id"],
            "invoice_number": f"INV-{datetime.now().strftime('%Y%m%d')}-{invoice_id[:6].upper()}",
            "line_items": [
                {
                    "description": "Initial project fee",
                    "quantity": 1,
                    "unit_price": 5000.00,
                    "total": 5000.00,
                }
            ],
            "subtotal": 5000.00,
            "tax": 500.00,
            "total": 5500.00,
            "due_date": (datetime.now(timezone.utc) + timedelta(days=30)).isoformat(),
            "issued_by": ctx.get("signed_by_user_id", "system"),
            "issued_at": datetime.now(timezone.utc).isoformat(),
        }

        # Publish InvoiceIssued event to Kafka
        if self.event_producer:
            event = {
                "event_id": str(uuid4()),
                "type": "InvoiceIssued",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "aggregate": {
                    "type": "invoice",
                    "id": invoice_id,
                    "version": 1,
                },
                "actor": {
                    "user_id": ctx.get("signed_by_user_id"),
                    "role": "system",
                },
                "data": invoice_data,
                "meta": {
                    "account_id": ctx["account_id"],
                    "correlation_id": self.saga_id,
                    "privacy": "internal",
                },
            }
            self.event_producer.publish(
                topic="finance.invoices",
                event=event,
                partition_key=invoice_id,
            )

        logger.info(
            "contract_signing_saga.invoice_issued",
            invoice_id=invoice_id,
            saga_id=self.saga_id,
        )

        return {"invoice_id": invoice_id, "invoice_data": invoice_data}

    async def _void_invoice(self, ctx: Dict[str, Any]) -> None:
        """Compensation: Void the issued invoice."""
        invoice_id = ctx.get("issue_invoice", {}).get("invoice_id")
        if not invoice_id:
            logger.warning(
                "contract_signing_saga.no_invoice_to_void",
                saga_id=self.saga_id,
            )
            return

        logger.info(
            "contract_signing_saga.voiding_invoice",
            invoice_id=invoice_id,
            saga_id=self.saga_id,
        )

        # Publish InvoiceVoided event
        if self.event_producer:
            event = {
                "event_id": str(uuid4()),
                "type": "InvoiceVoided",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "aggregate": {
                    "type": "invoice",
                    "id": invoice_id,
                    "version": 2,
                },
                "actor": {
                    "user_id": None,
                    "role": "system",
                },
                "data": {
                    "invoice_id": invoice_id,
                    "reason": "saga_compensation",
                    "voided_at": datetime.now(timezone.utc).isoformat(),
                },
                "meta": {
                    "account_id": ctx["account_id"],
                    "correlation_id": self.saga_id,
                    "privacy": "internal",
                },
            }
            self.event_producer.publish(
                topic="finance.invoices",
                event=event,
                partition_key=invoice_id,
            )

    async def _notify_team(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Send notifications to team members."""
        project_id = ctx.get("create_project", {}).get("project_id")

        logger.info(
            "contract_signing_saga.notifying_team",
            saga_id=self.saga_id,
            project_id=project_id,
        )

        # Simulate notification
        notification_data = {
            "notification_id": f"ntf_{uuid4().hex}",
            "type": "project_started",
            "recipients": ["team@example.com", "pm@example.com"],
            "subject": f"New Project Started: {project_id}",
            "message": f"A new project has been created from contract {ctx['contract_id']}",
            "sent_at": datetime.now(timezone.utc).isoformat(),
        }

        # Send actual notifications (email, Slack, etc.)
        if self.notification_service:
            await self.notification_service.send(notification_data)

        logger.info(
            "contract_signing_saga.team_notified",
            saga_id=self.saga_id,
        )

        return notification_data

    async def _send_cancellation_notice(self, ctx: Dict[str, Any]) -> None:
        """Compensation: Send cancellation notice."""
        logger.info(
            "contract_signing_saga.sending_cancellation",
            saga_id=self.saga_id,
        )

        # Send cancellation notification
        if self.notification_service:
            notification_data = {
                "notification_id": f"ntf_{uuid4().hex}",
                "type": "project_canceled",
                "recipients": ["team@example.com", "pm@example.com"],
                "subject": "Project Creation Canceled",
                "message": "Project creation was rolled back due to an error during contract processing",
                "sent_at": datetime.now(timezone.utc).isoformat(),
            }
            await self.notification_service.send(notification_data)

    async def _update_opportunity_status(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Update opportunity status to 'won'."""
        logger.info(
            "contract_signing_saga.updating_opportunity",
            saga_id=self.saga_id,
            proposal_id=ctx["proposal_id"],
        )

        # Fetch opportunity_id from proposal
        if not self.proposal_repository:
            raise ValueError("proposal_repository is required to update opportunity status")

        proposal = await self.proposal_repository.get_by_id(ctx["proposal_id"])
        if not proposal or "opportunity_id" not in proposal:
            raise ValueError(f"opportunity_id not found in proposal {ctx['proposal_id']}")

        opportunity_id = proposal["opportunity_id"]

        # Publish OpportunityStageChanged event with stage='won'
        if self.event_producer:
            event = {
                "event_id": str(uuid4()),
                "type": "OpportunityStageChanged",
                "occurred_at": datetime.now(timezone.utc).isoformat(),
                "aggregate": {
                    "type": "opportunity",
                    "id": opportunity_id,
                    "version": proposal.get("version", 1) + 1,
                },
                "actor": {
                    "user_id": ctx.get("signed_by_user_id"),
                    "role": "system",
                },
                "data": {
                    "opportunity_id": opportunity_id,
                    "stage": "won",
                    "previous_stage": proposal.get("stage", "proposal"),
                    "changed_at": datetime.now(timezone.utc).isoformat(),
                    "reason": "contract_signed",
                    "contract_id": ctx["contract_id"],
                },
                "meta": {
                    "account_id": ctx["account_id"],
                    "correlation_id": self.saga_id,
                    "privacy": "internal",
                },
            }
            self.event_producer.publish(
                topic="sales.opportunities",
                event=event,
                partition_key=opportunity_id,
            )

        logger.info(
            "contract_signing_saga.opportunity_updated",
            saga_id=self.saga_id,
            opportunity_id=opportunity_id,
        )

        return {"status": "updated", "opportunity_id": opportunity_id}


__all__ = ["ContractSigningSaga"]
