# Implementation Plan: Document Upload and Indexing

**Branch**: `001-document-upload-indexing` | **Date**: 2026-03-14 | **Spec**: `specs/001-document-upload-indexing/spec.md`
**Input**: Feature specification from `specs/001-document-upload-indexing/spec.md`

## Summary

Implement the foundational document upload and indexing pipeline for the AI Knowledge Base Assistant. Users upload PDFs via a REST API. The system validates, stores, parses, chunks, embeds, and indexes each document. The full test suite (unit, integration, E2E) already exists in the Red state — every task in this plan produces production code that turns failing tests Green.

## Technical Context

**Language/Version**: Python 3.11+
**Primary Dependencies**: FastAPI, Pydantic, python-multipart, uvicorn
**Storage**: In-memory repositories (initial); interfaces ready for persistence adapters
**Testing**: pytest, pytest-asyncio, pytest-cov, httpx (backend); Playwright (E2E)
**Target Platform**: Linux/macOS server
**Project Type**: Web service (REST API backend + future frontend)
**Performance Goals**: Upload acknowledgment <2s; full processing <60s for 10-page PDF
**Constraints**: 20 MB max file size; 5-minute processing timeout; 100% line coverage
**Scale/Scope**: Single-user MVP; single knowledge index; PDF only

## Constitution Check

*GATE: Must pass before Phase 0 research. Re-check after Phase 1 design.*

- [X] **Specification Gate**: Written specification exists at `specs/001-document-upload-indexing/spec.md`
- [X] **Test Gate**: Full test suite written (6 unit test files, 2 integration test files, 1 Playwright E2E file) — all in Red state
- [X] **Coverage Gate**: `pyproject.toml` configured with `fail_under = 100`
- [X] **Architecture Gate**: Domain → Application → AI Pipeline → API layer separation defined below
- [X] **SOLID Gate**: All external services behind abstract interfaces; constructor injection throughout
- [X] **DRY Gate**: Shared concerns identified: validation logic, error response formatting, status transitions
- [X] **UI Test Gate**: 10 Playwright E2E tests defined in `frontend/e2e/document-upload.spec.ts`
- [X] **Commit Gate**: Each task maps to one atomic commit; all tests must pass at each commit
- [X] **AI Isolation Gate**: `EmbeddingService`, `VectorSearchService`, `DocumentProcessingService`, `StorageService` behind interfaces
- [X] **Observability Gate**: Structured logging at each pipeline stage (upload, parse, chunk, embed, index)

## Project Structure

### Documentation (this feature)

```text
specs/001-document-upload-indexing/
├── spec.md              # Feature specification (done)
├── plan.md              # This file
├── contracts/           # API contracts
│   └── documents-api.md
└── tasks.md             # Task breakdown
```

### Source Code (repository root)

```text
backend/
├── pyproject.toml
├── requirements.txt
├── src/
│   ├── app/
│   │   ├── main.py                              # FastAPI app factory
│   │   ├── domain/
│   │   │   ├── entities/
│   │   │   │   ├── document.py                  # Document entity + status machine
│   │   │   │   ├── embedding.py                 # Embedding entity + invariants
│   │   │   │   └── knowledge_index.py           # KnowledgeIndex entity
│   │   │   └── exceptions.py                    # Domain-level exceptions
│   │   ├── services/
│   │   │   ├── interfaces/
│   │   │   │   ├── embedding_service.py         # EmbeddingServiceInterface (ABC)
│   │   │   │   ├── vector_search_service.py     # VectorSearchServiceInterface (ABC)
│   │   │   │   ├── document_processing_service.py # DocumentProcessingServiceInterface (ABC)
│   │   │   │   └── storage_service.py           # StorageServiceInterface (ABC)
│   │   │   ├── document_validator.py            # Upload validation logic
│   │   │   ├── text_chunker.py                  # TextChunker + Chunk dataclass
│   │   │   └── document_ingestion_service.py    # Pipeline orchestration
│   │   ├── stubs/
│   │   │   └── stub_services.py              # Stub impls for E2E/dev
│   │   └── api/
│   │       ├── routes/
│   │       │   └── documents.py                 # REST endpoints
│   │       ├── schemas.py                       # Pydantic response schemas
│   │       └── error_handlers.py                # Structured error responses
│   └── __init__.py
└── tests/                                        # Already written (Red state)
    ├── conftest.py
    ├── unit/
    │   ├── domain/
    │   │   ├── test_document.py
    │   │   ├── test_embedding.py
    │   │   └── test_knowledge_index.py
    │   └── services/
    │       ├── test_document_validation.py
    │       ├── test_text_chunker.py
    │       └── test_document_ingestion_service.py
    └── integration/
        ├── conftest.py
        ├── test_document_api.py
        └── test_ingestion_pipeline.py

frontend/
├── package.json
├── tsconfig.json
├── vite.config.ts
├── index.html
├── playwright.config.ts
├── src/
│   ├── main.tsx                                  # React app entry point
│   ├── DocumentsPage.tsx                         # Documents page UI
│   ├── api.ts                                    # API client
│   └── index.css                                 # Styles
└── e2e/
    ├── document-upload.spec.ts                   # 10 Playwright E2E tests
    └── fixtures/
```

**Structure Decision**: Web application layout. Backend is a Python FastAPI service. Frontend is a React 19 + Vite + TypeScript SPA. Both are operational and pass all tests.

## Complexity Tracking

No Constitution Check violations. All gates pass. No justifications needed.
