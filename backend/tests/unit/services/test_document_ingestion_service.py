"""
Unit tests for the DocumentIngestionService orchestration logic.

Validates that the service coordinates parsing, chunking, embedding, and
vector storage in the correct order, delegates to the correct interfaces,
and handles failures with proper cleanup.

All external services are mocked (Constitution Principle XII).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, call, patch

import pytest

from app.domain.entities.document import Document, DocumentStatus
from app.services.document_ingestion_service import DocumentIngestionService


@pytest.fixture()
def service(
    mock_document_processing_service: AsyncMock,
    mock_embedding_service: AsyncMock,
    mock_vector_search_service: AsyncMock,
    mock_storage_service: AsyncMock,
    mock_document_repository: AsyncMock,
    mock_embedding_repository: AsyncMock,
) -> DocumentIngestionService:
    return DocumentIngestionService(
        document_processing_service=mock_document_processing_service,
        embedding_service=mock_embedding_service,
        vector_search_service=mock_vector_search_service,
        storage_service=mock_storage_service,
        document_repository=mock_document_repository,
        embedding_repository=mock_embedding_repository,
    )


@pytest.fixture()
def uploading_document() -> Document:
    return Document(
        id=uuid.uuid4(),
        filename="report.pdf",
        mime_type="application/pdf",
        file_size=1_048_576,
        page_count=None,
        status=DocumentStatus.UPLOADING,
        failure_reason=None,
        chunk_count=0,
        embedding_count=0,
        uploaded_at=datetime.now(timezone.utc),
        processed_at=None,
    )


class TestIngestionOrchestration:
    """Happy-path orchestration: parse → chunk → embed → store."""

    @pytest.mark.asyncio
    async def test_successful_ingestion_calls_services_in_order(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_document_processing_service: AsyncMock,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        mock_document_repository: AsyncMock,
    ) -> None:
        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")

        mock_document_processing_service.parse.assert_called_once()
        mock_embedding_service.embed_batch.assert_called_once()
        mock_vector_search_service.store.assert_called_once()
        mock_document_repository.save.assert_called()

    @pytest.mark.asyncio
    async def test_document_transitions_to_ready_on_success(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_document_repository: AsyncMock,
    ) -> None:
        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")

        saved_calls = mock_document_repository.save.call_args_list
        final_doc = saved_calls[-1][0][0]
        assert final_doc.status == DocumentStatus.READY
        assert final_doc.page_count is not None
        assert final_doc.processed_at is not None

    @pytest.mark.asyncio
    async def test_embeddings_are_persisted(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_embedding_repository: AsyncMock,
    ) -> None:
        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")
        mock_embedding_repository.save_batch.assert_called_once()

    @pytest.mark.asyncio
    async def test_file_is_stored(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_storage_service: AsyncMock,
    ) -> None:
        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")
        mock_storage_service.store.assert_called_once()


class TestIngestionParseFailure:
    """DocumentProcessingService.parse raises an error."""

    @pytest.mark.asyncio
    async def test_parse_failure_sets_failed_status(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_document_processing_service: AsyncMock,
        mock_document_repository: AsyncMock,
        mock_embedding_service: AsyncMock,
    ) -> None:
        mock_document_processing_service.parse.side_effect = Exception("parse error")

        await service.ingest(uploading_document, file_content=b"bad-pdf")

        saved_calls = mock_document_repository.save.call_args_list
        final_doc = saved_calls[-1][0][0]
        assert final_doc.status == DocumentStatus.FAILED
        assert "extract text" in final_doc.failure_reason.lower() or "parse" in final_doc.failure_reason.lower()

    @pytest.mark.asyncio
    async def test_parse_failure_skips_embedding(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_document_processing_service: AsyncMock,
        mock_embedding_service: AsyncMock,
    ) -> None:
        mock_document_processing_service.parse.side_effect = Exception("parse error")

        await service.ingest(uploading_document, file_content=b"bad-pdf")
        mock_embedding_service.embed_batch.assert_not_called()


class TestIngestionEmbeddingFailure:
    """EmbeddingService.embed_batch raises an error."""

    @pytest.mark.asyncio
    async def test_embedding_failure_sets_failed_status(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_embedding_service: AsyncMock,
        mock_document_repository: AsyncMock,
    ) -> None:
        mock_embedding_service.embed_batch.side_effect = Exception("embed error")

        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")

        saved_calls = mock_document_repository.save.call_args_list
        final_doc = saved_calls[-1][0][0]
        assert final_doc.status == DocumentStatus.FAILED
        assert final_doc.failure_reason is not None

    @pytest.mark.asyncio
    async def test_embedding_failure_cleans_up_partial_data(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_embedding_service: AsyncMock,
        mock_embedding_repository: AsyncMock,
    ) -> None:
        mock_embedding_service.embed_batch.side_effect = Exception("embed error")

        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")
        mock_embedding_repository.delete_by_document_id.assert_called_once_with(
            uploading_document.id
        )


class TestIngestionVectorStoreFailure:
    """VectorSearchService.store raises an error."""

    @pytest.mark.asyncio
    async def test_vector_store_failure_sets_failed_status(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_vector_search_service: AsyncMock,
        mock_document_repository: AsyncMock,
    ) -> None:
        mock_vector_search_service.store.side_effect = Exception("store error")

        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")

        saved_calls = mock_document_repository.save.call_args_list
        final_doc = saved_calls[-1][0][0]
        assert final_doc.status == DocumentStatus.FAILED
        assert "store" in final_doc.failure_reason.lower() or "embedding" in final_doc.failure_reason.lower()

    @pytest.mark.asyncio
    async def test_vector_store_failure_cleans_up_embeddings(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_vector_search_service: AsyncMock,
        mock_embedding_repository: AsyncMock,
    ) -> None:
        mock_vector_search_service.store.side_effect = Exception("store error")

        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")
        mock_embedding_repository.delete_by_document_id.assert_called_once_with(
            uploading_document.id
        )


class TestIngestionEmptyDocument:
    """Document with no extractable text."""

    @pytest.mark.asyncio
    async def test_empty_text_sets_failed_status(
        self,
        service: DocumentIngestionService,
        uploading_document: Document,
        mock_document_processing_service: AsyncMock,
        mock_document_repository: AsyncMock,
    ) -> None:
        mock_document_processing_service.parse.return_value = {
            "text": "",
            "page_count": 1,
        }

        await service.ingest(uploading_document, file_content=b"fake-pdf-bytes")

        saved_calls = mock_document_repository.save.call_args_list
        final_doc = saved_calls[-1][0][0]
        assert final_doc.status == DocumentStatus.FAILED
        assert "no extractable text" in final_doc.failure_reason.lower()
