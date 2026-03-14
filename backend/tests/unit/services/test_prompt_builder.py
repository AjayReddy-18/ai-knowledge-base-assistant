"""
Unit tests for the PromptBuilder service.

Covers:
  - UT-110  Build prompt with context and question
  - UT-111  Build prompt with empty context
  - UT-112  Truncate context to token budget
  - UT-113  Preserve chunk rank order in prompt

Prompt construction is pure deterministic logic — no external calls.
"""

from __future__ import annotations

import uuid

import pytest

from app.services.prompt_builder import PromptBuilder


# =========================================================================
# Helpers
# =========================================================================


def _make_chunk(
    *,
    rank: int = 1,
    filename: str = "doc.pdf",
    chunk_index: int = 0,
    chunk_text: str = "Some relevant content.",
    relevance_score: float = 0.9,
    token_count: int | None = None,
) -> dict:
    """Create a context chunk dict matching the pipeline format."""
    if token_count is None:
        token_count = len(chunk_text.split())
    return {
        "document_id": str(uuid.uuid4()),
        "document_filename": filename,
        "chunk_text": chunk_text,
        "chunk_index": chunk_index,
        "relevance_score": relevance_score,
        "rank": rank,
        "token_count": token_count,
    }


# =========================================================================
# UT-110 … UT-113 — Prompt Construction
# =========================================================================


class TestPromptBuilder:

    # --- UT-110 ---
    def test_ut110_build_prompt_with_context_and_question(self) -> None:
        """Prompt contains system instruction, all 3 chunks with source metadata, and the question."""
        builder = PromptBuilder(context_token_budget=4000)
        chunks = [
            _make_chunk(
                rank=1,
                filename="auth.pdf",
                chunk_index=2,
                chunk_text="JWT tokens are used for authentication.",
                relevance_score=0.95,
            ),
            _make_chunk(
                rank=2,
                filename="security.pdf",
                chunk_index=0,
                chunk_text="Role-based access control is enforced.",
                relevance_score=0.88,
            ),
            _make_chunk(
                rank=3,
                filename="arch.pdf",
                chunk_index=5,
                chunk_text="Microservice architecture with API gateway.",
                relevance_score=0.72,
            ),
        ]

        prompt = builder.build("How does authentication work?", chunks)

        assert "How does authentication work?" in prompt

        assert "[Source: auth.pdf, Chunk 2]" in prompt
        assert "JWT tokens are used" in prompt
        assert "[Source: security.pdf, Chunk 0]" in prompt
        assert "Role-based access control" in prompt
        assert "[Source: arch.pdf, Chunk 5]" in prompt
        assert "Microservice architecture" in prompt

    # --- UT-111 ---
    def test_ut111_build_prompt_with_empty_context(self) -> None:
        """Empty context → prompt includes a 'no context available' note."""
        builder = PromptBuilder(context_token_budget=4000)

        prompt = builder.build("What is the meaning of life?", [])

        assert "What is the meaning of life?" in prompt
        assert "no relevant context" in prompt.lower() or "no context" in prompt.lower()

    # --- UT-112 ---
    def test_ut112_truncate_context_to_token_budget(self) -> None:
        """Only highest-ranked chunks fitting within budget are included."""
        builder = PromptBuilder(context_token_budget=50)

        chunks = [
            _make_chunk(
                rank=1,
                filename="a.pdf",
                chunk_text=" ".join(f"word{i}" for i in range(30)),
                relevance_score=0.95,
                token_count=30,
            ),
            _make_chunk(
                rank=2,
                filename="b.pdf",
                chunk_text=" ".join(f"extra{i}" for i in range(30)),
                relevance_score=0.80,
                token_count=30,
            ),
            _make_chunk(
                rank=3,
                filename="c.pdf",
                chunk_text=" ".join(f"more{i}" for i in range(30)),
                relevance_score=0.70,
                token_count=30,
            ),
        ]

        prompt = builder.build("test question", chunks)

        assert "[Source: a.pdf" in prompt
        assert "[Source: c.pdf" not in prompt

    # --- UT-113 ---
    def test_ut113_preserve_chunk_rank_order_in_prompt(self) -> None:
        """5 chunks with different scores → appear in rank order (highest first)."""
        builder = PromptBuilder(context_token_budget=4000)

        chunks = [
            _make_chunk(rank=3, filename="c.pdf", relevance_score=0.60),
            _make_chunk(rank=1, filename="a.pdf", relevance_score=0.95),
            _make_chunk(rank=5, filename="e.pdf", relevance_score=0.40),
            _make_chunk(rank=2, filename="b.pdf", relevance_score=0.80),
            _make_chunk(rank=4, filename="d.pdf", relevance_score=0.50),
        ]

        prompt = builder.build("test question", chunks)

        pos_a = prompt.index("[Source: a.pdf")
        pos_b = prompt.index("[Source: b.pdf")
        pos_c = prompt.index("[Source: c.pdf")
        pos_d = prompt.index("[Source: d.pdf")
        pos_e = prompt.index("[Source: e.pdf")

        assert pos_a < pos_b < pos_c < pos_d < pos_e
