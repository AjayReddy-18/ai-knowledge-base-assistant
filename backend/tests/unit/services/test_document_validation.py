"""
Unit tests for document upload validation logic.

Covers:
  - UT-001  Accept valid PDF by MIME type
  - UT-002  Reject non-PDF MIME type
  - UT-003  Reject file exceeding 20 MB
  - UT-004  Accept file at exactly 20 MB
  - UT-005  Reject empty file (0 bytes)
  - UT-006  Reject missing file

Validation is pure deterministic logic — no external calls.
"""

from __future__ import annotations

import pytest

from app.services.document_validator import (
    DocumentValidationError,
    validate_upload,
)

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


def _fake_file(
    *,
    filename: str = "report.pdf",
    content_type: str = "application/pdf",
    size: int = 5 * 1024 * 1024,
) -> dict:
    """Produce a dict mimicking the essential upload-file attributes."""
    return {
        "filename": filename,
        "content_type": content_type,
        "size": size,
    }


class TestDocumentValidation:

    # --- UT-001 ---
    def test_ut001_accept_valid_pdf(self) -> None:
        """Valid PDF with application/pdf MIME and 5 MB passes validation."""
        result = validate_upload(_fake_file())
        assert result is None  # no error

    # --- UT-002 ---
    def test_ut002_reject_non_pdf_mime(self) -> None:
        """File with text/plain MIME MUST be rejected."""
        with pytest.raises(DocumentValidationError) as exc:
            validate_upload(
                _fake_file(filename="notes.txt", content_type="text/plain")
            )
        assert exc.value.code == "INVALID_FILE_TYPE"
        assert "Only PDF files are accepted" in exc.value.message

    def test_reject_image_mime(self) -> None:
        with pytest.raises(DocumentValidationError) as exc:
            validate_upload(
                _fake_file(filename="photo.png", content_type="image/png")
            )
        assert exc.value.code == "INVALID_FILE_TYPE"

    # --- UT-003 ---
    def test_ut003_reject_oversized_file(self) -> None:
        """File at 21 MB MUST be rejected."""
        with pytest.raises(DocumentValidationError) as exc:
            validate_upload(_fake_file(size=21 * 1024 * 1024))
        assert exc.value.code == "FILE_TOO_LARGE"
        assert "20 MB" in exc.value.message

    # --- UT-004 ---
    def test_ut004_accept_exact_20mb(self) -> None:
        """File at exactly 20 MB (boundary) MUST be accepted."""
        result = validate_upload(_fake_file(size=MAX_FILE_SIZE))
        assert result is None

    # --- UT-005 ---
    def test_ut005_reject_empty_file(self) -> None:
        """File with 0 bytes MUST be rejected."""
        with pytest.raises(DocumentValidationError) as exc:
            validate_upload(_fake_file(size=0))
        assert exc.value.code == "FILE_REQUIRED"

    # --- UT-006 ---
    def test_ut006_reject_missing_file(self) -> None:
        """None (no file provided) MUST be rejected."""
        with pytest.raises(DocumentValidationError) as exc:
            validate_upload(None)
        assert exc.value.code == "FILE_REQUIRED"
        assert "must be provided" in exc.value.message

    # --- Edge: PDF extension with wrong MIME ---
    def test_reject_pdf_extension_with_wrong_mime(self) -> None:
        with pytest.raises(DocumentValidationError) as exc:
            validate_upload(
                _fake_file(filename="report.pdf", content_type="text/html")
            )
        assert exc.value.code == "INVALID_FILE_TYPE"

    # --- Edge: correct MIME but non-pdf extension ---
    def test_reject_non_pdf_extension_with_correct_mime(self) -> None:
        with pytest.raises(DocumentValidationError) as exc:
            validate_upload(
                _fake_file(filename="report.docx", content_type="application/pdf")
            )
        assert exc.value.code == "INVALID_FILE_TYPE"
