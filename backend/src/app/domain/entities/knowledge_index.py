from __future__ import annotations

import enum
from datetime import datetime


class KnowledgeIndexStatus(enum.Enum):
    ACTIVE = "active"
    BUILDING = "building"
    ERROR = "error"


class KnowledgeIndex:
    def __init__(
        self,
        *,
        id,
        name: str,
        document_count: int,
        embedding_count: int,
        embedding_dimension: int,
        status: KnowledgeIndexStatus | str,
        created_at: datetime,
        updated_at: datetime,
    ) -> None:
        if isinstance(status, str):
            status = KnowledgeIndexStatus(status)

        if not name:
            raise ValueError("name must be non-empty")

        if embedding_dimension <= 0:
            raise ValueError("embedding_dimension must be positive")

        if document_count < 0:
            raise ValueError("document_count cannot be negative")

        if embedding_count < 0:
            raise ValueError("embedding_count cannot be negative")

        self.id = id
        self.name = name
        self.document_count = document_count
        self.embedding_count = embedding_count
        self.embedding_dimension = embedding_dimension
        self.status = status
        self.created_at = created_at
        self.updated_at = updated_at
