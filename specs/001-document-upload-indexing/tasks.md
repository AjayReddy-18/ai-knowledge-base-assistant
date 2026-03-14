# Tasks: Document Upload and Indexing

**Input**: Design documents from `specs/001-document-upload-indexing/`
**Prerequisites**: plan.md (required), spec.md (required)
**Tests**: All test files are already written and in the Red state. Every task below implements production code to turn specific failing tests Green.
**TDD**: Specification → Failing Tests (done) → **Implementation (this plan)** → Passing Tests → Refactor

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US5, or INFRA for shared infrastructure)

---

## Phase 1: Setup and Configuration

**Purpose**: Project initialization, ignore files, dependency configuration

- [x] T001 [INFRA] Create `.gitignore` with Python, Node.js, and IDE patterns (merged with T020)
  - **Files**: `.gitignore`
  - **Tests**: None (infrastructure)
  - **Commit**: `chore: add .gitignore for Python and Node.js`

- [x] T002 [INFRA] Verify `backend/pyproject.toml` and `backend/requirements.txt` are correct
  - **Files**: `backend/pyproject.toml`, `backend/requirements.txt`
  - **Tests**: None (infrastructure)
  - **Commit**: `chore: verify backend dependency configuration`

**Checkpoint**: Project structure valid, dependencies installable

---

## Phase 2: Domain Layer — Entities and Invariants

**Purpose**: Implement domain entities with validation invariants. These are the foundational types the entire application depends on.

**⚠ CRITICAL**: All subsequent phases depend on this phase being complete.

- [x] T003 [P] [US1] Implement `Document` entity with status state machine in `backend/src/app/domain/entities/document.py`
  - **Description**: Create `Document` dataclass/class with all attributes from spec. Implement `DocumentStatus` enum (`uploading`, `processing`, `ready`, `failed`). Implement `transition_to()` with state machine rules. Implement `InvalidStatusTransition` exception. Enforce all construction-time invariants (file_size > 0, failure_reason consistency, page_count when ready).
  - **Tests**: `backend/tests/unit/domain/test_document.py` (17 tests)
    - `TestStatusTransitions`: UT-020 through UT-025 + 3 additional invalid transitions
    - `TestDocumentInvariants`: UT-030 through UT-033 + 3 valid-construction tests
  - **Modules**: `backend/src/app/domain/entities/document.py`
  - **Exports**: `Document`, `DocumentStatus`, `InvalidStatusTransition`
  - **Commit**: `feat: implement Document entity with status state machine`

- [x] T004 [P] [US1] Implement `Embedding` entity with invariants in `backend/src/app/domain/entities/embedding.py`
  - **Description**: Create `Embedding` dataclass with all attributes from spec. Validate chunk_index ≥ 0, chunk_text non-empty (stripped), vector dimension matches expected_dimension when provided.
  - **Tests**: `backend/tests/unit/domain/test_embedding.py` (9 tests)
    - `TestEmbeddingInvariants`: UT-040 through UT-042 + dimension, empty vector, valid cases
  - **Modules**: `backend/src/app/domain/entities/embedding.py`
  - **Exports**: `Embedding`
  - **Commit**: `feat: implement Embedding entity with dimension validation`

- [x] T005 [P] [US1] Implement `KnowledgeIndex` entity in `backend/src/app/domain/entities/knowledge_index.py`
  - **Description**: Create `KnowledgeIndex` dataclass with all attributes. Implement `KnowledgeIndexStatus` enum (`active`, `building`, `error`). Validate name non-empty, embedding_dimension > 0, counts ≥ 0.
  - **Tests**: `backend/tests/unit/domain/test_knowledge_index.py` (5 tests)
    - `TestKnowledgeIndexInvariants`: name, dimension, counts
  - **Modules**: `backend/src/app/domain/entities/knowledge_index.py`
  - **Exports**: `KnowledgeIndex`, `KnowledgeIndexStatus`
  - **Commit**: `feat: implement KnowledgeIndex entity with invariants`

