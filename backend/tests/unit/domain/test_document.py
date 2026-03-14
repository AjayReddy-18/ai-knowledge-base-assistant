"""
Unit tests for the Document domain entity.

Covers:
  - UT-020 … UT-025  Status transition rules
  - UT-030 … UT-033  Entity invariants

All tests target deterministic domain logic with zero external calls
(Constitution Principle III — Unit Tests).
"""

from __future__ import annotations

import uuid
from copy import deepcopy
from datetime import datetime, timezone

import pytest

from app.domain.entities.document import Document, DocumentStatus, InvalidStatusTransition


# =========================================================================
# Helpers
# =========================================================================

def _doc(overrides: dict | None = None, **kw) -> Document:
    """Build a Document with sensible defaults, applying *overrides*."""
    attrs = {
        "id": uuid.uuid4(),
        "filename": "test.pdf",
        "mime_type": "application/pdf",
        "file_size": 1024,
        "page_count": None,
        "status": DocumentStatus.UPLOADING,
        "failure_reason": None,
        "chunk_count": 0,
        "embedding_count": 0,
        "uploaded_at": datetime.now(timezone.utc),
        "processed_at": None,
    }
    attrs.update(overrides or {})
    attrs.update(kw)
    return Document(**attrs)


# =========================================================================
# UT-020 … UT-025 — Status Transitions
# =========================================================================


class TestStatusTransitions:
    """Verify the state-machine rules on Document.status."""

    def test_ut020_uploading_to_processing(self) -> None:
        """UT-020: uploading → processing is valid."""
        doc = _doc(status=DocumentStatus.UPLOADING)
        doc.transition_to(DocumentStatus.PROCESSING)
        assert doc.status == DocumentStatus.PROCESSING

    def test_ut021_processing_to_ready(self) -> None:
        """UT-021: processing → ready is valid and sets processedAt."""
        doc = _doc(status=DocumentStatus.PROCESSING)
        doc.transition_to(DocumentStatus.READY, page_count=10)
        assert doc.status == DocumentStatus.READY
        assert doc.processed_at is not None
        assert doc.page_count == 10

    def test_ut022_processing_to_failed(self) -> None:
        """UT-022: processing → failed is valid and sets failureReason."""
        doc = _doc(status=DocumentStatus.PROCESSING)
        doc.transition_to(
            DocumentStatus.FAILED,
            failure_reason="Unable to extract text from document.",
        )
        assert doc.status == DocumentStatus.FAILED
        assert doc.failure_reason == "Unable to extract text from document."
        assert doc.processed_at is not None

    def test_ut023_ready_to_processing_is_invalid(self) -> None:
        """UT-023: ready → processing MUST be rejected."""
        doc = _doc(
            status=DocumentStatus.READY,
            page_count=5,
            processed_at=datetime.now(timezone.utc),
        )
        with pytest.raises(InvalidStatusTransition):
            doc.transition_to(DocumentStatus.PROCESSING)

    def test_ut024_uploading_to_ready_is_invalid(self) -> None:
        """UT-024: uploading → ready MUST be rejected (must go through processing)."""
        doc = _doc(status=DocumentStatus.UPLOADING)
        with pytest.raises(InvalidStatusTransition):
            doc.transition_to(DocumentStatus.READY, page_count=1)

    def test_ut025_failed_requires_reason(self) -> None:
        """UT-025: Transition to failed without a reason MUST be rejected."""
        doc = _doc(status=DocumentStatus.PROCESSING)
        with pytest.raises(ValueError, match="failure_reason"):
            doc.transition_to(DocumentStatus.FAILED)

    def test_failed_to_processing_is_invalid(self) -> None:
        doc = _doc(
            status=DocumentStatus.FAILED,
            failure_reason="bad",
            processed_at=datetime.now(timezone.utc),
        )
        with pytest.raises(InvalidStatusTransition):
            doc.transition_to(DocumentStatus.PROCESSING)

    def test_ready_to_failed_is_invalid(self) -> None:
        doc = _doc(
            status=DocumentStatus.READY,
            page_count=5,
            processed_at=datetime.now(timezone.utc),
        )
        with pytest.raises(InvalidStatusTransition):
            doc.transition_to(DocumentStatus.FAILED, failure_reason="late error")

    def test_uploading_to_failed_is_invalid(self) -> None:
        """Must pass through processing first."""
        doc = _doc(status=DocumentStatus.UPLOADING)
        with pytest.raises(InvalidStatusTransition):
            doc.transition_to(DocumentStatus.FAILED, failure_reason="boom")


# =========================================================================
# UT-030 … UT-033 — Entity Invariants
# =========================================================================


class TestDocumentInvariants:
    """Verify construction-time validation rules for Document."""

    def test_ut030_file_size_must_be_positive(self, make_document_attrs: dict) -> None:
        """UT-030: fileSize = 0 MUST be rejected."""
        attrs = {**make_document_attrs, "file_size": 0}
        with pytest.raises(ValueError, match="file_size"):
            Document(**attrs)

    def test_negative_file_size_rejected(self, make_document_attrs: dict) -> None:
        attrs = {**make_document_attrs, "file_size": -100}
        with pytest.raises(ValueError, match="file_size"):
            Document(**attrs)

    def test_ut031_failure_reason_null_when_not_failed(
        self, make_document_attrs: dict
    ) -> None:
        """UT-031: status=ready with failureReason set MUST be rejected."""
        attrs = {
            **make_document_attrs,
            "status": "ready",
            "failure_reason": "oops",
            "page_count": 5,
            "processed_at": datetime.now(timezone.utc),
        }
        with pytest.raises(ValueError, match="failure_reason"):
            Document(**attrs)

    def test_ut032_failure_reason_required_when_failed(
        self, make_document_attrs: dict
    ) -> None:
        """UT-032: status=failed with failureReason=None MUST be rejected."""
        attrs = {
            **make_document_attrs,
            "status": "failed",
            "failure_reason": None,
            "processed_at": datetime.now(timezone.utc),
        }
        with pytest.raises(ValueError, match="failure_reason"):
            Document(**attrs)

    def test_ut033_page_count_required_when_ready(
        self, make_document_attrs: dict
    ) -> None:
        """UT-033: status=ready with pageCount=None MUST be rejected."""
        attrs = {
            **make_document_attrs,
            "status": "ready",
            "page_count": None,
            "processed_at": datetime.now(timezone.utc),
        }
        with pytest.raises(ValueError, match="page_count"):
            Document(**attrs)

    def test_valid_ready_document_accepted(self, make_document_attrs: dict) -> None:
        attrs = {
            **make_document_attrs,
            "status": "ready",
            "page_count": 10,
            "chunk_count": 45,
            "embedding_count": 45,
            "processed_at": datetime.now(timezone.utc),
        }
        doc = Document(**attrs)
        assert doc.status == DocumentStatus.READY

    def test_valid_failed_document_accepted(self, make_document_attrs: dict) -> None:
        attrs = {
            **make_document_attrs,
            "status": "failed",
            "failure_reason": "Something broke",
            "processed_at": datetime.now(timezone.utc),
        }
        doc = Document(**attrs)
        assert doc.status == DocumentStatus.FAILED
        assert doc.failure_reason == "Something broke"

    def test_valid_uploading_document_accepted(self, make_document_attrs: dict) -> None:
        doc = Document(**make_document_attrs)
        assert doc.status == DocumentStatus.UPLOADING
        assert doc.failure_reason is None
        assert doc.page_count is None
