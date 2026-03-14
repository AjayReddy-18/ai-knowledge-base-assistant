from __future__ import annotations


class QuestionValidationError(Exception):
    def __init__(self, *, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def validate_question(question: str | None) -> None:
    if question is None or not question.strip():
        raise QuestionValidationError(
            code="QUESTION_REQUIRED",
            message="Please enter a question.",
        )
    if len(question) > 1000:
        raise QuestionValidationError(
            code="QUESTION_TOO_LONG",
            message="Question must not exceed 1000 characters.",
        )
