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
