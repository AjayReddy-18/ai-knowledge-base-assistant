from __future__ import annotations

import enum
from datetime import datetime, timezone


class QueryStatus(enum.Enum):
    PENDING = "pending"
    RETRIEVING = "retrieving"
    GENERATING = "generating"
    COMPLETED = "completed"
    FAILED = "failed"


_VALID_TRANSITIONS: dict[QueryStatus, set[QueryStatus]] = {
    QueryStatus.PENDING: {QueryStatus.RETRIEVING, QueryStatus.FAILED},
    QueryStatus.RETRIEVING: {QueryStatus.GENERATING, QueryStatus.FAILED},
    QueryStatus.GENERATING: {QueryStatus.COMPLETED, QueryStatus.FAILED},
    QueryStatus.COMPLETED: set(),
    QueryStatus.FAILED: set(),
}


class InvalidQueryStatusTransition(Exception):
    pass


class UserQuery:
    def __init__(
        self,
        *,
        id,
        session_id,
        question_text: str,
        question_embedding: list[float] | None,
        status: QueryStatus,
        failure_reason: str | None,
        created_at: datetime,
        completed_at: datetime | None,
    ) -> None:
        if not question_text or not question_text.strip():
            raise ValueError("question_text must be non-empty")

        if len(question_text) > 1000:
            raise ValueError("question_text must not exceed 1000 characters")

        if status == QueryStatus.FAILED and failure_reason is None:
            raise ValueError("failure_reason is required when status is failed")

        if status != QueryStatus.FAILED and failure_reason is not None:
            raise ValueError("failure_reason must be null when status is not failed")

        self.id = id
        self.session_id = session_id
        self.question_text = question_text
        self.question_embedding = question_embedding
        self.status = status
        self.failure_reason = failure_reason
        self.created_at = created_at
        self.completed_at = completed_at

    def transition_to(
        self,
        new_status: QueryStatus,
        *,
        failure_reason: str | None = None,
    ) -> None:
        allowed = _VALID_TRANSITIONS.get(self.status, set())
        if new_status not in allowed:
            raise InvalidQueryStatusTransition(
                f"Cannot transition from {self.status.value} to {new_status.value}"
            )

        if new_status == QueryStatus.FAILED and failure_reason is None:
            raise ValueError("failure_reason is required when transitioning to failed")

        self.status = new_status

        if new_status in (QueryStatus.COMPLETED, QueryStatus.FAILED):
            self.completed_at = datetime.now(timezone.utc)

        if new_status == QueryStatus.FAILED:
            self.failure_reason = failure_reason