**Checkpoint**: All 31 domain unit tests pass. `pytest tests/unit/domain/ -v` green.

---

## Phase 3: Service Interfaces — AI Integration Boundaries

**Purpose**: Define abstract interfaces for all external services. These are the seams that enable mock substitution in tests (Constitution Principle X, XII).

- [x] T006 [P] [INFRA] Define `EmbeddingServiceInterface` in `backend/src/app/services/interfaces/embedding_service.py`
  - **Description**: Abstract base class with `async embed(text: str) -> list[float]` and `async embed_batch(texts: list[str]) -> list[list[float]]`.
  - **Tests**: Imported by `backend/tests/integration/conftest.py`
  - **Modules**: `backend/src/app/services/interfaces/embedding_service.py`
  - **Commit**: `feat: define EmbeddingServiceInterface`

- [x] T007 [P] [INFRA] Define `VectorSearchServiceInterface` in `backend/src/app/services/interfaces/vector_search_service.py`
  - **Description**: Abstract base class with `async store(embeddings: list) -> None` and `async delete_by_document(document_id: UUID) -> None`.
  - **Tests**: Imported by `backend/tests/integration/conftest.py`
  - **Modules**: `backend/src/app/services/interfaces/vector_search_service.py`
  - **Commit**: `feat: define VectorSearchServiceInterface`

- [x] T008 [P] [INFRA] Define `DocumentProcessingServiceInterface` in `backend/src/app/services/interfaces/document_processing_service.py`
  - **Description**: Abstract base class with `async parse(file_content: bytes) -> dict` returning `{"text": str, "page_count": int}`.
  - **Tests**: Imported by `backend/tests/integration/conftest.py`
  - **Modules**: `backend/src/app/services/interfaces/document_processing_service.py`
  - **Commit**: `feat: define DocumentProcessingServiceInterface`

- [x] T009 [P] [INFRA] Define `StorageServiceInterface` in `backend/src/app/services/interfaces/storage_service.py`
  - **Description**: Abstract base class with `async store(filename: str, content: bytes) -> str` and `async delete(path: str) -> None`.
  - **Tests**: Imported by `backend/tests/integration/conftest.py`
  - **Modules**: `backend/src/app/services/interfaces/storage_service.py`
  - **Commit**: `feat: define StorageServiceInterface`

**Checkpoint**: All interface ABCs importable. Integration conftest imports resolve.

---

## Phase 4: Core Services — Validation and Chunking

**Purpose**: Implement the deterministic, pure-logic services with no external dependencies.

- [x] T010 [P] [US1] Implement `DocumentValidator` in `backend/src/app/services/document_validator.py`
  - **Description**: Create `DocumentValidationError` exception with `code` and `message` attributes. Implement `validate_upload(file_info: dict | None) -> None` that checks: (1) file is not None/missing → `FILE_REQUIRED`, (2) MIME type is `application/pdf` AND extension is `.pdf` → `INVALID_FILE_TYPE`, (3) size > 0 → `FILE_REQUIRED`, (4) size ≤ 20 MB → `FILE_TOO_LARGE`. Return None on success.
  - **Tests**: `backend/tests/unit/services/test_document_validation.py` (9 tests)
    - UT-001 through UT-006 + edge cases (wrong MIME with .pdf, correct MIME with .docx)
  - **Modules**: `backend/src/app/services/document_validator.py`
  - **Exports**: `validate_upload`, `DocumentValidationError`
  - **Commit**: `feat: implement document upload validation`

- [x] T011 [P] [US1] Implement `TextChunker` in `backend/src/app/services/text_chunker.py`
  - **Description**: Create `Chunk` dataclass with `index: int`, `text: str`, `token_count: int`. Create `TextChunker` class with `__init__(chunk_size: int, overlap: int)`. Implement `chunk(text: str) -> list[Chunk]`. Use word-based tokenization (split on whitespace). Respect chunk_size as max tokens per chunk. Overlap means the last N tokens of chunk[i] appear as the first N tokens of chunk[i+1]. Preserve word boundaries — never split mid-word. Return empty list for empty/whitespace-only input.
  - **Tests**: `backend/tests/unit/services/test_text_chunker.py` (8 tests)
    - UT-010 through UT-014 + sequential indices, custom chunk size, whitespace
  - **Modules**: `backend/src/app/services/text_chunker.py`
  - **Exports**: `TextChunker`, `Chunk`
  - **Commit**: `feat: implement text chunker with overlap and word boundary preservation`

