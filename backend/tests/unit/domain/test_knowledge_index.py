"""
Unit tests for the KnowledgeIndex domain entity.

Validates construction invariants specified in the domain model.
"""

from __future__ import annotations

import pytest

from app.domain.entities.knowledge_index import KnowledgeIndex, KnowledgeIndexStatus


class TestKnowledgeIndexInvariants:

    def test_valid_active_index(self, make_knowledge_index_attrs: dict) -> None:
        idx = KnowledgeIndex(**make_knowledge_index_attrs)
        assert idx.status == KnowledgeIndexStatus.ACTIVE
        assert idx.embedding_dimension > 0

    def test_name_must_be_non_empty(self, make_knowledge_index_attrs: dict) -> None:
        attrs = {**make_knowledge_index_attrs, "name": ""}
        with pytest.raises(ValueError, match="name"):
            KnowledgeIndex(**attrs)

    def test_embedding_dimension_must_be_positive(
        self, make_knowledge_index_attrs: dict
    ) -> None:
        attrs = {**make_knowledge_index_attrs, "embedding_dimension": 0}
        with pytest.raises(ValueError, match="embedding_dimension"):
            KnowledgeIndex(**attrs)

    def test_document_count_cannot_be_negative(
        self, make_knowledge_index_attrs: dict
    ) -> None:
        attrs = {**make_knowledge_index_attrs, "document_count": -1}
        with pytest.raises(ValueError, match="document_count"):
            KnowledgeIndex(**attrs)

    def test_embedding_count_cannot_be_negative(
        self, make_knowledge_index_attrs: dict
    ) -> None:
        attrs = {**make_knowledge_index_attrs, "embedding_count": -1}
        with pytest.raises(ValueError, match="embedding_count"):
            KnowledgeIndex(**attrs)
