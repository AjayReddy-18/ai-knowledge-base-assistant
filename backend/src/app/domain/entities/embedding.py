from __future__ import annotations

from datetime import datetime


class Embedding:
    def __init__(
        self,
        *,
        id,
        document_id,
        knowledge_index_id,
        chunk_index: int,
        chunk_text: str,
        token_count: int,
        vector: list[float],
        created_at: datetime,
        expected_dimension: int | None = None,
    ) -> None:
        if chunk_index < 0:
            raise ValueError("chunk_index must be >= 0")

        if not chunk_text or not chunk_text.strip():
            raise ValueError("chunk_text must be non-empty")

        if expected_dimension is not None:
            if len(vector) != expected_dimension:
                raise ValueError(
                    f"vector dimension {len(vector)} does not match "
                    f"expected {expected_dimension}"
                )

        self.id = id
        self.document_id = document_id
        self.knowledge_index_id = knowledge_index_id
        self.chunk_index = chunk_index
        self.chunk_text = chunk_text
        self.token_count = token_count
        self.vector = vector
        self.created_at = created_at
