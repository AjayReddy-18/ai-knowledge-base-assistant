"""
Root conftest — shared fixtures available to all test layers.

Every external service is represented by a mock factory so that no test
ever makes a real network call (Constitution Principle XII).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest

EMBEDDING_DIMENSION = 1536


# ---------------------------------------------------------------------------
# Domain entity factories — Feature 001
# ---------------------------------------------------------------------------


@pytest.fixture()
def make_document_attrs() -> dict[str, Any]:
    """Minimal valid attribute dict for constructing a Document."""
    return {
        "id": uuid.uuid4(),
        "filename": "report.pdf",
        "mime_type": "application/pdf",
        "file_size": 1_048_576,
        "page_count": None,
        "status": "uploading",
        "failure_reason": None,
        "chunk_count": 0,
        "embedding_count": 0,
        "uploaded_at": datetime.now(timezone.utc),
        "processed_at": None,
    }


@pytest.fixture()
def make_embedding_attrs() -> dict[str, Any]:
    """Minimal valid attribute dict for constructing an Embedding."""
    return {
        "id": uuid.uuid4(),
        "document_id": uuid.uuid4(),
        "knowledge_index_id": uuid.uuid4(),
        "chunk_index": 0,
        "chunk_text": "The quick brown fox jumps over the lazy dog.",
        "token_count": 9,
        "vector": [0.1] * EMBEDDING_DIMENSION,
        "created_at": datetime.now(timezone.utc),
    }


@pytest.fixture()
def make_knowledge_index_attrs() -> dict[str, Any]:
    """Minimal valid attribute dict for constructing a KnowledgeIndex."""
    return {
        "id": uuid.uuid4(),
        "name": "default",
        "document_count": 0,
        "embedding_count": 0,
        "embedding_dimension": EMBEDDING_DIMENSION,
        "status": "active",
        "created_at": datetime.now(timezone.utc),
        "updated_at": datetime.now(timezone.utc),
    }


# ---------------------------------------------------------------------------
# Service mocks — Constitution Principle X (AI Integration Boundaries)
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_embedding_service() -> AsyncMock:
    """Mock EmbeddingService that returns fixed-dimension vectors."""
    service = AsyncMock()
    service.embed.return_value = [0.1] * EMBEDDING_DIMENSION
    service.embed_batch.return_value = [
        [0.1] * EMBEDDING_DIMENSION,
        [0.2] * EMBEDDING_DIMENSION,
    ]
    return service


@pytest.fixture()
def mock_vector_search_service() -> AsyncMock:
    """Mock VectorSearchService with store, delete, and search."""
    service = AsyncMock()
    service.store.return_value = None
    service.delete_by_document.return_value = None
    service.search.return_value = []
    return service


@pytest.fixture()
def mock_document_processing_service() -> AsyncMock:
    """Mock DocumentProcessingService that returns canned text."""
    service = AsyncMock()
    service.parse.return_value = {
        "text": "This is the extracted document text. " * 50,
        "page_count": 10,
    }
    return service


@pytest.fixture()
def mock_storage_service() -> AsyncMock:
    """Mock StorageService for raw file persistence."""
    service = AsyncMock()
    service.store.return_value = "storage://bucket/report.pdf"
    service.delete.return_value = None
    return service


@pytest.fixture()
def mock_document_repository() -> AsyncMock:
    """Mock repository for Document persistence."""
    repo = AsyncMock()
    repo.save.return_value = None
    repo.find_by_id.return_value = None
    repo.find_all.return_value = []
    repo.delete.return_value = None
    return repo


@pytest.fixture()
def mock_embedding_repository() -> AsyncMock:
    """Mock repository for Embedding persistence."""
    repo = AsyncMock()
    repo.save_batch.return_value = None
    repo.delete_by_document_id.return_value = None
    repo.count_by_document_id.return_value = 0
    return repo


# ---------------------------------------------------------------------------
# Service mocks — Feature 002 (Chat & RAG Pipeline)
# ---------------------------------------------------------------------------


@pytest.fixture()
def mock_llm_service() -> AsyncMock:
    """Mock LLMService that yields deterministic tokens."""
    service = AsyncMock()

    async def _generate(prompt: str):
        for token in ["The", " answer", " is", " 42."]:
            yield token

    service.generate = MagicMock(side_effect=_generate)
    service.generate_full.return_value = {
        "text": "The answer is 42.",
        "model_id": "gpt-4",
        "prompt_tokens": 100,
        "completion_tokens": 5,
    }
    return service
