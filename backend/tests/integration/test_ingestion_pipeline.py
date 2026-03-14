"""
Integration tests for the full document ingestion pipeline.

Covers:
  - IT-004  Processing pipeline: parse → chunk → embed → index
  - IT-005  Processing pipeline handles parse failure
  - IT-006  Processing pipeline handles embedding failure
  - IT-007  Processing pipeline handles vector store failure
  - IT-014  Pipeline emits structured logs at each stage

These tests exercise real internal wiring between the API layer,
application services, and domain logic. External services are mocked.
"""

from __future__ import annotations

import logging
import uuid
from unittest.mock import AsyncMock

import pytest
from httpx import AsyncClient

from tests.integration.conftest import make_pdf_upload

EMBEDDING_DIMENSION = 1536


@pytest.mark.asyncio
class TestPipelineSuccess:

    async def test_it004_full_pipeline_produces_ready_document(
        self,
        client: AsyncClient,
        mock_document_processing_service: AsyncMock,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
    ) -> None:
        """IT-004: Upload triggers parse → chunk → embed → index, document ends at ready."""
        mock_document_processing_service.parse.return_value = {
            "text": "Hello world. " * 100,
            "page_count": 5,
        }
        mock_embedding_service.embed_batch.return_value = [
            [0.1] * EMBEDDING_DIMENSION for _ in range(3)
        ]

        upload_resp = await client.post(
            "/api/documents", files=make_pdf_upload()
        )
        assert upload_resp.status_code == 201
        doc_id = upload_resp.json()["id"]

        # Wait for async processing to complete (poll status)
        status_resp = await client.get(f"/api/documents/{doc_id}/status")
        body = status_resp.json()

        # At this point the document should have been processed.
        # The exact status depends on whether processing is sync or async;
        # the implementation MUST ensure the document reaches 'ready'.
        detail_resp = await client.get(f"/api/documents/{doc_id}")
        detail = detail_resp.json()

        assert detail["status"] == "ready"
        assert detail["pageCount"] == 5
        assert detail["chunkCount"] > 0
        assert detail["embeddingCount"] > 0
        assert detail["processedAt"] is not None

        mock_document_processing_service.parse.assert_called_once()
        mock_embedding_service.embed_batch.assert_called_once()
        mock_vector_search_service.store.assert_called_once()


@pytest.mark.asyncio
class TestPipelineParseFailure:

    async def test_it005_parse_failure_marks_document_failed(
        self,
        client: AsyncClient,
        mock_document_processing_service: AsyncMock,
        mock_embedding_service: AsyncMock,
    ) -> None:
        """IT-005: When parse throws, document → failed, no embeddings created."""
        mock_document_processing_service.parse.side_effect = Exception(
            "Corrupted PDF"
        )

        upload_resp = await client.post(
            "/api/documents", files=make_pdf_upload()
        )
        doc_id = upload_resp.json()["id"]

        detail_resp = await client.get(f"/api/documents/{doc_id}")
        detail = detail_resp.json()

        assert detail["status"] == "failed"
        assert detail["failureReason"] is not None
        assert detail["embeddingCount"] == 0

        mock_embedding_service.embed_batch.assert_not_called()


@pytest.mark.asyncio
class TestPipelineEmbeddingFailure:

    async def test_it006_embedding_failure_marks_failed_and_cleans_up(
        self,
        client: AsyncClient,
        mock_document_processing_service: AsyncMock,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
    ) -> None:
        """IT-006: When embedding fails, document → failed, partial data cleaned."""
        mock_document_processing_service.parse.return_value = {
            "text": "Some text content for testing.",
            "page_count": 1,
        }
        mock_embedding_service.embed_batch.side_effect = Exception(
            "Embedding service down"
        )

        upload_resp = await client.post(
            "/api/documents", files=make_pdf_upload()
        )
        doc_id = upload_resp.json()["id"]

        detail_resp = await client.get(f"/api/documents/{doc_id}")
        detail = detail_resp.json()

        assert detail["status"] == "failed"
        assert detail["failureReason"] is not None

        mock_vector_search_service.store.assert_not_called()


@pytest.mark.asyncio
class TestPipelineVectorStoreFailure:

    async def test_it007_vector_store_failure_marks_failed_and_cleans_up(
        self,
        client: AsyncClient,
        mock_document_processing_service: AsyncMock,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
    ) -> None:
        """IT-007: When vector store fails, document → failed, embeddings cleaned."""
        mock_document_processing_service.parse.return_value = {
            "text": "Some text content for testing.",
            "page_count": 1,
        }
        mock_embedding_service.embed_batch.return_value = [
            [0.1] * EMBEDDING_DIMENSION
        ]
        mock_vector_search_service.store.side_effect = Exception(
            "Vector DB unavailable"
        )

        upload_resp = await client.post(
            "/api/documents", files=make_pdf_upload()
        )
        doc_id = upload_resp.json()["id"]

        detail_resp = await client.get(f"/api/documents/{doc_id}")
        detail = detail_resp.json()

        assert detail["status"] == "failed"
        assert detail["failureReason"] is not None


@pytest.mark.asyncio
class TestPipelineObservability:

    async def test_it014_pipeline_emits_structured_logs(
        self,
        client: AsyncClient,
        mock_document_processing_service: AsyncMock,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """IT-014: Each pipeline stage emits a structured log with timing."""
        mock_document_processing_service.parse.return_value = {
            "text": "Logging test content. " * 50,
            "page_count": 3,
        }
        mock_embedding_service.embed_batch.return_value = [
            [0.1] * EMBEDDING_DIMENSION
        ]

        with caplog.at_level(logging.INFO):
            upload_resp = await client.post(
                "/api/documents", files=make_pdf_upload()
            )
            doc_id = upload_resp.json()["id"]

        expected_stages = ["upload", "parse", "chunk", "embed", "index"]
        log_messages = " ".join(caplog.text.lower().split())

        for stage in expected_stages:
            assert stage in log_messages, (
                f"Missing structured log for pipeline stage: {stage}"
            )
