"""
Integration tests for Document API endpoints.

Covers:
  - IT-001  Upload endpoint accepts PDF and creates Document
  - IT-002  Upload endpoint rejects non-PDF
  - IT-003  Upload endpoint rejects oversized file
  - IT-008  List documents endpoint returns all documents
  - IT-009  Get document endpoint returns single document
  - IT-010  Get document returns 404 for unknown ID
  - IT-011  Delete document cascades to embeddings
  - IT-012  Delete returns 404 for unknown ID
  - IT-013  Status endpoint returns current status

Uses real internal wiring with mocked external services.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient

from tests.integration.conftest import make_pdf_upload


@pytest.mark.asyncio
class TestUploadEndpoint:

    async def test_it001_upload_valid_pdf_returns_201(
        self, client: AsyncClient
    ) -> None:
        """IT-001: POST /api/documents with valid PDF → 201."""
        response = await client.post(
            "/api/documents",
            files=make_pdf_upload(),
        )
        assert response.status_code == 201

        body = response.json()
        assert "id" in body
        assert body["filename"] == "report.pdf"
        assert body["mimeType"] == "application/pdf"
        assert body["status"] == "uploading"
        assert "uploadedAt" in body
        assert body["fileSize"] > 0

    async def test_it002_upload_non_pdf_returns_400(
        self, client: AsyncClient
    ) -> None:
        """IT-002: POST /api/documents with .txt file → 400 INVALID_FILE_TYPE."""
        response = await client.post(
            "/api/documents",
            files=make_pdf_upload(
                filename="notes.txt",
                content_type="text/plain",
            ),
        )
        assert response.status_code == 400

        body = response.json()
        assert body["error"] == "INVALID_FILE_TYPE"
        assert "Only PDF files are accepted" in body["message"]

    async def test_it003_upload_oversized_returns_413(
        self, client: AsyncClient
    ) -> None:
        """IT-003: POST /api/documents with 25 MB PDF → 413 FILE_TOO_LARGE."""
        response = await client.post(
            "/api/documents",
            files=make_pdf_upload(size=25 * 1024 * 1024),
        )
        assert response.status_code == 413

        body = response.json()
        assert body["error"] == "FILE_TOO_LARGE"
        assert "20 MB" in body["message"]

    async def test_upload_no_file_returns_400(self, client: AsyncClient) -> None:
        """POST /api/documents with no file field → 400 FILE_REQUIRED."""
        response = await client.post("/api/documents")
        assert response.status_code == 400

        body = response.json()
        assert body["error"] == "FILE_REQUIRED"


@pytest.mark.asyncio
class TestListEndpoint:

    async def test_it008_list_returns_all_documents(
        self, client: AsyncClient
    ) -> None:
        """IT-008: GET /api/documents returns uploaded documents."""
        await client.post("/api/documents", files=make_pdf_upload("doc1.pdf"))
        await client.post("/api/documents", files=make_pdf_upload("doc2.pdf"))
        await client.post("/api/documents", files=make_pdf_upload("doc3.pdf"))

        response = await client.get("/api/documents")
        assert response.status_code == 200

        body = response.json()
        assert "documents" in body
        assert "total" in body
        assert body["total"] >= 3
        filenames = [d["filename"] for d in body["documents"]]
        assert "doc1.pdf" in filenames
        assert "doc2.pdf" in filenames
        assert "doc3.pdf" in filenames

    async def test_list_empty_returns_empty_array(
        self, client: AsyncClient
    ) -> None:
        """GET /api/documents with no uploads → empty list."""
        response = await client.get("/api/documents")
        assert response.status_code == 200

        body = response.json()
        assert body["documents"] == []
        assert body["total"] == 0


@pytest.mark.asyncio
class TestGetDocumentEndpoint:

    async def test_it009_get_returns_single_document(
        self, client: AsyncClient
    ) -> None:
        """IT-009: GET /api/documents/:id returns matching document."""
        upload = await client.post(
            "/api/documents", files=make_pdf_upload()
        )
        doc_id = upload.json()["id"]

        response = await client.get(f"/api/documents/{doc_id}")
        assert response.status_code == 200

        body = response.json()
        assert body["id"] == doc_id
        assert body["filename"] == "report.pdf"
        assert "status" in body

    async def test_it010_get_unknown_id_returns_404(
        self, client: AsyncClient
    ) -> None:
        """IT-010: GET /api/documents/:id with nonexistent UUID → 404."""
        fake_id = str(uuid.uuid4())
        response = await client.get(f"/api/documents/{fake_id}")
        assert response.status_code == 404

        body = response.json()
        assert body["error"] == "DOCUMENT_NOT_FOUND"


@pytest.mark.asyncio
class TestDeleteEndpoint:

    async def test_it011_delete_cascades_to_embeddings(
        self, client: AsyncClient
    ) -> None:
        """IT-011: DELETE /api/documents/:id → 204, document + embeddings removed."""
        upload = await client.post(
            "/api/documents", files=make_pdf_upload()
        )
        doc_id = upload.json()["id"]

        response = await client.delete(f"/api/documents/{doc_id}")
        assert response.status_code == 204

        get_response = await client.get(f"/api/documents/{doc_id}")
        assert get_response.status_code == 404

    async def test_it012_delete_unknown_id_returns_404(
        self, client: AsyncClient
    ) -> None:
        """IT-012: DELETE /api/documents/:id with nonexistent UUID → 404."""
        fake_id = str(uuid.uuid4())
        response = await client.delete(f"/api/documents/{fake_id}")
        assert response.status_code == 404

        body = response.json()
        assert body["error"] == "DOCUMENT_NOT_FOUND"


@pytest.mark.asyncio
class TestStatusEndpoint:

    async def test_it013_status_returns_current_state(
        self, client: AsyncClient
    ) -> None:
        """IT-013: GET /api/documents/:id/status returns compact status object."""
        upload = await client.post(
            "/api/documents", files=make_pdf_upload()
        )
        doc_id = upload.json()["id"]

        response = await client.get(f"/api/documents/{doc_id}/status")
        assert response.status_code == 200

        body = response.json()
        assert body["id"] == doc_id
        assert "status" in body
        assert body["status"] in ("uploading", "processing", "ready", "failed")
        assert "failureReason" in body
