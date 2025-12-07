"""Saga state machine implementation for orchestrating multi-step workflows."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, Dict, List, Optional
from uuid import uuid4

from .exceptions import SagaCompensationError, SagaStateError, SagaTimeoutError


class SagaState(str, Enum):
    """Saga execution states."""
    STARTED = "started"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    COMPENSATING = "compensating"
    COMPENSATED = "compensated"
    TIMED_OUT = "timed_out"


@dataclass
class CompensationAction:
    """Compensation action to undo a completed step."""
    step_name: str
    action: Callable[..., Any]
    context: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SagaStep:
    """A single step in a saga workflow."""
    name: str
    action: Callable[..., Any]
    compensation: Optional[Callable[..., Any]] = None
    timeout_seconds: Optional[int] = None
    retry_count: int = 0
    max_retries: int = 3


class SagaStateMachine:
    """
    Base class for saga orchestration using state machine pattern.

    A saga is a long-running workflow composed of multiple steps.
    Each step can succeed, fail, or timeout. On failure, the saga
    executes compensation actions to undo completed steps.

    Usage:
        class MyWorkflow(SagaStateMachine):
            def __init__(self, saga_id: str):
                super().__init__(saga_id, "my_workflow")
                self.add_step(
                    SagaStep(
                        name="create_resource",
                        action=self._create_resource,
                        compensation=self._delete_resource
                    )
                )

            async def _create_resource(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
                # Create resource logic
                return {"resource_id": "123"}

            async def _delete_resource(self, ctx: Dict[str, Any]) -> None:
                # Delete resource logic
                pass
    """

    def __init__(
        self,
        saga_id: str,
        saga_type: str,
        context: Optional[Dict[str, Any]] = None,
        timeout_seconds: Optional[int] = None,
    ):
        self.saga_id = saga_id
        self.saga_type = saga_type
        self.state = SagaState.STARTED
        self.context = context or {}
        self.steps: List[SagaStep] = []
        self.completed_steps: List[str] = []
        self.current_step: Optional[str] = None
        self.error: Optional[str] = None
        self.started_at = datetime.now(timezone.utc)
        self.completed_at: Optional[datetime] = None
        self.timeout_seconds = timeout_seconds
        self._compensation_actions: List[CompensationAction] = []

    def add_step(self, step: SagaStep) -> None:
        """Add a step to the saga workflow."""
        self.steps.append(step)

    async def execute(self) -> Dict[str, Any]:
        """
        Execute the saga workflow.

        Returns:
            Dict containing saga execution result and context.

        Raises:
            SagaStateError: If saga is not in STARTED state.
            SagaTimeoutError: If saga execution exceeds timeout.
            SagaCompensationError: If compensation fails.
        """
        if self.state != SagaState.STARTED:
            raise SagaStateError(
                f"Cannot execute saga in state {self.state}. Must be STARTED."
            )

        self.state = SagaState.RUNNING

        try:
            # Execute all steps in order
            for step in self.steps:
                await self._execute_step(step)

            # All steps completed successfully
            self.state = SagaState.COMPLETED
            self.completed_at = datetime.now(timezone.utc)
            return {
                "saga_id": self.saga_id,
                "state": self.state.value,
                "context": self.context,
            }

        except SagaTimeoutError as e:
            self.state = SagaState.TIMED_OUT
            self.error = str(e)
            await self._compensate()
            raise

        except Exception as e:
            self.state = SagaState.FAILED
            self.error = str(e)
            await self._compensate()
            raise

    async def _execute_step(self, step: SagaStep) -> None:
        """Execute a single saga step with retry logic."""
        self.current_step = step.name

        for attempt in range(step.max_retries + 1):
            try:
                # Apply timeout if specified
                if step.timeout_seconds:
                    result = await asyncio.wait_for(
                        step.action(self.context),
                        timeout=step.timeout_seconds,
                    )
                else:
                    result = await step.action(self.context)

                # Update context with step result
                if result:
                    self.context[step.name] = result

                # Mark step as completed
                self.completed_steps.append(step.name)

                # Store compensation action if defined
                if step.compensation:
                    self._compensation_actions.append(
                        CompensationAction(
                            step_name=step.name,
                            action=step.compensation,
                            context=self.context.copy(),
                        )
                    )

                # Step succeeded, break retry loop
                break

            except asyncio.TimeoutError:
                if attempt == step.max_retries:
                    raise SagaTimeoutError(
                        f"Step '{step.name}' timed out after {step.timeout_seconds}s"
                    )
                # Retry on timeout
                step.retry_count = attempt + 1
                await asyncio.sleep(min(2**attempt, 10))  # Exponential backoff

            except Exception as e:
                if attempt == step.max_retries:
                    raise SagaStateError(
                        f"Step '{step.name}' failed after {attempt + 1} attempts: {str(e)}"
                    )
                # Retry on failure
                step.retry_count = attempt + 1
                await asyncio.sleep(min(2**attempt, 10))  # Exponential backoff

    async def _compensate(self) -> None:
        """Execute compensation actions in reverse order."""
        if not self._compensation_actions:
            return

        self.state = SagaState.COMPENSATING
        compensation_errors: List[str] = []

        # Execute compensations in reverse order (LIFO)
        for compensation in reversed(self._compensation_actions):
            try:
                await compensation.action(compensation.context)
            except Exception as e:
                error_msg = f"Compensation for '{compensation.step_name}' failed: {str(e)}"
                compensation_errors.append(error_msg)

        if compensation_errors:
            self.state = SagaState.FAILED
            raise SagaCompensationError(
                f"Saga compensation failed: {'; '.join(compensation_errors)}"
            )

        self.state = SagaState.COMPENSATED
        self.completed_at = datetime.now(timezone.utc)

    def to_dict(self) -> Dict[str, Any]:
        """Serialize saga state to dictionary."""
        return {
            "saga_id": self.saga_id,
            "saga_type": self.saga_type,
            "state": self.state.value,
            "context": self.context,
            "completed_steps": self.completed_steps,
            "current_step": self.current_step,
            "error": self.error,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "SagaStateMachine":
        """Deserialize saga state from dictionary."""
        saga = cls(
            saga_id=data["saga_id"],
            saga_type=data["saga_type"],
            context=data.get("context", {}),
        )
        saga.state = SagaState(data["state"])
        saga.completed_steps = data.get("completed_steps", [])
        saga.current_step = data.get("current_step")
        saga.error = data.get("error")
        saga.started_at = datetime.fromisoformat(data["started_at"])
        if data.get("completed_at"):
            saga.completed_at = datetime.fromisoformat(data["completed_at"])
        return saga

    async def resume(self) -> Dict[str, Any]:
        """Resume saga execution from current state."""
        if self.state not in (SagaState.RUNNING, SagaState.FAILED):
            raise SagaStateError(
                f"Cannot resume saga in state {self.state}. Must be RUNNING or FAILED."
            )

        # Find the step to resume from
        if self.current_step:
            resume_index = next(
                (i for i, step in enumerate(self.steps) if step.name == self.current_step),
                0,
            )
        else:
            resume_index = len(self.completed_steps)

        # Reset state to running
        self.state = SagaState.RUNNING
        self.error = None

        try:
            # Execute remaining steps
            for step in self.steps[resume_index:]:
                await self._execute_step(step)

            self.state = SagaState.COMPLETED
            self.completed_at = datetime.now(timezone.utc)
            return self.to_dict()

        except Exception as e:
            self.state = SagaState.FAILED
            self.error = str(e)
            await self._compensate()
            raise


__all__ = [
    "SagaState",
    "SagaStateMachine",
    "SagaStep",
    "CompensationAction",
]
