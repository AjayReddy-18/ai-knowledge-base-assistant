from __future__ import annotations


class RetrievedContext:
    def __init__(
        self,
        *,
        id,
        query_id,
        document_id,
        document_filename: str,
        chunk_text: str,
        chunk_index: int,
        relevance_score: float,
        rank: int,
        token_count: int,
    ) -> None:
        if not chunk_text or not chunk_text.strip():
            raise ValueError("chunk_text must be non-empty")

        if relevance_score < 0.0 or relevance_score > 1.0:
            raise ValueError("relevance_score must be between 0.0 and 1.0")

        if rank < 1:
            raise ValueError("rank must be >= 1")

        self.id = id
        self.query_id = query_id
        self.document_id = document_id
        self.document_filename = document_filename
        self.chunk_text = chunk_text
        self.chunk_index = chunk_index
        self.relevance_score = relevance_score
        self.rank = rank
        self.token_count = token_count
