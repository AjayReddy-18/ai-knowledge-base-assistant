"""
Unit tests for the UserQuery domain entity and status state machine.

Covers:
  - UT-120  Valid transition: pending → retrieving
  - UT-121  Valid transition: retrieving → generating
  - UT-122  Valid transition: generating → completed
  - UT-123  Valid transition: any active → failed
  - UT-124  Invalid transition: completed → generating
  - UT-125  Failed status requires reason

All tests target deterministic domain logic with zero external calls
(Constitution Principle III — Unit Tests).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.domain.entities.user_query import (
    UserQuery,
    QueryStatus,
    InvalidQueryStatusTransition,
)


# =========================================================================
# Helpers
# =========================================================================


def _query(overrides: dict | None = None, **kw) -> UserQuery:
    """Build a UserQuery with sensible defaults."""
    attrs: dict = {
        "id": uuid.uuid4(),
        "session_id": uuid.uuid4(),
        "question_text": "How does authentication work?",
        "question_embedding": None,
        "status": QueryStatus.PENDING,
        "failure_reason": None,
        "created_at": datetime.now(timezone.utc),
        "completed_at": None,
    }
    attrs.update(overrides or {})
    attrs.update(kw)
    return UserQuery(**attrs)


# =========================================================================
# UT-120 … UT-125 — Status Transitions
# =========================================================================


class TestQueryStatusTransitions:
    """Verify the state-machine rules on UserQuery.status."""

    def test_ut120_pending_to_retrieving(self) -> None:
        """UT-120: pending → retrieving is valid."""
        query = _query(status=QueryStatus.PENDING)
        query.transition_to(QueryStatus.RETRIEVING)
        assert query.status == QueryStatus.RETRIEVING

    def test_ut121_retrieving_to_generating(self) -> None:
        """UT-121: retrieving → generating is valid."""
        query = _query(status=QueryStatus.RETRIEVING)
        query.transition_to(QueryStatus.GENERATING)
        assert query.status == QueryStatus.GENERATING

    def test_ut122_generating_to_completed(self) -> None:
        """UT-122: generating → completed is valid and sets completedAt."""
        query = _query(status=QueryStatus.GENERATING)
        query.transition_to(QueryStatus.COMPLETED)
        assert query.status == QueryStatus.COMPLETED
        assert query.completed_at is not None

    def test_ut123_any_active_to_failed(self) -> None:
        """UT-123: any active state → failed is valid with reason."""
        for active_status in (
            QueryStatus.PENDING,
            QueryStatus.RETRIEVING,
            QueryStatus.GENERATING,
        ):
            query = _query(status=active_status)
            query.transition_to(
                QueryStatus.FAILED,
                failure_reason="Service unavailable.",
            )
            assert query.status == QueryStatus.FAILED
            assert query.failure_reason == "Service unavailable."
            assert query.completed_at is not None

    def test_ut124_completed_to_generating_is_invalid(self) -> None:
        """UT-124: completed → generating MUST be rejected."""
        query = _query(
            status=QueryStatus.COMPLETED,
            completed_at=datetime.now(timezone.utc),
        )
        with pytest.raises(InvalidQueryStatusTransition):
            query.transition_to(QueryStatus.GENERATING)

    def test_ut125_failed_requires_reason(self) -> None:
        """UT-125: Transition to failed without a reason MUST be rejected."""
        query = _query(status=QueryStatus.RETRIEVING)
        with pytest.raises(ValueError, match="failure_reason"):
            query.transition_to(QueryStatus.FAILED)


class TestQueryStatusInvalidTransitions:
    """Additional invalid transition coverage."""

    def test_failed_to_retrieving_is_invalid(self) -> None:
        query = _query(
            status=QueryStatus.FAILED,
            failure_reason="Embedding service down.",
            completed_at=datetime.now(timezone.utc),
        )
        with pytest.raises(InvalidQueryStatusTransition):
            query.transition_to(QueryStatus.RETRIEVING)

    def test_completed_to_failed_is_invalid(self) -> None:
        query = _query(
            status=QueryStatus.COMPLETED,
            completed_at=datetime.now(timezone.utc),
        )
        with pytest.raises(InvalidQueryStatusTransition):
            query.transition_to(
                QueryStatus.FAILED, failure_reason="late error"
            )

    def test_pending_to_generating_is_invalid(self) -> None:
        """Must go through retrieving first."""
        query = _query(status=QueryStatus.PENDING)
        with pytest.raises(InvalidQueryStatusTransition):
            query.transition_to(QueryStatus.GENERATING)

    def test_pending_to_completed_is_invalid(self) -> None:
        query = _query(status=QueryStatus.PENDING)
        with pytest.raises(InvalidQueryStatusTransition):
            query.transition_to(QueryStatus.COMPLETED)


class TestQueryInvariants:
    """Construction-time validation rules."""

    def test_empty_question_text_rejected(self) -> None:
        with pytest.raises(ValueError, match="question_text"):
            _query(question_text="")

    def test_whitespace_only_question_text_rejected(self) -> None:
        with pytest.raises(ValueError, match="question_text"):
            _query(question_text="   ")

    def test_question_text_exceeding_1000_chars_rejected(self) -> None:
        with pytest.raises(ValueError, match="question_text"):
            _query(question_text="a" * 1001)

    def test_question_text_exactly_1000_chars_accepted(self) -> None:
        query = _query(question_text="a" * 1000)
        assert len(query.question_text) == 1000

    def test_failure_reason_set_when_not_failed_rejected(self) -> None:
        with pytest.raises(ValueError, match="failure_reason"):
            _query(
                status=QueryStatus.PENDING,
                failure_reason="should not be set",
            )

    def test_failure_reason_required_when_failed(self) -> None:
        with pytest.raises(ValueError, match="failure_reason"):
            _query(
                status=QueryStatus.FAILED,
                failure_reason=None,
                completed_at=datetime.now(timezone.utc),
            )
