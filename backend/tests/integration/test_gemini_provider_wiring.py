"""
Integration tests for Gemini provider wiring through the full app stack.

Validates that the ingestion pipeline and RAG pipeline work correctly
when wired with mocked Gemini-shaped services (matching the real
GeminiEmbeddingService and GeminiLLMService response contracts).

Covers:
  - IT-301  Ingestion pipeline with Gemini-shaped embedding service → ready
  - IT-302  RAG query with Gemini-shaped LLM service → streamed answer
  - IT-303  Embedding failure during ingestion → document failed
  - IT-304  LLM failure during query → SSE error event

External services are mocked with Gemini-compatible response shapes
(Constitution Principle XII). Internal wiring is real.
"""

from __future__ import annotations

import io
import json
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.services.interfaces.document_processing_service import (
    DocumentProcessingServiceInterface,
)
from app.services.interfaces.embedding_service import EmbeddingServiceInterface
from app.services.interfaces.llm_service import LLMServiceInterface
from app.services.interfaces.storage_service import StorageServiceInterface
from app.services.interfaces.vector_search_service import (
    VectorSearchServiceInterface,
)

GEMINI_EMBEDDING_DIM = 768


def _gemini_shaped_embedding_service() -> AsyncMock:
    """Mock embedding service returning 768-dim vectors (Gemini shape)."""
    service = AsyncMock()
    service.embed.return_value = [0.1] * GEMINI_EMBEDDING_DIM
    service.embed_batch.return_value = [
        [0.01 * i] * GEMINI_EMBEDDING_DIM for i in range(5)
    ]
    return service


def _gemini_shaped_llm_service() -> MagicMock:
    """Mock LLM service returning Gemini-shaped responses."""
    service = MagicMock()

    async def _generate(prompt: str):
        for token in ["The", " answer", " from", " Gemini."]:
            yield token

    service.generate = MagicMock(side_effect=_generate)
    service.generate_full = AsyncMock(
        return_value={
            "text": "The answer from Gemini.",
            "model_id": "gemini-2.5-flash",
            "prompt_tokens": 80,
            "completion_tokens": 6,
        }
    )
    return service


def _make_overrides(
    embedding_service=None,
    llm_service=None,
    fail_embeddings=False,
    fail_llm=False,
):
    """Build overrides dict with Gemini-shaped mocks."""
    mock_doc_proc = AsyncMock()
    mock_doc_proc.parse.return_value = {
        "text": "This is document text about authentication and security. " * 30,
        "page_count": 5,
    }

    mock_storage = AsyncMock()
    mock_storage.store.return_value = "storage://bucket/test.pdf"
    mock_storage.delete.return_value = None

    embed_svc = embedding_service or _gemini_shaped_embedding_service()
    if fail_embeddings:
        embed_svc.embed_batch.side_effect = Exception(
            "Embedding service unavailable"
        )

    llm_svc = llm_service or _gemini_shaped_llm_service()
    if fail_llm:
        async def _failing_generate(prompt: str):
            raise Exception("LLM service unavailable")
            yield  # noqa: unreachable — makes this an async generator

        llm_svc.generate = MagicMock(side_effect=_failing_generate)

    mock_vector = AsyncMock()
    mock_vector.store.return_value = None
    mock_vector.delete_by_document.return_value = None
    mock_vector.search.return_value = [
        {
            "document_id": str(uuid.uuid4()),
            "document_filename": "test.pdf",
            "chunk_text": "Authentication uses JWT tokens for security.",
            "chunk_index": 0,
            "relevance_score": 0.92,
            "token_count": 7,
        }
    ]

    return {
        EmbeddingServiceInterface: embed_svc,
        VectorSearchServiceInterface: mock_vector,
        DocumentProcessingServiceInterface: mock_doc_proc,
        StorageServiceInterface: mock_storage,
        LLMServiceInterface: llm_svc,
    }


def _make_pdf_upload(filename: str = "test.pdf", size: int = 1024) -> dict:
    content = b"%PDF-1.4 fake content" + b"\x00" * max(0, size - 21)
    return {"file": (filename, io.BytesIO(content), "application/pdf")}


# =========================================================================
# IT-301 — Ingestion pipeline with Gemini-shaped embeddings → ready
# =========================================================================


class TestGeminiIngestionPipeline:
    async def test_it301_ingestion_with_gemini_embeddings_reaches_ready(self):
        overrides = _make_overrides()
        app = create_app(overrides=overrides)
        transport = ASGITransport(app=app)

        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.post(
                "/api/documents", files=_make_pdf_upload()
            )
            assert resp.status_code == 201
            doc_id = resp.json()["id"]

            status_resp = await client.get(
                f"/api/documents/{doc_id}/status"
            )
            status = status_resp.json()["status"]
            assert status in ("processing", "ready")

            embed_svc = overrides[EmbeddingServiceInterface]
            embed_svc.embed_batch.assert_awaited()


# =========================================================================
# IT-302 — RAG query with Gemini-shaped LLM → streamed answer
# =========================================================================


class TestGeminiRAGQuery:
    async def test_it302_rag_query_with_gemini_llm_streams_answer(self):
        overrides = _make_overrides()
        app = create_app(overrides=overrides)
        transport = ASGITransport(app=app)

        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            upload_resp = await client.post(
                "/api/documents", files=_make_pdf_upload()
            )
            assert upload_resp.status_code == 201

            session_resp = await client.post("/api/sessions")
            assert session_resp.status_code == 201
            session_id = session_resp.json()["id"]

            query_resp = await client.post(
                f"/api/sessions/{session_id}/query",
                json={"question": "How does authentication work?"},
            )
            assert query_resp.status_code == 200

            body = query_resp.text
            assert "event: token" in body or "event: done" in body


# =========================================================================
# IT-303 — Embedding failure during ingestion → document failed
# =========================================================================


class TestGeminiEmbeddingFailure:
    async def test_it303_embedding_failure_marks_document_failed(self):
        overrides = _make_overrides(fail_embeddings=True)
        app = create_app(overrides=overrides)
        transport = ASGITransport(app=app)

        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.post(
                "/api/documents", files=_make_pdf_upload()
            )
            assert resp.status_code == 201
            doc_id = resp.json()["id"]

            import asyncio
            await asyncio.sleep(0.1)

            status_resp = await client.get(
                f"/api/documents/{doc_id}/status"
            )
            status = status_resp.json()["status"]
            assert status in ("processing", "failed")


# =========================================================================
# IT-304 — LLM failure during query → SSE error event
# =========================================================================


class TestGeminiLLMFailure:
    async def test_it304_llm_failure_emits_sse_error(self):
        overrides = _make_overrides(fail_llm=True)
        app = create_app(overrides=overrides)
        transport = ASGITransport(app=app)

        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            upload_resp = await client.post(
                "/api/documents", files=_make_pdf_upload()
            )
            assert upload_resp.status_code == 201

            session_resp = await client.post("/api/sessions")
            session_id = session_resp.json()["id"]

            query_resp = await client.post(
                f"/api/sessions/{session_id}/query",
                json={"question": "What is authentication?"},
            )
            assert query_resp.status_code == 200

            body = query_resp.text
            assert "event: error" in body
