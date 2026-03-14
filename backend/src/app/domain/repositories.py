from __future__ import annotations

from typing import Optional
from uuid import UUID

from app.domain.entities.document import Document
from app.domain.entities.embedding import Embedding


class InMemoryDocumentRepository:
    def __init__(self) -> None:
        self._store: dict[UUID, Document] = {}

    async def save(self, document: Document) -> None:
        self._store[document.id] = document

    async def find_by_id(self, doc_id: UUID) -> Optional[Document]:
        return self._store.get(doc_id)

    async def find_all(self) -> list[Document]:
        return list(self._store.values())

    async def delete(self, doc_id: UUID) -> None:
        self._store.pop(doc_id, None)


class InMemoryEmbeddingRepository:
    def __init__(self) -> None:
        self._store: dict[UUID, list[Embedding]] = {}

    async def save_batch(self, embeddings: list[Embedding]) -> None:
        for emb in embeddings:
            doc_id = emb.document_id
            if doc_id not in self._store:
                self._store[doc_id] = []
            self._store[doc_id].append(emb)

    async def delete_by_document_id(self, document_id: UUID) -> None:
        self._store.pop(document_id, None)


# ---------------------------------------------------------------------------
# Chat / RAG repositories — Feature 002
# ---------------------------------------------------------------------------


class InMemoryChatSessionRepository:
    def __init__(self) -> None:
        self._store: dict[UUID, object] = {}

    async def save(self, session) -> None:
        self._store[session.id] = session

    async def find_by_id(self, session_id: UUID) -> Optional[object]:
        return self._store.get(session_id)

    async def find_all(self) -> list:
        return list(self._store.values())

    async def delete(self, session_id: UUID) -> None:
        self._store.pop(session_id, None)


class InMemoryUserQueryRepository:
    def __init__(self) -> None:
        self._store: dict[UUID, object] = {}

    async def save(self, query) -> None:
        self._store[query.id] = query

    async def find_by_session_id(self, session_id: UUID) -> list:
        return [q for q in self._store.values() if q.session_id == session_id]

    async def delete_by_session_id(self, session_id: UUID) -> None:
        to_delete = [qid for qid, q in self._store.items() if q.session_id == session_id]
        for qid in to_delete:
            del self._store[qid]


class InMemoryRetrievedContextRepository:
    def __init__(self) -> None:
        self._store: dict[UUID, list] = {}

    async def save_batch(self, contexts: list) -> None:
        for ctx in contexts:
            if ctx.query_id not in self._store:
                self._store[ctx.query_id] = []
            self._store[ctx.query_id].append(ctx)

    async def find_by_query_id(self, query_id: UUID) -> list:
        return self._store.get(query_id, [])

    async def delete_by_query_id(self, query_id: UUID) -> None:
        self._store.pop(query_id, None)


class InMemoryAIResponseRepository:
    def __init__(self) -> None:
        self._store: dict[UUID, object] = {}

    async def save(self, response) -> None:
        self._store[response.query_id] = response

    async def find_by_query_id(self, query_id: UUID) -> Optional[object]:
        return self._store.get(query_id)

    async def delete_by_query_id(self, query_id: UUID) -> None:
        self._store.pop(query_id, None)
