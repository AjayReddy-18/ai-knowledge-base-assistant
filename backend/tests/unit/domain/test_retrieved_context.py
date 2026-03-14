"""
Unit tests for the RetrievedContext domain entity.

Covers:
  - UT-140  relevanceScore > 1.0 MUST be rejected
  - UT-141  relevanceScore < 0.0 MUST be rejected
  - UT-142  rank < 1 MUST be rejected
  - UT-143  chunkText empty MUST be rejected
  - UT-144  Valid construction with all valid fields

All tests target deterministic domain logic with zero external calls
(Constitution Principle III — Unit Tests).
"""

from __future__ import annotations

import uuid

import pytest

from app.domain.entities.retrieved_context import RetrievedContext


# =========================================================================
# Helpers
# =========================================================================


def _context(overrides: dict | None = None, **kw) -> RetrievedContext:
    """Build a RetrievedContext with sensible defaults."""
    attrs: dict = {
        "id": uuid.uuid4(),
        "query_id": uuid.uuid4(),
        "document_id": uuid.uuid4(),
        "document_filename": "architecture.pdf",
        "chunk_text": "The authentication layer implements JWT-based access control.",
        "chunk_index": 3,
        "relevance_score": 0.92,
        "rank": 1,
        "token_count": 12,
    }
    attrs.update(overrides or {})
    attrs.update(kw)
    return RetrievedContext(**attrs)


# =========================================================================
# UT-140 … UT-144 — RetrievedContext Invariants
# =========================================================================


class TestRetrievedContextInvariants:
    """Construction-time validation for RetrievedContext entity."""

    def test_ut140_relevance_score_above_1_rejected(self) -> None:
        """UT-140: relevanceScore = 1.5 MUST be rejected."""
        with pytest.raises(ValueError, match="relevance_score"):
            _context(relevance_score=1.5)

    def test_ut141_relevance_score_below_0_rejected(self) -> None:
        """UT-141: relevanceScore = -0.1 MUST be rejected."""
        with pytest.raises(ValueError, match="relevance_score"):
            _context(relevance_score=-0.1)

    def test_ut142_rank_zero_rejected(self) -> None:
        """UT-142: rank = 0 MUST be rejected."""
        with pytest.raises(ValueError, match="rank"):
            _context(rank=0)

    def test_rank_negative_rejected(self) -> None:
        """rank = -1 MUST also be rejected."""
        with pytest.raises(ValueError, match="rank"):
            _context(rank=-1)

    def test_ut143_empty_chunk_text_rejected(self) -> None:
        """UT-143: chunkText = '' MUST be rejected."""
        with pytest.raises(ValueError, match="chunk_text"):
            _context(chunk_text="")

    def test_whitespace_only_chunk_text_rejected(self) -> None:
        with pytest.raises(ValueError, match="chunk_text"):
            _context(chunk_text="   ")

    def test_ut144_valid_construction(self) -> None:
        """UT-144: All valid fields → entity created successfully."""
        ctx = _context()
        assert ctx.relevance_score == 0.92
        assert ctx.rank == 1
        assert ctx.chunk_text != ""
        assert ctx.document_filename == "architecture.pdf"
        assert ctx.chunk_index == 3
        assert ctx.token_count == 12

    def test_boundary_relevance_score_0_accepted(self) -> None:
        """relevanceScore = 0.0 is valid (boundary)."""
        ctx = _context(relevance_score=0.0)
        assert ctx.relevance_score == 0.0

    def test_boundary_relevance_score_1_accepted(self) -> None:
        """relevanceScore = 1.0 is valid (boundary)."""
        ctx = _context(relevance_score=1.0)
        assert ctx.relevance_score == 1.0

    def test_rank_one_accepted(self) -> None:
        """rank = 1 is valid (minimum)."""
        ctx = _context(rank=1)
        assert ctx.rank == 1