**Checkpoint**: All 17 service unit tests pass. `pytest tests/unit/services/test_document_validation.py tests/unit/services/test_text_chunker.py -v` green.

---

## Phase 5: Ingestion Pipeline — Orchestration Service

**Purpose**: Implement the pipeline that orchestrates parse → chunk → embed → store, including failure handling and cleanup.

**Prerequisites**: Phases 2, 3, and 4 must be complete.

- [x] T012 [US1] Implement `DocumentIngestionService` in `backend/src/app/services/document_ingestion_service.py`
  - **Description**: Create `DocumentIngestionService` accepting all 6 dependencies via constructor injection: `document_processing_service`, `embedding_service`, `vector_search_service`, `storage_service`, `document_repository`, `embedding_repository`. Implement `async ingest(document: Document, file_content: bytes) -> None`:
    1. Transition document to `processing`, save
    2. Store raw file via `storage_service`
    3. Parse via `document_processing_service.parse()` → extract text and page_count
    4. If text is empty/whitespace → fail with "No extractable text found in document."
    5. Chunk text via `TextChunker`
    6. Embed chunks via `embedding_service.embed_batch()`
    7. Store vectors via `vector_search_service.store()`
    8. Save embeddings via `embedding_repository.save_batch()`
    9. Transition document to `ready` with page_count, chunk_count, embedding_count
    10. On any exception: clean up partial data (`embedding_repository.delete_by_document_id`), transition to `failed` with appropriate reason, save
    11. Log each stage with timing (Constitution Principle XI)
  - **Tests**: `backend/tests/unit/services/test_document_ingestion_service.py` (11 tests)
    - `TestIngestionOrchestration`: 4 tests (service call order, ready status, embeddings persisted, file stored)
    - `TestIngestionParseFailure`: 2 tests (failed status, skips embedding)
    - `TestIngestionEmbeddingFailure`: 2 tests (failed status, cleanup)
    - `TestIngestionVectorStoreFailure`: 2 tests (failed status, cleanup)
    - `TestIngestionEmptyDocument`: 1 test (no extractable text)
  - **Modules**: `backend/src/app/services/document_ingestion_service.py`
  - **Exports**: `DocumentIngestionService`
  - **Commit**: `feat: implement document ingestion pipeline with failure handling`

**Checkpoint**: All 28 service unit tests pass. `pytest tests/unit/services/ -v` green.

---

## Phase 6: API Layer — REST Endpoints and App Factory

**Purpose**: Implement the FastAPI routes, response schemas, error handling, and the application factory that wires everything together.

**Prerequisites**: Phases 2–5 must be complete.

- [x] T013 [US1] Implement Pydantic response schemas in `backend/src/app/api/schemas.py`
  - **Description**: Create response models with camelCase aliases matching the API contract:
    - `DocumentResponse`: id, filename, fileSize, mimeType, status, uploadedAt, pageCount, chunkCount, embeddingCount, processedAt, failureReason
    - `DocumentListResponse`: documents (list), total (int)
    - `DocumentStatusResponse`: id, status, failureReason
    - `ErrorResponse`: error (str), message (str)
  - **Tests**: Validated transitively by integration tests (IT-001 response shape)
  - **Modules**: `backend/src/app/api/schemas.py`
  - **Commit**: `feat: define Pydantic API response schemas`

