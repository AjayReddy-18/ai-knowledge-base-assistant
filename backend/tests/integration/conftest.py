"""
Integration test conftest — provides a FastAPI TestClient wired with
real internal components but mocked external services.

External services mocked (Constitution Principle XII):
  - EmbeddingService
  - VectorSearchService
  - DocumentProcessingService
  - StorageService
  - LLMService

Internal wiring is real:
  - API routes → Application services → Domain logic
"""

from __future__ import annotations

import io
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import ASGITransport, AsyncClient

from app.main import create_app
from app.services.interfaces.embedding_service import EmbeddingServiceInterface
from app.services.interfaces.vector_search_service import VectorSearchServiceInterface
from app.services.interfaces.document_processing_service import (
    DocumentProcessingServiceInterface,
)
from app.services.interfaces.storage_service import StorageServiceInterface

try:
    from app.services.interfaces.llm_service import LLMServiceInterface

    _HAS_LLM_INTERFACE = True
except ImportError:
    _HAS_LLM_INTERFACE = False

EMBEDDING_DIMENSION = 1536


@pytest.fixture()
def mock_externals(
    mock_embedding_service: AsyncMock,
    mock_vector_search_service: AsyncMock,
    mock_document_processing_service: AsyncMock,
    mock_storage_service: AsyncMock,
    mock_llm_service: AsyncMock,
) -> dict:
    """Bundle all external service mocks for injection."""
    externals: dict = {
        EmbeddingServiceInterface: mock_embedding_service,
        VectorSearchServiceInterface: mock_vector_search_service,
        DocumentProcessingServiceInterface: mock_document_processing_service,
        StorageServiceInterface: mock_storage_service,
    }
    if _HAS_LLM_INTERFACE:
        externals[LLMServiceInterface] = mock_llm_service
    return externals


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


def make_search_results(count: int = 3) -> list[dict]:
    """Create deterministic vector search results for RAG pipeline tests."""
    results = []
    for i in range(count):
        results.append({
            "document_id": str(uuid.uuid4()),
            "document_filename": f"doc{i}.pdf",
            "chunk_text": f"Relevant chunk {i} about authentication and security.",
            "chunk_index": i,
            "relevance_score": round(0.95 - i * 0.1, 2),
            "token_count": 8,
        })
    return results
