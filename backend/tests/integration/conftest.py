"""
Integration test conftest — provides a FastAPI TestClient wired with
real internal components but mocked external services.

External services mocked (Constitution Principle XII):
  - EmbeddingService
  - VectorSearchService
  - DocumentProcessingService
  - StorageService

Internal wiring is real:
  - API routes → Application services → Domain logic
"""

from __future__ import annotations

import io
from unittest.mock import AsyncMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.services.interfaces.embedding_service import EmbeddingServiceInterface
from app.services.interfaces.vector_search_service import VectorSearchServiceInterface
from app.services.interfaces.document_processing_service import (
    DocumentProcessingServiceInterface,
)
from app.services.interfaces.storage_service import StorageServiceInterface

EMBEDDING_DIMENSION = 1536


@pytest.fixture()
def mock_externals(
    mock_embedding_service: AsyncMock,
    mock_vector_search_service: AsyncMock,
    mock_document_processing_service: AsyncMock,
    mock_storage_service: AsyncMock,
) -> dict:
    """Bundle all external service mocks for injection."""
    return {
        EmbeddingServiceInterface: mock_embedding_service,
        VectorSearchServiceInterface: mock_vector_search_service,
        DocumentProcessingServiceInterface: mock_document_processing_service,
        StorageServiceInterface: mock_storage_service,
    }


@pytest.fixture()
async def client(mock_externals: dict) -> AsyncClient:
    """Async HTTP client backed by the real FastAPI app with mocked externals."""
    app = create_app(overrides=mock_externals)
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c


def make_pdf_upload(
    filename: str = "report.pdf",
    size: int = 1024,
    content_type: str = "application/pdf",
) -> dict:
    """Create a multipart file upload payload for httpx."""
    content = b"%PDF-1.4 fake content" + b"\x00" * max(0, size - 21)
    return {
        "file": (filename, io.BytesIO(content), content_type),
    }
