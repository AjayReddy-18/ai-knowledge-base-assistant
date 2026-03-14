# Implementation Plan: Real PDF Text Extraction

**Branch**: `004-real-pdf-extraction` | **Date**: 2026-03-14 | **Spec**: [spec.md](spec.md)  
**Input**: Feature specification from `specs/004-real-pdf-text-extraction/spec.md`

## Summary

Replace the `StubDocumentProcessingService` (which generates fake "word0 word1 word2" text) with a real `PDFDocumentProcessingService` that uses the `pypdf` library to extract actual text content from uploaded PDF files. The new service implements the existing `DocumentProcessingServiceInterface` and integrates into the ingestion pipeline through dependency injection in the app factory. No API, domain, or UI changes are required.

## Technical Context

**Language/Version**: Python 3.11+ (runtime: 3.14)  
**Primary Dependencies**: FastAPI, pypdf (new)  
**Storage**: In-memory repositories (existing)  
**Testing**: pytest, pytest-asyncio, pytest-cov  
**Target Platform**: Linux/macOS server  
**Project Type**: Web service (backend component only)  
**Performance Goals**: PDF extraction under 5 MB completes within normal ingestion cycle  
**Constraints**: 20 MB max upload enforced upstream; no OCR  
**Scale/Scope**: Single new service class, 1 new module, app factory update

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- [X] **Specification Gate**: `specs/004-real-pdf-text-extraction/spec.md` written and complete
- [X] **Test Gate**: TDD strategy — unit tests for extraction, integration tests for pipeline wiring
- [X] **Coverage Gate**: Maintain 100% line coverage; new service fully covered
- [X] **Architecture Gate**: Service lives in Application Services layer behind `DocumentProcessingServiceInterface`
- [X] **SOLID Gate**: Implements existing interface; injected via app factory; no coupling to `pypdf` outside the service
- [X] **DRY Gate**: Reuses existing ingestion pipeline, TextChunker, error handling; no duplication
- [X] **UI Test Gate**: No UI changes; existing Playwright E2E tests remain valid
- [X] **Commit Gate**: Atomic commits per phase: dependency → tests → implementation → wiring → verification
- [X] **AI Isolation Gate**: Document processing remains behind `DocumentProcessingServiceInterface`
- [X] **Observability Gate**: Structured logging for parse success/failure with page count and latency

## Project Structure

### Documentation (this feature)

```text
specs/004-real-pdf-text-extraction/
├── spec.md
├── plan.md              # This file
├── tasks.md             # Task breakdown
└── checklists/
    └── requirements.md
```

### Source Code (affected files)

```text
backend/
├── requirements.txt                                        # Add pypdf
├── src/app/
│   ├── main.py                                             # Wire PDFDocumentProcessingService
│   └── services/
│       └── document_processing/
│           ├── __init__.py                                  # Export PDFDocumentProcessingService
│           └── pdf_document_processing_service.py           # NEW — core implementation
└── tests/
    ├── unit/services/document_processing/
    │   ├── __init__.py
    │   └── test_pdf_document_processing_service.py          # NEW — unit tests
    └── integration/
        └── test_pdf_ingestion_pipeline.py                   # NEW — integration tests
```

## Architecture Decisions

### AD-1: Pure implementation behind existing interface

`PDFDocumentProcessingService` implements `DocumentProcessingServiceInterface.parse(file_content: bytes) -> dict`. The return contract is `{"text": str, "page_count": int}` — identical to the stub. No interface changes needed.

### AD-2: pypdf as the extraction library

`pypdf` is a pure-Python library with no C extensions or system dependencies. It handles PDF parsing, page iteration, text extraction, and gracefully raises `PdfReadError` for corrupted/encrypted files. No alternative libraries are needed for embedded-text extraction.

### AD-3: App factory wiring — always use real service

Unlike the Gemini providers (which fall back to stubs based on an environment variable), the PDF processor has no external API dependency. `pypdf` is always available once installed. Therefore, `PDFDocumentProcessingService` becomes the **default** document processing service in `create_app()`, replacing `StubDocumentProcessingService`. The stub remains available via the `overrides` dict for tests that need deterministic behavior.

### AD-4: Error mapping strategy

All `pypdf` exceptions (including `PdfReadError` for corrupted/encrypted files) are caught within `parse()` and re-raised as a generic `Exception` with a descriptive message. The existing ingestion pipeline's `try/except` around `parse()` already handles this by marking the document as failed with "Unable to extract text from document."

### AD-5: Page joining

Text from each page is joined with `"\n"` (single newline). This is simple, preserves paragraph boundaries, and works well with the existing `TextChunker` which splits on whitespace/words.

## Risks and Considerations

| Risk | Mitigation |
|------|------------|
| `pypdf` fails on unusual PDF variants | Catch all exceptions; document marked failed gracefully |
| Password-protected PDFs hang or crash | `pypdf` raises `PdfReadError` for encrypted files; caught in error handler |
| Large PDFs (near 20 MB) slow down extraction | Existing 20 MB limit bounds worst case; extraction is I/O-bound on bytes already in memory |
| `pypdf` API changes in future versions | Pin minimum version in requirements.txt; service isolates all pypdf usage |

## Testing Strategy

### Unit Tests (test_pdf_document_processing_service.py)

Test `PDFDocumentProcessingService.parse()` in isolation:

| Test ID | Scenario | Validates |
|---------|----------|-----------|
| UT-401 | Single-page PDF with text | FR-001, FR-004 |
| UT-402 | Multi-page PDF with text on all pages | FR-001, FR-002, FR-004 |
| UT-403 | PDF with no extractable text (blank pages) | FR-005 |
| UT-404 | Corrupted/invalid PDF bytes | FR-006 |
| UT-405 | Unicode and special characters | FR-007 |
| UT-406 | Password-protected PDF | FR-010 |
| UT-407 | Mixed-content PDF (some pages text, some empty) | Edge case |
| UT-408 | Page count accuracy | FR-004 |
| UT-409 | Structured logging on success | Principle XI |
| UT-410 | Structured logging on failure | Principle XI |

Tests use real `pypdf`-generated PDF bytes (created in-memory with `pypdf.PdfWriter`) — no mocking of `pypdf` internals.

### Integration Tests (test_pdf_ingestion_pipeline.py)

Test the full ingestion pipeline with `PDFDocumentProcessingService` wired in:

| Test ID | Scenario | Validates |
|---------|----------|-----------|
| IT-401 | Upload valid PDF → document reaches "ready" with real chunks | US-1, SC-001 |
| IT-402 | Upload blank PDF → document reaches "failed" | US-2, SC-002 |
| IT-403 | Upload corrupted file → document reaches "failed" | US-3, SC-003 |

Integration tests use the real `PDFDocumentProcessingService` with mocked embedding/vector/storage services.

## Complexity Tracking

No constitution violations. The feature adds a single service class implementing an existing interface — minimal architectural impact.
