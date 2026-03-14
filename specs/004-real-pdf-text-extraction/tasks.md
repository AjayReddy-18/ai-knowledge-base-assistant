# Task Breakdown: Real PDF Text Extraction

**Feature**: 004 — Real PDF Text Extraction  
**Branch**: `004-real-pdf-extraction`  
**Plan**: [plan.md](plan.md) | **Spec**: [spec.md](spec.md)

---

## Phase 1 — Setup

- [X] T401 [INFRA] Add `pypdf` to `backend/requirements.txt` and install
  - Add `pypdf>=4.0.0` to requirements.txt
  - Install in the virtual environment
  - **Acceptance**: `python -c "import pypdf; print(pypdf.__version__)"` succeeds
  - **Commit**: `chore: add pypdf dependency for PDF text extraction`

- [X] T402 [INFRA] Create `document_processing` package
  - Create `backend/src/app/services/document_processing/__init__.py`
  - Create `backend/tests/unit/services/document_processing/__init__.py`
  - Export `PDFDocumentProcessingService` from `__init__.py` (after T405)
  - **Acceptance**: Package importable; empty `__init__.py` committed
  - **Commit**: `chore: create document_processing service package`

---

## Phase 2 — Test Generation (RED)

- [X] T403 [TEST] Unit tests for PDFDocumentProcessingService
  - **File**: `backend/tests/unit/services/document_processing/test_pdf_document_processing_service.py`
  - Tests:
    - UT-401: Single-page PDF → extracts text, returns `{"text": ..., "page_count": 1}`
    - UT-402: Multi-page PDF → extracts all pages in order, correct page_count
    - UT-403: Blank PDF (pages but no text) → returns empty text (pipeline handles failure)
    - UT-404: Corrupted bytes → raises Exception
    - UT-405: Unicode text → preserves characters
    - UT-406: Password-protected PDF → raises Exception
    - UT-407: Mixed pages (some with text, some blank) → extracts available text
    - UT-408: Page count matches actual PDF page count
    - UT-409: Structured logging on successful parse
    - UT-410: Structured logging on parse failure
  - PDF test fixtures generated in-memory using `pypdf.PdfWriter`
  - **Acceptance**: Tests exist, all fail (RED state — no production code yet)
  - **Commit**: `test: add unit tests for PDFDocumentProcessingService (RED)`

- [X] T404 [TEST] Integration tests for PDF ingestion pipeline
  - **File**: `backend/tests/integration/test_pdf_ingestion_pipeline.py`
  - Tests:
    - IT-401: Upload valid PDF → ingestion completes, document reaches "ready", chunks contain real text
    - IT-402: Upload blank PDF → document reaches "failed" with appropriate reason
    - IT-403: Upload corrupted file → document reaches "failed"
  - Uses real `PDFDocumentProcessingService` with mocked embedding/vector/storage services
  - **Acceptance**: Tests exist, all fail (RED state)
  - **Commit**: `test: add integration tests for PDF ingestion pipeline (RED)`

---

## Phase 3 — Implementation (GREEN)

- [ ] T405 [US1] Implement PDFDocumentProcessingService
  - **File**: `backend/src/app/services/document_processing/pdf_document_processing_service.py`
  - Class: `PDFDocumentProcessingService` implementing `DocumentProcessingServiceInterface`
  - Method: `async def parse(self, file_content: bytes) -> dict`
    1. Create `pypdf.PdfReader` from `io.BytesIO(file_content)`
    2. Iterate all pages, call `page.extract_text()` for each
    3. Join page texts with `"\n"`
    4. Return `{"text": combined_text, "page_count": len(reader.pages)}`
  - Error handling: Catch `pypdf` exceptions, re-raise with descriptive message
  - Structured logging: Log model, page count, and latency on success; log error type on failure
  - **Acceptance**: All unit tests (T403) pass; UT-401 through UT-410 GREEN
  - **Commit**: `feat: implement PDFDocumentProcessingService with pypdf`

- [ ] T406 [INFRA] Export PDFDocumentProcessingService from package __init__
  - **File**: `backend/src/app/services/document_processing/__init__.py`
  - Add: `from .pdf_document_processing_service import PDFDocumentProcessingService`
  - **Acceptance**: `from app.services.document_processing import PDFDocumentProcessingService` works
  - **Commit**: (combined with T405)

---

## Phase 4 — Pipeline Wiring

- [ ] T407 [US1] Wire PDFDocumentProcessingService as default in app factory
  - **File**: `backend/src/app/main.py`
  - Changes:
    1. Import `PDFDocumentProcessingService` from `app.services.document_processing`
    2. Replace `StubDocumentProcessingService()` default with `PDFDocumentProcessingService()`
    3. Overrides dict still takes precedence for test injection
    4. Log which document processor is active at startup
  - **Acceptance**: Integration tests (T404) pass; IT-401 through IT-403 GREEN
  - **Commit**: `feat: wire PDFDocumentProcessingService as default document processor`

---

## Phase 5 — Coverage and Final Verification

- [ ] T408 [INFRA] Verify 100% coverage and all tests pass
  - Run full test suite: `pytest tests/ --cov=src --cov-report=term-missing`
  - Verify: 100% line coverage maintained
  - Verify: All existing tests (unit, integration) continue to pass
  - Verify: No regressions in Feature 001, 002, or 003 tests
  - **Acceptance**: Full suite passes, 100% coverage, no regressions
  - **Commit**: (no commit if no changes needed; fix any coverage gaps if found)

---

## Task Dependency Graph

```text
T401 → T402 → T403 → T405 → T407 → T408
                  ↘           ↗
                T404 ────────
```

- T401 (dependency) and T402 (package) are prerequisites for everything
- T403 (unit tests) and T404 (integration tests) can be written in parallel
- T405 (implementation) requires T403 to exist (TDD)
- T406 is combined with T405
- T407 (wiring) requires T405 (service exists) and T404 (integration tests exist)
- T408 (verification) is the final gate
