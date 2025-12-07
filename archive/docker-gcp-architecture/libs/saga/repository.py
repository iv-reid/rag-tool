"""Saga repository for persisting saga state in Materialize."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Type
from uuid import UUID

from .exceptions import SagaError
from .state_machine import SagaState, SagaStateMachine


class SagaRepository:
    """
    Repository for persisting and retrieving saga state.

    Stores saga state in Materialize for durability and crash recovery.
    """

    def __init__(self, db_connection: Any):
        """
        Initialize saga repository.

        Args:
            db_connection: Database connection (psycopg2 or asyncpg)
        """
        self.db = db_connection

    async def save(self, saga: SagaStateMachine) -> None:
        """
        Save saga state to database.

        Args:
            saga: Saga instance to persist
        """
        saga_data = saga.to_dict()

        query = """
            INSERT INTO saga_state (
                saga_id,
                saga_type,
                state,
                context,
                completed_steps,
                current_step,
                error,
                started_at,
                completed_at,
                updated_at
            ) VALUES (
                $1, $2, $3, $4::jsonb, $5, $6, $7, $8, $9, $10
            )
            ON CONFLICT (saga_id) DO UPDATE SET
                state = EXCLUDED.state,
                context = EXCLUDED.context,
                completed_steps = EXCLUDED.completed_steps,
                current_step = EXCLUDED.current_step,
                error = EXCLUDED.error,
                completed_at = EXCLUDED.completed_at,
                updated_at = EXCLUDED.updated_at
        """

        await self.db.execute(
            query,
            saga_data["saga_id"],
            saga_data["saga_type"],
            saga_data["state"],
            saga_data["context"],
            saga_data["completed_steps"],
            saga_data["current_step"],
            saga_data["error"],
            saga_data["started_at"],
            saga_data["completed_at"],
            datetime.now(timezone.utc).isoformat(),
        )

    async def get(
        self, saga_id: str, saga_class: Type[SagaStateMachine]
    ) -> Optional[SagaStateMachine]:
        """
        Retrieve saga by ID.

        Args:
            saga_id: Unique saga identifier
            saga_class: Saga class to instantiate

        Returns:
            Saga instance or None if not found
        """
        query = """
            SELECT
                saga_id,
                saga_type,
                state,
                context,
                completed_steps,
                current_step,
                error,
                started_at,
                completed_at
            FROM saga_state
            WHERE saga_id = $1
        """

        row = await self.db.fetchrow(query, saga_id)
        if not row:
            return None

        data = {
            "saga_id": row["saga_id"],
            "saga_type": row["saga_type"],
            "state": row["state"],
            "context": row["context"] or {},
            "completed_steps": row["completed_steps"] or [],
            "current_step": row["current_step"],
            "error": row["error"],
            "started_at": row["started_at"],
            "completed_at": row["completed_at"],
        }

        return saga_class.from_dict(data)

    async def get_by_state(
        self, state: SagaState, limit: int = 100
    ) -> List[Dict[str, Any]]:
        """
        Get sagas in a specific state.

        Args:
            state: Saga state to filter by
            limit: Maximum number of sagas to return

        Returns:
            List of saga state dictionaries
        """
        query = """
            SELECT
                saga_id,
                saga_type,
                state,
                context,
                completed_steps,
                current_step,
                error,
                started_at,
                completed_at
            FROM saga_state
            WHERE state = $1
            ORDER BY started_at ASC
            LIMIT $2
        """

        rows = await self.db.fetch(query, state.value, limit)
        return [dict(row) for row in rows]

    async def get_timed_out_sagas(
        self, timeout_minutes: int = 30
    ) -> List[Dict[str, Any]]:
        """
        Get sagas that have timed out.

        Args:
            timeout_minutes: Timeout threshold in minutes

        Returns:
            List of timed out saga state dictionaries
        """
        query = """
            SELECT
                saga_id,
                saga_type,
                state,
                context,
                completed_steps,
                current_step,
                error,
                started_at,
                completed_at
            FROM saga_state
            WHERE state = 'running'
              AND started_at < NOW() - INTERVAL '{} minutes'
            ORDER BY started_at ASC
        """.format(timeout_minutes)

        rows = await self.db.fetch(query)
        return [dict(row) for row in rows]

    async def delete(self, saga_id: str) -> None:
        """
        Delete saga from database.

        Args:
            saga_id: Unique saga identifier
        """
        query = "DELETE FROM saga_state WHERE saga_id = $1"
        await self.db.execute(query, saga_id)

    async def cleanup_completed(self, days: int = 7) -> int:
        """
        Clean up completed/compensated sagas older than specified days.

        Args:
            days: Number of days to retain completed sagas

        Returns:
            Number of sagas deleted
        """
        query = """
            DELETE FROM saga_state
            WHERE state IN ('completed', 'compensated')
              AND completed_at < NOW() - INTERVAL '{} days'
        """.format(days)

        result = await self.db.execute(query)
        # Parse result like "DELETE 5"
        count = int(result.split()[-1]) if result else 0
        return count


__all__ = ["SagaRepository"]
