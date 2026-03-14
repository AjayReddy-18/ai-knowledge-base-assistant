"""
Unit tests for the Embedding domain entity.

Covers:
  - UT-040  chunkIndex must be ≥ 0
  - UT-041  chunkText must be non-empty
  - UT-042  vector dimension must match configured model dimension

(Constitution Principle III — Unit Tests)
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone

import pytest

from app.domain.entities.embedding import Embedding

EXPECTED_DIMENSION = 1536


class TestEmbeddingInvariants:
    """Construction-time validation for Embedding entity."""

    def test_ut040_chunk_index_negative_rejected(
        self, make_embedding_attrs: dict
    ) -> None:
        """UT-040: chunkIndex = -1 MUST be rejected."""
        attrs = {**make_embedding_attrs, "chunk_index": -1}
        with pytest.raises(ValueError, match="chunk_index"):
            Embedding(**attrs)

    def test_chunk_index_zero_accepted(self, make_embedding_attrs: dict) -> None:
        attrs = {**make_embedding_attrs, "chunk_index": 0}
        emb = Embedding(**attrs)
        assert emb.chunk_index == 0

    def test_chunk_index_positive_accepted(self, make_embedding_attrs: dict) -> None:
        attrs = {**make_embedding_attrs, "chunk_index": 42}
        emb = Embedding(**attrs)
        assert emb.chunk_index == 42

    def test_ut041_empty_chunk_text_rejected(
        self, make_embedding_attrs: dict
    ) -> None:
        """UT-041: chunkText = '' MUST be rejected."""
        attrs = {**make_embedding_attrs, "chunk_text": ""}
        with pytest.raises(ValueError, match="chunk_text"):
            Embedding(**attrs)

    def test_whitespace_only_chunk_text_rejected(
        self, make_embedding_attrs: dict
    ) -> None:
        attrs = {**make_embedding_attrs, "chunk_text": "   "}
        with pytest.raises(ValueError, match="chunk_text"):
            Embedding(**attrs)

    def test_ut042_vector_dimension_mismatch_rejected(
        self, make_embedding_attrs: dict
    ) -> None:
        """UT-042: vector with 768 dims when model expects 1536 MUST be rejected."""
        attrs = {**make_embedding_attrs, "vector": [0.1] * 768}
        with pytest.raises(ValueError, match="vector"):
            Embedding(**attrs, expected_dimension=EXPECTED_DIMENSION)

    def test_correct_dimension_accepted(self, make_embedding_attrs: dict) -> None:
        attrs = {**make_embedding_attrs, "vector": [0.1] * EXPECTED_DIMENSION}
        emb = Embedding(**attrs, expected_dimension=EXPECTED_DIMENSION)
        assert len(emb.vector) == EXPECTED_DIMENSION

    def test_empty_vector_rejected(self, make_embedding_attrs: dict) -> None:
        attrs = {**make_embedding_attrs, "vector": []}
        with pytest.raises(ValueError, match="vector"):
            Embedding(**attrs, expected_dimension=EXPECTED_DIMENSION)

    def test_valid_embedding_accepted(self, make_embedding_attrs: dict) -> None:
        emb = Embedding(**make_embedding_attrs, expected_dimension=EXPECTED_DIMENSION)
        assert emb.document_id == make_embedding_attrs["document_id"]
        assert emb.chunk_text == make_embedding_attrs["chunk_text"]
