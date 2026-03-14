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


# ---------------------------------------------------------------------------
# Chat / RAG schemas — Feature 002
# ---------------------------------------------------------------------------


class ChatSessionResponse(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )

    id: str
    title: Optional[str] = None
    message_count: int = 0
    created_at: str
    updated_at: str

    @classmethod
    def from_entity(cls, session) -> ChatSessionResponse:
        return cls(
            id=str(session.id),
            title=session.title,
            message_count=session.message_count,
            created_at=session.created_at.isoformat(),
            updated_at=session.updated_at.isoformat(),
        )


class ChatSessionListResponse(BaseModel):
    sessions: list[ChatSessionResponse]
    total: int


class SourceResponse(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )

    document_filename: str
    chunk_excerpt: str
    relevance_score: float
    rank: int


class QueryMessageResponse(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )

    type: str = "query"
    id: str
    question_text: str
    status: str
    created_at: str


class ResponseMessageResponse(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )

    type: str = "response"
    id: str
    query_id: str
    answer_text: str
    sources: list[SourceResponse]
    model_id: str
    created_at: str


class ChatSessionDetailResponse(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
    )

    id: str
    title: Optional[str] = None
    message_count: int = 0
    created_at: str
    updated_at: str
    messages: list[dict]


class QueryRequest(BaseModel):
    question: str