- [x] T014 [US5] Implement error handlers in `backend/src/app/api/error_handlers.py`
  - **Description**: Create a `DocumentValidationError` → JSON response mapper. Map error codes to HTTP status codes: `INVALID_FILE_TYPE` → 400, `FILE_REQUIRED` → 400, `FILE_TOO_LARGE` → 413, `UPLOAD_FAILED` → 500, `DOCUMENT_NOT_FOUND` → 404, `DELETE_FAILED` → 500. Register as FastAPI exception handlers.
  - **Tests**: Validated transitively by integration tests (IT-002, IT-003 error bodies)
  - **Modules**: `backend/src/app/api/error_handlers.py`
  - **Commit**: `feat: implement structured API error handlers`

- [x] T015 [US1] Implement document API routes in `backend/src/app/api/routes/documents.py`
  - **Description**: Implement 5 endpoints:
    - `POST /api/documents` — Accept multipart file, validate, create Document, trigger ingestion, return 201 with DocumentResponse
    - `GET /api/documents` — Return DocumentListResponse with all documents
    - `GET /api/documents/{id}` — Return single DocumentResponse or 404
    - `GET /api/documents/{id}/status` — Return DocumentStatusResponse or 404
    - `DELETE /api/documents/{id}` — Delete document + cascade embeddings, return 204 or 404
  - Business logic MUST NOT live in route handlers — delegate to services.
  - **Tests**: `backend/tests/integration/test_document_api.py` (11 tests)
    - IT-001 through IT-003 (upload validation)
    - IT-008 through IT-013 (list, get, delete, status)
  - **Modules**: `backend/src/app/api/routes/documents.py`
  - **Commit**: `feat: implement document CRUD API endpoints`

- [x] T016 [US1] Implement FastAPI application factory in `backend/src/app/main.py`
  - **Description**: Create `create_app(overrides: dict | None = None) -> FastAPI`. The factory must:
    1. Create FastAPI instance
    2. Wire default in-memory repositories for Document and Embedding
    3. Wire `DocumentIngestionService` with all dependencies
    4. Accept `overrides` dict mapping interface types to mock instances (for testing)
    5. Include document routes
    6. Register error handlers
    7. Ingestion runs asynchronously via FastAPI `BackgroundTasks` (upload returns 201 immediately, processing continues in background)
  - **Tests**: `backend/tests/integration/conftest.py` (imports `create_app`), all integration tests
  - **Modules**: `backend/src/app/main.py`
  - **Commit**: `feat: implement FastAPI app factory with dependency injection`

- [x] T017 [INFRA] Implement in-memory document repository in `backend/src/app/domain/repositories.py`
  - **Description**: Simple dict-backed async repositories: `InMemoryDocumentRepository` (save, find_by_id, find_all, delete) and `InMemoryEmbeddingRepository` (save_batch, delete_by_document_id). These are the default concrete implementations used by the app factory. Integration tests use real instances of these.
  - **Tests**: Validated transitively by all integration tests (CRUD operations must persist within a test)
  - **Modules**: `backend/src/app/domain/repositories.py`
  - **Commit**: `feat: implement in-memory repositories for Document and Embedding`

**Checkpoint**: All 16 integration tests pass. `pytest tests/integration/ -v` green. All 59 unit tests still pass.

---

## Phase 7: Pipeline Integration and Observability

**Purpose**: Wire the ingestion pipeline into the API upload flow and add structured logging at each stage.

**Prerequisites**: Phase 6 must be complete.

- [x] T018 [US1] Wire ingestion pipeline to trigger after upload in `backend/src/app/api/routes/documents.py`
  - **Description**: After the upload endpoint creates the Document and returns 201, schedule `DocumentIngestionService.ingest()` via FastAPI `BackgroundTasks`. The response returns immediately; ingestion runs asynchronously. On failure, the ingestion service handles the document status internally.
  - **Tests**: `backend/tests/integration/test_ingestion_pipeline.py` (5 tests)
    - IT-004 (full pipeline → ready)
    - IT-005 (parse failure → failed)
    - IT-006 (embedding failure → failed)
    - IT-007 (vector store failure → failed)
    - IT-014 (structured logs at each stage)
  - **Modules**: `backend/src/app/api/routes/documents.py`, `backend/src/app/services/document_ingestion_service.py`
  - **Commit**: `feat: wire ingestion pipeline into upload endpoint with structured logging`

