"""
Unit tests for the AIResponse domain entity.

Covers:
  - UT-150  answerText empty MUST be rejected
  - UT-151  promptTokenCount < 0 MUST be rejected
  - UT-152  completionTokenCount < 0 MUST be rejected
  - UT-153  latencyMs < 0 MUST be rejected
  - UT-154  Valid construction with all valid fields

All tests target deterministic domain logic with zero external calls
(Constitution Principle III — Unit Tests).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.domain.entities.ai_response import AIResponse


# =========================================================================
# Helpers
# =========================================================================


def _response(overrides: dict | None = None, **kw) -> AIResponse:
    """Build an AIResponse with sensible defaults."""
    attrs: dict = {
        "id": uuid.uuid4(),
        "query_id": uuid.uuid4(),
        "answer_text": "The authentication module uses JWT tokens for stateless auth.",
        "model_id": "gpt-4",
        "prompt_token_count": 1200,
        "completion_token_count": 350,
        "latency_ms": 2800,
        "created_at": datetime.now(timezone.utc),
    }
    attrs.update(overrides or {})
    attrs.update(kw)
    return AIResponse(**attrs)


# =========================================================================
# UT-150 … UT-154 — AIResponse Invariants
# =========================================================================


class TestAIResponseInvariants:
    """Construction-time validation for AIResponse entity."""

    def test_ut150_empty_answer_text_rejected(self) -> None:
        """UT-150: answerText = '' MUST be rejected."""
        with pytest.raises(ValueError, match="answer_text"):
            _response(answer_text="")

    def test_whitespace_only_answer_text_rejected(self) -> None:
        with pytest.raises(ValueError, match="answer_text"):
            _response(answer_text="   ")

    def test_ut151_negative_prompt_token_count_rejected(self) -> None:
        """UT-151: promptTokenCount = -1 MUST be rejected."""
        with pytest.raises(ValueError, match="prompt_token_count"):
            _response(prompt_token_count=-1)

    def test_ut152_negative_completion_token_count_rejected(self) -> None:
        """UT-152: completionTokenCount = -1 MUST be rejected."""
        with pytest.raises(ValueError, match="completion_token_count"):
            _response(completion_token_count=-1)

    def test_ut153_negative_latency_ms_rejected(self) -> None:
        """UT-153: latencyMs = -100 MUST be rejected."""
        with pytest.raises(ValueError, match="latency_ms"):
            _response(latency_ms=-100)

    def test_ut154_valid_construction(self) -> None:
        """UT-154: All valid fields → entity created successfully."""
        resp = _response()
        assert resp.answer_text != ""
        assert resp.model_id == "gpt-4"
        assert resp.prompt_token_count == 1200
        assert resp.completion_token_count == 350
        assert resp.latency_ms == 2800
        assert resp.created_at is not None

    def test_zero_token_counts_accepted(self) -> None:
        """promptTokenCount = 0 and completionTokenCount = 0 are valid."""
        resp = _response(prompt_token_count=0, completion_token_count=0)
        assert resp.prompt_token_count == 0
        assert resp.completion_token_count == 0

    def test_zero_latency_accepted(self) -> None:
        """latencyMs = 0 is valid."""
        resp = _response(latency_ms=0)
        assert resp.latency_ms == 0
