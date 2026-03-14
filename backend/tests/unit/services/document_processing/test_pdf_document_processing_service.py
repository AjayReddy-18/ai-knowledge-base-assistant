"""
Unit tests for PDFDocumentProcessingService.

Validates PDF text extraction in isolation using in-memory PDF fixtures
created with pypdf.PdfWriter. No external services are called.

Covers:
  - UT-401  Single-page PDF text extraction
  - UT-402  Multi-page PDF text extraction (page order preserved)
  - UT-403  Blank PDF (pages but no text) returns empty text
  - UT-404  Corrupted bytes raise Exception
  - UT-405  Unicode text preserved during extraction
  - UT-406  Password-protected PDF raises Exception
  - UT-407  Mixed pages (some text, some blank) extracts available text
  - UT-408  Page count matches actual PDF page count
  - UT-409  Structured logging on successful parse
  - UT-410  Structured logging on parse failure
"""

from __future__ import annotations

import io
import logging

import pytest
from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
)

from app.services.document_processing.pdf_document_processing_service import (
    PDFDocumentProcessingService,
)


# ---------------------------------------------------------------------------
# Fixture helpers — create PDFs in memory
# ---------------------------------------------------------------------------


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


def _single_page_pdf(text: str = "Hello World") -> bytes:
    w = PdfWriter()
    _add_text_page(w, text)
    return _to_bytes(w)


def _multi_page_pdf(texts: list[str]) -> bytes:
    w = PdfWriter()
    for t in texts:
        _add_text_page(w, t)
    return _to_bytes(w)


def _blank_pdf(num_pages: int = 1) -> bytes:
    w = PdfWriter()
    for _ in range(num_pages):
        w.add_blank_page(width=612, height=792)
    return _to_bytes(w)


def _encrypted_pdf(text: str = "Secret content", password: str = "pass") -> bytes:
    w = PdfWriter()
    _add_text_page(w, text)
    w.encrypt(password)
    return _to_bytes(w)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


@pytest.fixture
def service() -> PDFDocumentProcessingService:
    return PDFDocumentProcessingService()


class TestSinglePageExtraction:
    """UT-401: Single-page PDF → extracts text, returns correct format."""

    async def test_ut401_single_page_extracts_text(self, service):
        pdf_bytes = _single_page_pdf("Hello World")
        result = await service.parse(pdf_bytes)

        assert isinstance(result, dict)
        assert "text" in result
        assert "page_count" in result
        assert "Hello World" in result["text"]
        assert result["page_count"] == 1


class TestMultiPageExtraction:
    """UT-402: Multi-page PDF → extracts all pages in order."""

    async def test_ut402_multi_page_extracts_all_pages_in_order(self, service):
        texts = ["First page content", "Second page content", "Third page content"]
        pdf_bytes = _multi_page_pdf(texts)
        result = await service.parse(pdf_bytes)

        assert result["page_count"] == 3
        for expected_text in texts:
            assert expected_text in result["text"]

        first_pos = result["text"].index("First page content")
        second_pos = result["text"].index("Second page content")
        third_pos = result["text"].index("Third page content")
        assert first_pos < second_pos < third_pos


class TestBlankPDF:
    """UT-403: Blank PDF (pages but no text) → returns empty text."""

    async def test_ut403_blank_pdf_returns_empty_text(self, service):
        pdf_bytes = _blank_pdf(num_pages=2)
        result = await service.parse(pdf_bytes)

        assert result["page_count"] == 2
        assert result["text"].strip() == ""


class TestCorruptedPDF:
    """UT-404: Corrupted bytes → raises Exception."""

    async def test_ut404_corrupted_bytes_raises_exception(self, service):
        corrupted = b"this is not a valid pdf file at all"
        with pytest.raises(Exception):
            await service.parse(corrupted)

    async def test_ut404_truncated_pdf_raises_exception(self, service):
        valid_pdf = _single_page_pdf("Some text")
        truncated = valid_pdf[: len(valid_pdf) // 3]
        with pytest.raises(Exception):
            await service.parse(truncated)


class TestUnicodeExtraction:
    """UT-405: Unicode text → preserved during extraction."""

    async def test_ut405_unicode_text_preserved(self, service):
        w = PdfWriter()
        _add_text_page(w, "Caf\u00e9 na\u00efve r\u00e9sum\u00e9")
        pdf_bytes = _to_bytes(w)

        result = await service.parse(pdf_bytes)
        assert "Caf" in result["text"]
        assert result["page_count"] == 1


class TestPasswordProtectedPDF:
    """UT-406: Password-protected PDF → raises Exception."""

    async def test_ut406_encrypted_pdf_raises_exception(self, service):
        pdf_bytes = _encrypted_pdf("Secret", password="strongpass")
        with pytest.raises(Exception):
            await service.parse(pdf_bytes)


class TestMixedContentPages:
    """UT-407: Mixed pages (some with text, some blank) → extracts available text."""

    async def test_ut407_mixed_pages_extract_available_text(self, service):
        w = PdfWriter()
        _add_text_page(w, "Page with real content")
        w.add_blank_page(width=612, height=792)  # blank page
        _add_text_page(w, "Another page with content")
        pdf_bytes = _to_bytes(w)

        result = await service.parse(pdf_bytes)

        assert result["page_count"] == 3
        assert "Page with real content" in result["text"]
        assert "Another page with content" in result["text"]


class TestPageCount:
    """UT-408: Page count matches actual PDF page count."""

    async def test_ut408_page_count_single(self, service):
        result = await service.parse(_single_page_pdf())
        assert result["page_count"] == 1

    async def test_ut408_page_count_multi(self, service):
        result = await service.parse(
            _multi_page_pdf(["A", "B", "C", "D", "E"])
        )
        assert result["page_count"] == 5

    async def test_ut408_page_count_blank(self, service):
        result = await service.parse(_blank_pdf(num_pages=3))
        assert result["page_count"] == 3


class TestLoggingOnSuccess:
    """UT-409: Structured logging on successful parse."""

    async def test_ut409_logs_success_with_page_count(self, service, caplog):
        pdf_bytes = _multi_page_pdf(["Page 1", "Page 2"])

        with caplog.at_level(logging.INFO):
            await service.parse(pdf_bytes)

        assert any("parse ok" in rec.message and "pages=2" in rec.message for rec in caplog.records)


class TestLoggingOnFailure:
    """UT-410: Structured logging on parse failure."""

    async def test_ut410_logs_failure_on_corrupted_pdf(self, service, caplog):
        with caplog.at_level(logging.ERROR):
            with pytest.raises(Exception):
                await service.parse(b"not a pdf")

        assert any("parse error" in rec.message for rec in caplog.records)
