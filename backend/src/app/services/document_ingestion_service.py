from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone

from app.domain.entities.document import Document, DocumentStatus
from app.domain.entities.embedding import Embedding
from app.services.text_chunker import TextChunker

logger = logging.getLogger(__name__)


class DocumentIngestionService:
    def __init__(
        self,
        *,
        document_processing_service,
        embedding_service,
        vector_search_service,
        storage_service,
        document_repository,
        embedding_repository,
    ) -> None:
        self._document_processing_service = document_processing_service
        self._embedding_service = embedding_service
        self._vector_search_service = vector_search_service
        self._storage_service = storage_service
        self._document_repository = document_repository
        self._embedding_repository = embedding_repository
        self._chunker = TextChunker(chunk_size=512, overlap=50)

    async def ingest(self, document: Document, *, file_content: bytes) -> None:
        document.transition_to(DocumentStatus.PROCESSING)
        await self._document_repository.save(document)

        try:
            logger.info("upload stage: storing file %s", document.filename)
            await self._storage_service.store(document.filename, file_content)

            logger.info("parse stage: extracting text from %s", document.filename)
            result = await self._document_processing_service.parse(file_content)
            text = result["text"]
            page_count = result["page_count"]
        except Exception:
            await self._fail_document(
                document, "Unable to extract text from document."
            )
            return

        if not text or not text.strip():
            await self._fail_document(
                document, "No extractable text found in document."
            )
            return

        try:
            logger.info("chunk stage: splitting text into chunks")
            chunks = self._chunker.chunk(text)
            chunk_texts = [c.text for c in chunks]

            logger.info(
                "embed stage: generating embeddings for %d chunks", len(chunks)
            )
            vectors = await self._embedding_service.embed_batch(chunk_texts)
        except Exception:
            await self._embedding_repository.delete_by_document_id(document.id)
            await self._fail_document(document, "Embedding generation failed.")
            return

        embeddings = [
            Embedding(
                id=uuid.uuid4(),
                document_id=document.id,
                knowledge_index_id=uuid.uuid4(),
                chunk_index=chunk.index,
                chunk_text=chunk.text,
                token_count=chunk.token_count,
                vector=vectors[i] if i < len(vectors) else [],
                created_at=datetime.now(timezone.utc),
            )
            for i, chunk in enumerate(chunks)
        ]

        try:
            logger.info("index stage: storing %d embeddings", len(embeddings))
            await self._vector_search_service.store(embeddings)
        except Exception:
            await self._embedding_repository.delete_by_document_id(document.id)
            await self._fail_document(
                document, "Failed to store embeddings in vector index."
            )
            return

        await self._embedding_repository.save_batch(embeddings)

        document.chunk_count = len(chunks)
        document.embedding_count = len(embeddings)
        document.transition_to(DocumentStatus.READY, page_count=page_count)
        await self._document_repository.save(document)

    async def _fail_document(self, document: Document, reason: str) -> None:
        document.transition_to(DocumentStatus.FAILED, failure_reason=reason)
        await self._document_repository.save(document)
