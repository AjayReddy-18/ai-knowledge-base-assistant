"""
Unit tests for question validation logic.

Covers:
  - UT-101  Accept valid question
  - UT-102  Reject empty question
  - UT-103  Reject whitespace-only question
  - UT-104  Reject question exceeding 1000 chars
  - UT-105  Accept question at exactly 1000 chars

Validation is pure deterministic logic — no external calls.
"""

from __future__ import annotations

import pytest

from app.services.question_validator import (
    QuestionValidationError,
    validate_question,
)


class TestQuestionValidation:

    # --- UT-101 ---
    def test_ut101_accept_valid_question(self) -> None:
        """Valid question passes validation."""
        result = validate_question("How does auth work?")
        assert result is None

    # --- UT-102 ---
    def test_ut102_reject_empty_question(self) -> None:
        """Empty string MUST be rejected."""
        with pytest.raises(QuestionValidationError) as exc:
            validate_question("")
        assert exc.value.code == "QUESTION_REQUIRED"
        assert "enter a question" in exc.value.message.lower()

    # --- UT-103 ---
    def test_ut103_reject_whitespace_only_question(self) -> None:
        """Whitespace-only string MUST be rejected."""
        with pytest.raises(QuestionValidationError) as exc:
            validate_question("   \t\n  ")
        assert exc.value.code == "QUESTION_REQUIRED"

    # --- UT-104 ---
    def test_ut104_reject_question_exceeding_1000_chars(self) -> None:
        """Question at 1001 characters MUST be rejected."""
        with pytest.raises(QuestionValidationError) as exc:
            validate_question("a" * 1001)
        assert exc.value.code == "QUESTION_TOO_LONG"
        assert "1000" in exc.value.message

    # --- UT-105 ---
    def test_ut105_accept_question_at_exactly_1000_chars(self) -> None:
        """Question at exactly 1000 characters (boundary) MUST be accepted."""
        result = validate_question("a" * 1000)
        assert result is None

    # --- Edge: None input ---
    def test_reject_none_question(self) -> None:
        """None MUST be rejected as empty."""
        with pytest.raises(QuestionValidationError) as exc:
            validate_question(None)
        assert exc.value.code == "QUESTION_REQUIRED"

    # --- Edge: special characters ---
    def test_accept_special_characters(self) -> None:
        """Questions with unicode, code, and markdown should be accepted."""
        result = validate_question("What is `def foo(): pass`? 日本語テスト 🚀")
        assert result is None

    # --- Edge: single word ---
    def test_accept_single_word_question(self) -> None:
        """Single-word question like 'What?' should pass validation."""
        result = validate_question("What?")
        assert result is None
