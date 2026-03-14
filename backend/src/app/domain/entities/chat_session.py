from __future__ import annotations

from datetime import datetime


class ChatSession:
    def __init__(
        self,
        *,
        id,
        title: str | None,
        message_count: int,
        created_at: datetime,
        updated_at: datetime,
    ) -> None:
        if message_count < 0:
            raise ValueError("message_count must be >= 0")

        if updated_at < created_at:
            raise ValueError("updated_at must be >= created_at")

        self.id = id
        self.title = title
        self.message_count = message_count
        self.created_at = created_at
        self.updated_at = updated_at

    def generate_title(self, question_text: str) -> str:
        if len(question_text) <= 80:
            return question_text

        truncated = question_text[:80]
        last_space = truncated.rfind(" ")
        if last_space > 0:
            truncated = truncated[:last_space]

        return truncated + "..."