**Checkpoint**: ALL backend tests pass. `pytest --cov=src --cov-report=term-missing` shows 100% coverage.

---

## Phase 8: Polish and Cross-Cutting Concerns

**Purpose**: Final validation, ignore files, refactoring

- [x] T019 [INFRA] Run full test suite and verify 100% coverage
  - **Description**: Execute `pytest --cov=src --cov-report=term-missing` and verify all tests pass with 100% line coverage. Fix any gaps.
  - **Tests**: All test files
  - **Commit**: `test: verify 100% coverage across all production code`

- [x] T020 [P] [INFRA] Create `.gitignore` (merged into T001)
  - **Description**: Add Python (`__pycache__/`, `*.pyc`, `.venv/`, `dist/`, `*.egg-info/`), Node.js (`node_modules/`, `dist/`), IDE (`.vscode/`, `.idea/`), OS (`.DS_Store`), environment (`.env*`), coverage (`htmlcov/`, `.coverage`), and Playwright (`test-results/`, `playwright-report/`) patterns.
  - **Commit**: `chore: add .gitignore`

---

## Phase 9: Frontend Implementation (E2E Support)

**Purpose**: Stub services, React frontend, and Playwright E2E configuration for full-stack testing.

- [x] T021 [P] [INFRA] Create stub service implementations in `backend/src/app/services/stubs/`
  - **Description**: Implement StubDocumentProcessingService, StubEmbeddingService, StubVectorSearchService, StubStorageService that return canned responses. Used as defaults in create_app() for local dev and E2E testing.
  - **Modules**: `backend/src/app/services/stubs/stub_services.py`
  - **Commit**: `feat: add stub service implementations for E2E testing`

- [x] T022 [US1] Set up React + Vite frontend in `frontend/`
  - **Description**: Create React 19 + Vite + TypeScript frontend serving on port 3000 with Vite proxy to backend on port 8000. Includes index.html, main.tsx, vite.config.ts, tsconfig.json.
  - **Modules**: `frontend/src/main.tsx`, `frontend/vite.config.ts`, `frontend/index.html`, `frontend/tsconfig.json`
  - **Commit**: `feat: set up React + Vite frontend project`

- [x] T023 [US1-US5] Implement DocumentsPage with all E2E-required UI elements
  - **Description**: Single-page documents UI with: upload form (file input + button), client-side validation (PDF-only, 20MB limit), document table with status/metadata/delete, loading skeleton, empty state, status polling, delete confirmation dialog, failure reason display.
  - **Tests**: `frontend/e2e/document-upload.spec.ts` (10 E2E tests)
  - **Modules**: `frontend/src/DocumentsPage.tsx`, `frontend/src/api.ts`, `frontend/src/index.css`
  - **Commit**: `feat: implement documents page UI for E2E tests`

- [x] T024 [INFRA] Update Playwright config to start both servers
  - **Description**: Configure Playwright webServer to auto-start backend (uvicorn on port 8000) and frontend (Vite on port 3000). Add VITE_E2E env var for per-test backend state reset.
  - **Modules**: `frontend/playwright.config.ts`
  - **Commit**: `feat: configure Playwright to auto-start frontend and backend`

**Checkpoint**: All 10 Playwright E2E tests pass. Full stack operational.

---

## Dependencies & Execution Order

### Phase Dependencies

```text
Phase 1 (Setup) ──────────────────────────────── No dependencies
Phase 2 (Domain Entities) ────────────────────── Depends on Phase 1
Phase 3 (Service Interfaces) ─────────────────── Depends on Phase 1 (parallel with Phase 2)
Phase 4 (Validation & Chunking) ──────────────── Depends on Phase 1 (parallel with Phases 2–3)
Phase 5 (Ingestion Pipeline) ─────────────────── Depends on Phases 2, 3, 4
Phase 6 (API Layer + App Factory) ────────────── Depends on Phase 5
Phase 7 (Pipeline Integration + Observability) ── Depends on Phase 6
Phase 8 (Polish) ─────────────────────────────── Depends on all above
Phase 9 (Frontend Implementation) ─────────────── Depends on Phase 6 (backend API)
```

