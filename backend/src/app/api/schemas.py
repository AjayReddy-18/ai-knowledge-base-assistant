from __future__ import annotations

from datetime import datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict
from pydantic.alias_generators import to_camel

from app.domain.entities.document import Document, DocumentStatus


class DocumentResponse(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )

    id: str
    filename: str
    file_size: int
    mime_type: str
    status: str
    uploaded_at: str
    page_count: Optional[int] = None
    chunk_count: int = 0
    embedding_count: int = 0
    processed_at: Optional[str] = None
    failure_reason: Optional[str] = None

    @classmethod
    def from_entity(cls, doc: Document) -> DocumentResponse:
        return cls(
            id=str(doc.id),
            filename=doc.filename,
            file_size=doc.file_size,
            mime_type=doc.mime_type,
            status=doc.status.value if isinstance(doc.status, DocumentStatus) else doc.status,
            uploaded_at=doc.uploaded_at.isoformat() if doc.uploaded_at else "",
            page_count=doc.page_count,
            chunk_count=doc.chunk_count,
            embedding_count=doc.embedding_count,
            processed_at=doc.processed_at.isoformat() if doc.processed_at else None,
            failure_reason=doc.failure_reason,
        )


class DocumentListResponse(BaseModel):
    documents: list[DocumentResponse]
    total: int


class DocumentStatusResponse(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )

    id: str
    status: str
    failure_reason: Optional[str] = None

    @classmethod
    def from_entity(cls, doc: Document) -> DocumentStatusResponse:
        return cls(
            id=str(doc.id),
            status=doc.status.value if isinstance(doc.status, DocumentStatus) else doc.status,
            failure_reason=doc.failure_reason,
        )


class ErrorResponse(BaseModel):
    error: str
    message: str
