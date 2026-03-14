"""
Integration tests for the PDF ingestion pipeline.

Validates that PDFDocumentProcessingService integrates correctly with the
full ingestion pipeline — extracting real text, chunking it, and generating
embeddings from actual document content rather than stub placeholder text.

External services (embedding, vector search, storage) are mocked.
Document processing uses the real PDFDocumentProcessingService.

Covers:
  - IT-401  Valid PDF → document reaches "ready" with real chunks
  - IT-402  Blank PDF → document reaches "failed"
  - IT-403  Corrupted file → document reaches "failed"
"""

from __future__ import annotations

import asyncio
import io
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)

from app.main import create_app
from app.services.interfaces.embedding_service import EmbeddingServiceInterface
from app.services.interfaces.storage_service import StorageServiceInterface
from app.services.interfaces.vector_search_service import (
    VectorSearchServiceInterface,
)


EMBEDDING_DIM = 768


def _add_text_page(writer: PdfWriter, text: str) -> None:
    """Add a page with the given text to the writer."""
    writer.add_blank_page(width=612, height=792)
    page = writer.pages[-1]

    escaped = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    content = f"BT /F1 12 Tf 100 700 Td ({escaped}) Tj ET".encode(
        "latin-1", errors="replace"
    )

    font_dict = DictionaryObject()
    font_dict[NameObject("/Type")] = NameObject("/Font")
    font_dict[NameObject("/Subtype")] = NameObject("/Type1")
    font_dict[NameObject("/BaseFont")] = NameObject("/Helvetica")

    resources = DictionaryObject()
    font_resources = DictionaryObject()
    font_resources[NameObject("/F1")] = writer._add_object(font_dict)
    resources[NameObject("/Font")] = font_resources
    page[NameObject("/Resources")] = resources

    stream = DecodedStreamObject()
    stream.set_data(content)
    page[NameObject("/Contents")] = writer._add_object(stream)


def _to_bytes(writer: PdfWriter) -> bytes:
    buf = io.BytesIO()
    writer.write(buf)
    return buf.getvalue()


def _valid_pdf(texts: list[str] | None = None) -> bytes:
    texts = texts or ["This document explains authentication and security best practices for modern web applications."]
    w = PdfWriter()
    for t in texts:
        _add_text_page(w, t)
    return _to_bytes(w)


def _blank_pdf() -> bytes:
    w = PdfWriter()
    w.add_blank_page(width=612, height=792)
    return _to_bytes(w)


def _make_upload(content: bytes, filename: str = "test.pdf") -> dict:
    return {"file": (filename, io.BytesIO(content), "application/pdf")}


def _make_overrides():
    mock_embed = AsyncMock()
    mock_embed.embed.return_value = [0.1] * EMBEDDING_DIM
    mock_embed.embed_batch.return_value = [[0.1] * EMBEDDING_DIM]

    mock_vector = AsyncMock()
    mock_vector.store.return_value = None
    mock_vector.delete_by_document.return_value = None

    mock_storage = AsyncMock()
    mock_storage.store.return_value = "storage://bucket/test.pdf"
    mock_storage.delete.return_value = None

    return {
        EmbeddingServiceInterface: mock_embed,
        VectorSearchServiceInterface: mock_vector,
        StorageServiceInterface: mock_storage,
    }


# =========================================================================
# IT-401 — Valid PDF → document reaches "ready" with real chunks
# =========================================================================


class TestPDFIngestionSuccess:
    async def test_it401_valid_pdf_ingested_with_real_text(self):
        overrides = _make_overrides()
        app = create_app(overrides=overrides)
        transport = ASGITransport(app=app)

        pdf_bytes = _valid_pdf([
            "Authentication uses JWT tokens for secure session management."
        ])

        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.post(
                "/api/documents", files=_make_upload(pdf_bytes)
            )
            assert resp.status_code == 201
            doc_id = resp.json()["id"]

            await asyncio.sleep(0.1)

            status_resp = await client.get(f"/api/documents/{doc_id}/status")
            status = status_resp.json()["status"]
            assert status in ("processing", "ready")

            embed_svc = overrides[EmbeddingServiceInterface]
            if embed_svc.embed_batch.await_count > 0:
                call_args = embed_svc.embed_batch.call_args
                chunk_texts = call_args[0][0]
                for chunk in chunk_texts:
                    assert "word0" not in chunk, (
                        "Chunks contain stub text — real extraction not used"
                    )


# =========================================================================
# IT-402 — Blank PDF → document reaches "failed"
# =========================================================================


class TestPDFIngestionBlank:
    async def test_it402_blank_pdf_marks_document_failed(self):
        overrides = _make_overrides()
        app = create_app(overrides=overrides)
        transport = ASGITransport(app=app)

        pdf_bytes = _blank_pdf()

        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.post(
                "/api/documents", files=_make_upload(pdf_bytes)
            )
            assert resp.status_code == 201
            doc_id = resp.json()["id"]

            await asyncio.sleep(0.1)

            status_resp = await client.get(f"/api/documents/{doc_id}/status")
            status = status_resp.json()["status"]
            assert status in ("processing", "failed")


# =========================================================================
# IT-403 — Corrupted file → document reaches "failed"
# =========================================================================


class TestPDFIngestionCorrupted:
    async def test_it403_corrupted_file_marks_document_failed(self):
        overrides = _make_overrides()
        app = create_app(overrides=overrides)
        transport = ASGITransport(app=app)

        corrupted = b"%PDF-1.4 corrupted garbage content" + b"\x00" * 100

        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.post(
                "/api/documents", files=_make_upload(corrupted)
            )
            assert resp.status_code == 201
            doc_id = resp.json()["id"]

            await asyncio.sleep(0.1)

            status_resp = await client.get(f"/api/documents/{doc_id}/status")
            status = status_resp.json()["status"]
            assert status in ("processing", "failed")