### Parallel Opportunities

```text
Phase 2: T003, T004, T005 can run in parallel (different entity files)
Phase 3: T006, T007, T008, T009 can run in parallel (different interface files)
Phase 4: T010, T011 can run in parallel (different service files)
Phase 6: T013, T014 can run in parallel (schemas and error handlers)
         T017 can run in parallel with T013, T014 (repositories)
         T015, T016 depend on T013, T014, T017
```

### Task → Test File Mapping

| Task | Production Module | Test File | Test Count |
|------|------------------|-----------|------------|
| T003 | `domain/entities/document.py` | `tests/unit/domain/test_document.py` | 17 |
| T004 | `domain/entities/embedding.py` | `tests/unit/domain/test_embedding.py` | 9 |
| T005 | `domain/entities/knowledge_index.py` | `tests/unit/domain/test_knowledge_index.py` | 5 |
| T006 | `services/interfaces/embedding_service.py` | `tests/integration/conftest.py` (import) | — |
| T007 | `services/interfaces/vector_search_service.py` | `tests/integration/conftest.py` (import) | — |
| T008 | `services/interfaces/document_processing_service.py` | `tests/integration/conftest.py` (import) | — |
| T009 | `services/interfaces/storage_service.py` | `tests/integration/conftest.py` (import) | — |
| T010 | `services/document_validator.py` | `tests/unit/services/test_document_validation.py` | 9 |
| T011 | `services/text_chunker.py` | `tests/unit/services/test_text_chunker.py` | 8 |
| T012 | `services/document_ingestion_service.py` | `tests/unit/services/test_document_ingestion_service.py` | 11 |
| T013 | `api/schemas.py` | Integration tests (transitive) | — |
| T014 | `api/error_handlers.py` | Integration tests (transitive) | — |
| T015 | `api/routes/documents.py` | `tests/integration/test_document_api.py` | 11 |
| T016 | `main.py` | `tests/integration/conftest.py` (import) | — |
| T017 | `domain/repositories.py` | Integration tests (transitive) | — |
| T018 | Routes + ingestion wiring | `tests/integration/test_ingestion_pipeline.py` | 5 |
| T021 | `services/stubs/stub_services.py` | E2E tests (transitive) | — |
| T022 | Frontend project setup | E2E tests (transitive) | — |
| T023 | `frontend/src/DocumentsPage.tsx` | `e2e/document-upload.spec.ts` | 10 |
| T024 | `frontend/playwright.config.ts` | E2E tests (transitive) | — |
| **Total** | **18 production modules** | **10 test files** | **75 backend + 10 E2E tests** |

### Implementation Strategy: TDD Green Phase

1. Complete Phase 2 → run `pytest tests/unit/domain/ -v` → **31 tests green**
2. Complete Phase 3 → interface imports resolve
3. Complete Phase 4 → run `pytest tests/unit/services/test_document_validation.py tests/unit/services/test_text_chunker.py -v` → **17 more tests green** (48 total)
4. Complete Phase 5 → run `pytest tests/unit/ -v` → **59 unit tests green**
5. Complete Phase 6 → run `pytest tests/integration/test_document_api.py -v` → **11 integration tests green**
6. Complete Phase 7 → run `pytest tests/ -v` → **ALL 75 backend tests green**
7. Phase 8 → verify 100% coverage
8. Complete Phase 9 → run `npx playwright test` → **ALL 10 E2E tests green**

### Notes

- [P] tasks = different files, no dependencies between them
- Each task maps to exactly one commit
- Verify tests pass after each task before proceeding
- All external services remain behind interfaces — never implement real providers in this feature
- In-memory repositories are sufficient for the MVP
