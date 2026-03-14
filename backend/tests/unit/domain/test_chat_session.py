"""
Unit tests for the ChatSession domain entity.

Covers:
  - UT-130  Valid construction with all fields
  - UT-131  messageCount must be ≥ 0
  - UT-132  Title auto-generation from question text

All tests target deterministic domain logic with zero external calls
(Constitution Principle III — Unit Tests).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.domain.entities.chat_session import ChatSession


# =========================================================================
# Helpers
# =========================================================================


def _session(overrides: dict | None = None, **kw) -> ChatSession:
    """Build a ChatSession with sensible defaults, applying *overrides*."""
    now = datetime.now(timezone.utc)
    attrs: dict = {
        "id": uuid.uuid4(),
        "title": None,
        "message_count": 0,
        "created_at": now,
        "updated_at": now,
    }
    attrs.update(overrides or {})
    attrs.update(kw)
    return ChatSession(**attrs)


# =========================================================================
# UT-130 … UT-132 — ChatSession Invariants
# =========================================================================


class TestChatSessionInvariants:
    """Verify construction-time validation and title generation."""

    def test_ut130_valid_construction(self) -> None:
        """UT-130: All valid fields → entity created successfully."""
        session = _session()
        assert session.title is None
        assert session.message_count == 0
        assert session.created_at is not None
        assert session.updated_at is not None
        assert session.updated_at >= session.created_at

    def test_ut131_message_count_negative_rejected(self) -> None:
        """UT-131: messageCount = -1 MUST be rejected."""
        with pytest.raises(ValueError, match="message_count"):
            _session(message_count=-1)

    def test_ut132_title_auto_generation(self) -> None:
        """UT-132: generate_title truncates at 80 chars on a word boundary."""
        session = _session()

        short_question = "How does auth work?"
        title = session.generate_title(short_question)
        assert title == short_question

        long_question = (
            "How does the authentication module handle token refresh "
            "in the distributed system architecture for microservices?"
        )
        title = session.generate_title(long_question)
        assert len(title) <= 83  # 80 + "..."
        assert title.endswith("...")
        assert not title[:-3].endswith(" ")

    def test_title_generation_exact_80_chars(self) -> None:
        """Question at exactly 80 characters should not be truncated."""
        session = _session()
        question = "a" * 80
        title = session.generate_title(question)
        assert title == question
        assert not title.endswith("...")

    def test_title_generation_81_chars_truncated(self) -> None:
        """Question at 81 characters should be truncated."""
        session = _session()
        question = "word " * 20  # 100 chars
        title = session.generate_title(question)
        assert len(title) <= 83
        assert title.endswith("...")

    def test_updated_at_before_created_at_rejected(self) -> None:
        """updated_at < created_at MUST be rejected."""
        now = datetime.now(timezone.utc)
        earlier = datetime(2020, 1, 1, tzinfo=timezone.utc)
        with pytest.raises(ValueError, match="updated_at"):
            _session(created_at=now, updated_at=earlier)
