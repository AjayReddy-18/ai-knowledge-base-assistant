from __future__ import annotations

from datetime import datetime


class AIResponse:
    def __init__(
        self,
        *,
        id,
        query_id,
        answer_text: str,
        model_id: str,
        prompt_token_count: int,
        completion_token_count: int,
        latency_ms: int,
        created_at: datetime,
    ) -> None:
        if not answer_text or not answer_text.strip():
            raise ValueError("answer_text must be non-empty")

        if prompt_token_count < 0:
            raise ValueError("prompt_token_count must be >= 0")

        if completion_token_count < 0:
            raise ValueError("completion_token_count must be >= 0")

        if latency_ms < 0:
            raise ValueError("latency_ms must be >= 0")

        self.id = id
        self.query_id = query_id
        self.answer_text = answer_text
        self.model_id = model_id
        self.prompt_token_count = prompt_token_count
        self.completion_token_count = completion_token_count
        self.latency_ms = latency_ms
        self.created_at = created_at
