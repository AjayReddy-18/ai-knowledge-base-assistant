# Tasks: Chat and Question Answering (RAG Query Pipeline)

**Input**: Design documents from `specs/002-chat-and-question-answering/`
**Prerequisites**: plan.md (required), spec.md (required), Feature 001 merged
**Tests**: All test files MUST be written first (Red state). Every task below implements production code to turn specific failing tests Green.
**TDD**: Specification → Failing Tests (first) → **Implementation (this plan)** → Passing Tests → Refactor

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US5, or INFRA for shared infrastructure)

---

## Phase 1: Domain Layer — New Entities and Invariants

**Purpose**: Implement the 4 new domain entities with validation invariants. These are the foundational types for chat and RAG.

**⚠ CRITICAL**: All subsequent phases depend on this phase being complete.

- [X] T101 [P] [US3] Implement `ChatSession` entity in `backend/src/app/domain/entities/chat_session.py`
  - **Description**: Create `ChatSession` class with all attributes from spec. Validate `message_count >= 0` and `updated_at >= created_at`. Implement `generate_title(question_text: str) -> str` that extracts first 80 characters, truncated at a word boundary, with "..." appended if truncated.
  - **Tests**: `backend/tests/unit/domain/test_chat_session.py` (3 tests)
    - UT-130 (valid construction), UT-131 (messageCount < 0), UT-132 (title auto-generation)
  - **Modules**: `backend/src/app/domain/entities/chat_session.py`
  - **Exports**: `ChatSession`
  - **Commit**: `feat: implement ChatSession entity with title auto-generation`

- [X] T102 [P] [US1] Implement `UserQuery` entity with status state machine in `backend/src/app/domain/entities/user_query.py`
  - **Description**: Create `UserQuery` class with all attributes from spec. Implement `QueryStatus` enum (`pending`, `retrieving`, `generating`, `completed`, `failed`). Implement `transition_to()` with state machine rules: `pending → retrieving → generating → completed`, any active state → `failed`. Enforce all construction-time invariants (question_text non-empty and ≤1000 chars, failure_reason consistency).
  - **Tests**: `backend/tests/unit/domain/test_user_query.py` (6 tests)
    - UT-120 through UT-125 (status transitions + failure reason validation)
  - **Modules**: `backend/src/app/domain/entities/user_query.py`
  - **Exports**: `UserQuery`, `QueryStatus`, `InvalidQueryStatusTransition`
  - **Commit**: `feat: implement UserQuery entity with status state machine`

- [X] T103 [P] [US2] Implement `RetrievedContext` entity in `backend/src/app/domain/entities/retrieved_context.py`
  - **Description**: Create `RetrievedContext` class with all attributes from spec. Validate: `relevance_score` in [0.0, 1.0], `rank >= 1`, `chunk_text` non-empty.
  - **Tests**: `backend/tests/unit/domain/test_retrieved_context.py` (5 tests)
    - UT-140 through UT-144 (invariant validation + valid construction)
  - **Modules**: `backend/src/app/domain/entities/retrieved_context.py`
  - **Exports**: `RetrievedContext`
  - **Commit**: `feat: implement RetrievedContext entity with score validation`

- [X] T104 [P] [US1] Implement `AIResponse` entity in `backend/src/app/domain/entities/ai_response.py`
  - **Description**: Create `AIResponse` class with all attributes from spec. Validate: `answer_text` non-empty, `prompt_token_count >= 0`, `completion_token_count >= 0`, `latency_ms >= 0`.
  - **Tests**: `backend/tests/unit/domain/test_ai_response.py` (5 tests)
    - UT-150 through UT-154 (invariant validation + valid construction)
  - **Modules**: `backend/src/app/domain/entities/ai_response.py`
  - **Exports**: `AIResponse`
  - **Commit**: `feat: implement AIResponse entity with token count validation`

**Checkpoint**: All 19 new domain unit tests pass. `pytest tests/unit/domain/ -v` green (including existing 31 from Feature 001 = 50 total).

---

## Phase 2: Service Interfaces — LLM Boundary + VectorSearch Extension

**Purpose**: Define the new `LLMServiceInterface` and extend `VectorSearchServiceInterface` with a `search()` method. These are the seams enabling mock substitution in tests (Constitution Principles X, XII).

- [X] T105 [P] [INFRA] Define `LLMServiceInterface` in `backend/src/app/services/interfaces/llm_service.py`
  - **Description**: Abstract base class with `async generate(prompt: str) -> AsyncIterator[str]` for streaming token-by-token generation, and `async generate_full(prompt: str) -> dict` returning `{"text": str, "model_id": str, "prompt_tokens": int, "completion_tokens": int}`. The streaming method yields individual tokens. The full method returns the complete response at once (used when streaming is not needed).
  - **Tests**: Imported by `backend/tests/conftest.py` and integration conftest
  - **Modules**: `backend/src/app/services/interfaces/llm_service.py`
  - **Commit**: `feat: define LLMServiceInterface with streaming support`

- [X] T106 [P] [INFRA] Extend `VectorSearchServiceInterface` with `search()` method
  - **Description**: Add `async search(query_vector: list[float], top_k: int = 5) -> list[dict]` to the existing interface. Each result dict contains: `document_id`, `document_filename`, `chunk_text`, `chunk_index`, `relevance_score`, `token_count`. The existing `store()` and `delete_by_document()` methods remain unchanged.
  - **Tests**: Imported by integration conftest; no existing tests break (additive change)
  - **Modules**: `backend/src/app/services/interfaces/vector_search_service.py`
  - **Commit**: `feat: extend VectorSearchServiceInterface with search method`

**Checkpoint**: All interface ABCs importable. Integration conftest imports resolve. Existing 75 backend tests still pass.

---

## Phase 3: Core Services — Validation, Prompt Builder

**Purpose**: Implement the deterministic, pure-logic services with no external dependencies.

- [X] T107 [P] [US5] Implement `QuestionValidator` in `backend/src/app/services/question_validator.py`
  - **Description**: Create `QuestionValidationError` exception with `code` and `message` attributes. Implement `validate_question(question: str | None) -> None` that checks: (1) question is not None/empty/whitespace → `QUESTION_REQUIRED`, (2) length ≤ 1000 chars → `QUESTION_TOO_LONG`. Return None on success.
  - **Tests**: `backend/tests/unit/services/test_question_validation.py` (5 tests)
    - UT-101 through UT-105 (valid, empty, whitespace, too long, boundary)
  - **Modules**: `backend/src/app/services/question_validator.py`
  - **Exports**: `validate_question`, `QuestionValidationError`
  - **Commit**: `feat: implement question validation`

- [X] T108 [P] [US1] Implement `PromptBuilder` in `backend/src/app/services/prompt_builder.py`
  - **Description**: Create `PromptBuilder` class with `__init__(context_token_budget: int = 4000)`. Implement `build(question: str, context_chunks: list[dict]) -> str` that:
    1. Assembles a system instruction section
    2. Adds context chunks in rank order (highest relevance first), truncating to stay within the token budget
    3. Adds the user's question
    4. Returns the complete prompt string
    Each context chunk in the prompt includes `[Source: {filename}, Chunk {index}]` header and the chunk text. If no context chunks are provided, includes a "No relevant context found" note. Uses word-count as a token approximation.
  - **Tests**: `backend/tests/unit/services/test_prompt_builder.py` (4 tests)
    - UT-110 through UT-113 (with context, empty context, truncation, rank order)
  - **Modules**: `backend/src/app/services/prompt_builder.py`
  - **Exports**: `PromptBuilder`
  - **Commit**: `feat: implement prompt builder with context truncation`

**Checkpoint**: All 9 new service unit tests pass. `pytest tests/unit/services/test_question_validation.py tests/unit/services/test_prompt_builder.py -v` green.

---

## Phase 4: RAG Pipeline — Orchestration Service

**Purpose**: Implement the pipeline that orchestrates embed → retrieve → prompt → generate, including failure handling, cleanup, and structured logging.

**Prerequisites**: Phases 1, 2, and 3 must be complete.

- [X] T109 [US1] Implement `RAGPipelineService` in `backend/src/app/services/rag_pipeline_service.py`
  - **Description**: Create `RAGPipelineService` accepting all dependencies via constructor injection: `embedding_service`, `vector_search_service`, `llm_service`, `prompt_builder`, `query_repository`, `context_repository`, `response_repository`, `session_repository`, `document_repository`. Implement `async execute(query: UserQuery) -> AsyncIterator[dict]` that yields SSE-compatible event dicts:
    1. Transition query to `retrieving`, save
    2. Embed question via `embedding_service.embed()`
    3. Search via `vector_search_service.search(query_vector, top_k=5)`
    4. Create `RetrievedContext` entities for each result, persist via `context_repository`
    5. Yield `retrieval_complete` event with sources
    6. Transition query to `generating`, save
    7. Build prompt via `prompt_builder.build()`
    8. Generate answer via `llm_service.generate()` (streaming)
    9. Yield `token` events for each token
    10. On stream completion, create `AIResponse` entity, persist via `response_repository`
    11. Transition query to `completed`, save
    12. Update session `message_count` and `updated_at`
    13. Yield `complete` event with full response metadata
    14. On any exception: transition to `failed` with appropriate reason, yield `error` event
    15. Log each stage with timing (Constitution Principle XI)
  - Also implement `async check_documents_available() -> bool` that checks if any document is in `ready` state.
  - **Tests**: `backend/tests/unit/services/test_rag_pipeline.py` (11 tests)
    - UT-160 through UT-165 (orchestration: service order, context creation, response creation, status transitions, empty results, truncation)
    - UT-170 through UT-174 (failures: embedding, search, LLM, empty LLM response, structured logs)
  - **Modules**: `backend/src/app/services/rag_pipeline_service.py`
  - **Exports**: `RAGPipelineService`
  - **Commit**: `feat: implement RAG pipeline with streaming and failure handling`

**Checkpoint**: All 20 new service unit tests pass (9 from Phase 3 + 11 from Phase 4). `pytest tests/unit/services/ -v` green (including existing 28 from Feature 001 = 48 total).

---

## Phase 5: API Layer — Session Routes, Schemas, and App Factory

**Purpose**: Implement the FastAPI routes for session management and question submission (SSE), response schemas, error handling, and wire everything into the app factory.

**Prerequisites**: Phases 1–4 must be complete.

- [X] T110 [P] [US3] Implement Pydantic response schemas for chat in `backend/src/app/api/schemas.py`
  - **Description**: Add response models with camelCase aliases matching the API contract:
    - `ChatSessionResponse`: id, title, messageCount, createdAt, updatedAt
    - `ChatSessionListResponse`: sessions (list), total (int)
    - `ChatSessionDetailResponse`: extends ChatSessionResponse with messages array
    - `MessageResponse`: type (query|response), id, and type-specific fields
    - `SourceResponse`: documentFilename, chunkExcerpt (first 200 chars), relevanceScore, rank
    - `QueryRequest`: question (str)
  - **Tests**: Validated transitively by integration tests
  - **Modules**: `backend/src/app/api/schemas.py`
  - **Commit**: `feat: add chat session and query Pydantic schemas`

- [X] T111 [P] [US5] Extend error handlers for chat-specific errors in `backend/src/app/api/error_handlers.py`
  - **Description**: Add `QuestionValidationError` → JSON response mapper. Map error codes: `QUESTION_REQUIRED` → 400, `QUESTION_TOO_LONG` → 400, `SESSION_NOT_FOUND` → 404, `NO_DOCUMENTS_INDEXED` → 422. Reuse existing `register_error_handlers` pattern.
  - **Tests**: Validated transitively by integration tests (IT-108, IT-109, IT-110, IT-111)
  - **Modules**: `backend/src/app/api/error_handlers.py`
  - **Commit**: `feat: add chat error handlers for validation and session errors`

- [X] T112 [P] [INFRA] Implement in-memory repositories for chat entities in `backend/src/app/domain/repositories.py`
  - **Description**: Add `InMemoryChatSessionRepository` (save, find_by_id, find_all, delete), `InMemoryUserQueryRepository` (save, find_by_session_id, delete_by_session_id), `InMemoryRetrievedContextRepository` (save_batch, find_by_query_id, delete_by_session_id), `InMemoryAIResponseRepository` (save, find_by_query_id, delete_by_session_id). All async, dict-backed, following the existing pattern.
  - **Tests**: Validated transitively by all integration tests (CRUD operations must persist within a test)
  - **Modules**: `backend/src/app/domain/repositories.py`
  - **Commit**: `feat: add in-memory repositories for chat entities`

- [X] T113 [US1] Implement chat session and query API routes in `backend/src/app/api/routes/sessions.py`
  - **Description**: Implement 5 endpoints:
    - `POST /api/sessions` — Create session, return 201 with ChatSessionResponse
    - `GET /api/sessions` — Return ChatSessionListResponse
    - `GET /api/sessions/{id}` — Return ChatSessionDetailResponse with messages or 404
    - `DELETE /api/sessions/{id}` — Cascade delete session + queries + responses + contexts, return 204 or 404
    - `POST /api/sessions/{id}/query` — Validate question, check documents available, then execute RAG pipeline. Return SSE `StreamingResponse` with `text/event-stream` content type. Each event is a JSON-encoded dict with `event` and `data` fields.
  - Business logic MUST NOT live in route handlers — delegate to services.
  - **Tests**: `backend/tests/integration/test_session_api.py` (6 tests), `backend/tests/integration/test_rag_pipeline_api.py` (9 tests)
    - IT-101 through IT-106 (session CRUD)
    - IT-107 through IT-115 (query SSE, validation errors, pipeline, logs)
  - **Modules**: `backend/src/app/api/routes/sessions.py`
  - **Commit**: `feat: implement chat session and query SSE endpoints`

- [X] T114 [US1] Update FastAPI app factory in `backend/src/app/main.py`
  - **Description**: Update `create_app()` to:
    1. Create in-memory repositories for ChatSession, UserQuery, RetrievedContext, AIResponse
    2. Resolve `LLMServiceInterface` from overrides (default: `StubLLMService`)
    3. Wire `RAGPipelineService` with all dependencies
    4. Wire `PromptBuilder`
    5. Store new repos and services on `app.state`
    6. Include session routes
    7. Update the test reset endpoint to also clear chat-related repositories
  - **Tests**: `backend/tests/integration/conftest.py` (imports `create_app`), all integration tests
  - **Modules**: `backend/src/app/main.py`
  - **Commit**: `feat: wire RAG pipeline and chat routes into app factory`

**Checkpoint**: All 15 integration tests pass. `pytest tests/integration/ -v` green (including existing 16 from Feature 001 = 31 total). All unit tests still pass. Total: ~80+ backend tests.

---

## Phase 6: Stub Services — LLM + VectorSearch Extension

**Purpose**: Update stub services so the app runs end-to-end without real external services (E2E tests, local dev).

- [X] T115 [INFRA] Add `StubLLMService` and extend `StubVectorSearchService` in `backend/src/app/services/stubs/stub_services.py`
  - **Description**:
    - `StubLLMService`: Implements `LLMServiceInterface`. `generate()` yields a canned answer token-by-token ("Based on the provided context, " + truncated summary). `generate_full()` returns the same as a complete response with deterministic token counts.
    - Extend `StubVectorSearchService` with `search()` that returns up to `top_k` results from a mock in-memory index (populated when `store()` is called). Each result includes `document_id`, `document_filename`, `chunk_text`, `chunk_index`, `relevance_score` (decreasing from 0.95), and `token_count`.
  - **Modules**: `backend/src/app/services/stubs/stub_services.py`, `backend/src/app/services/stubs/__init__.py`
  - **Commit**: `feat: add StubLLMService and extend StubVectorSearchService with search`

**Checkpoint**: Backend starts successfully with `create_app()`. All backend tests pass.

---

## Phase 7: Backend Tests

**Purpose**: Write all backend tests in the Red state before implementation (TDD). This phase produces test files only — no production code. Tests MUST fail.

> **Note**: In the TDD workflow, this phase runs BEFORE Phases 1–6. The task ordering in this document places it here for readability, but the implementation sequence is: Phase 7 (tests) → Phases 1–6 (production code).

- [X] T116 [P] [INFRA] Write unit test files for domain entities
  - **Tests created**:
    - `backend/tests/unit/domain/test_chat_session.py` (3 tests: UT-130, UT-131, UT-132)
    - `backend/tests/unit/domain/test_user_query.py` (6 tests: UT-120 through UT-125)
    - `backend/tests/unit/domain/test_retrieved_context.py` (5 tests: UT-140 through UT-144)
    - `backend/tests/unit/domain/test_ai_response.py` (5 tests: UT-150 through UT-154)
  - **Commit**: `test: add domain entity unit tests for chat feature (Red state)`

- [X] T117 [P] [INFRA] Write unit test files for services
  - **Tests created**:
    - `backend/tests/unit/services/test_question_validation.py` (5 tests: UT-101 through UT-105)
    - `backend/tests/unit/services/test_prompt_builder.py` (4 tests: UT-110 through UT-113)
    - `backend/tests/unit/services/test_rag_pipeline.py` (11 tests: UT-160 through UT-174)
  - **Commit**: `test: add service unit tests for RAG pipeline (Red state)`

- [X] T118 [P] [INFRA] Write integration test files
  - **Tests created**:
    - `backend/tests/integration/test_session_api.py` (6 tests: IT-101 through IT-106)
    - `backend/tests/integration/test_rag_pipeline_api.py` (9 tests: IT-107 through IT-115)
  - **Update**: `backend/tests/integration/conftest.py` — add mock `LLMServiceInterface`, extend mock `VectorSearchServiceInterface` with `search()`, add chat repo fixtures
  - **Update**: `backend/tests/conftest.py` — add shared fixtures for new entity factories and mock instances
  - **Commit**: `test: add integration tests for session API and RAG pipeline (Red state)`

**Checkpoint**: All new tests fail (Red state). Existing 75 + 10 tests from Feature 001 still pass unchanged.

---

## Phase 8: Frontend — Chat Page and E2E Tests

**Purpose**: Implement the chat UI and write Playwright E2E tests.

**Prerequisites**: Backend Phases 1–6 must be complete.

- [X] T119 [INFRA] Write Playwright E2E test file for chat flows
  - **Tests created**: `frontend/e2e/chat-question-answering.spec.ts` (10 tests: E2E-101 through E2E-110)
  - **Commit**: `test: add Playwright E2E tests for chat and question answering (Red state)`

- [X] T120 [US1-US5] Implement ChatPage with all E2E-required UI elements in `frontend/src/ChatPage.tsx`
  - **Description**: Chat interface with:
    - Session list sidebar with "New Chat" button
    - Chat message area showing query/response pairs chronologically
    - Message input field with "Send" button
    - Client-side question validation (non-empty, ≤1000 chars)
    - SSE stream consumption for progressive answer rendering
    - Source attribution display below each answer (collapsible, with filename, excerpt, score)
    - Loading indicator during answer generation
    - Empty state for new sessions
    - Empty knowledge base error on query submission
    - Error message display for pipeline failures
    - Session deletion with confirmation
  - **Modules**: `frontend/src/ChatPage.tsx`, `frontend/src/api.ts`, `frontend/src/index.css`, `frontend/src/main.tsx`
  - **Commit**: `feat: implement chat page with SSE streaming and source attributions`

- [X] T121 [INFRA] Update Playwright config and backend stubs for chat E2E
  - **Description**: Ensure Playwright webServer starts backend with stub LLM and vector search services. Update `VITE_E2E` mode to also reset chat-related state on page load.
  - **Modules**: `frontend/playwright.config.ts`, `frontend/src/ChatPage.tsx`
  - **Commit**: `feat: configure E2E infrastructure for chat tests`

**Checkpoint**: All 10 new Playwright E2E tests pass. All 10 existing document E2E tests still pass. Total: 20 E2E tests green.

---

## Phase 9: Polish and Coverage

**Purpose**: Final validation, coverage gap resolution, refactoring.

- [ ] T122 [INFRA] Run full test suite and verify 100% coverage
  - **Description**: Execute `pytest --cov=src --cov-report=term-missing` and verify all tests pass with 100% line coverage. Fix any gaps. Verify all 20 Playwright E2E tests pass.
  - **Tests**: All test files
  - **Commit**: `test: verify 100% coverage across all production code`

---

## Dependencies & Execution Order

### Phase Dependencies

```text
Phase 7 (Tests — Red state) ──────────────────── No dependencies (write first!)
Phase 1 (Domain Entities) ─────────────────────── Depends on Phase 7 tests existing
Phase 2 (Service Interfaces) ──────────────────── Depends on Phase 7 (parallel with Phase 1)
Phase 3 (Validation & Prompt Builder) ─────────── Depends on Phase 7 (parallel with Phases 1–2)
Phase 4 (RAG Pipeline) ────────────────────────── Depends on Phases 1, 2, 3
Phase 5 (API Layer + App Factory) ─────────────── Depends on Phase 4
Phase 6 (Stub Services) ──────────────────────── Depends on Phase 2 (parallel with Phases 3–5)
Phase 8 (Frontend + E2E) ─────────────────────── Depends on Phases 5, 6
Phase 9 (Polish) ──────────────────────────────── Depends on all above
```

### TDD Execution Sequence

```text
1. Write all backend tests (Phase 7: T116, T117, T118) → ALL RED
2. Complete Phase 1 → `pytest tests/unit/domain/ -v` → 19 new tests green
3. Complete Phase 2 → interfaces importable
4. Complete Phase 3 → 9 more service tests green
5. Complete Phase 4 → 11 more pipeline tests green
6. Complete Phase 5 → 15 integration tests green
7. Complete Phase 6 → stubs ready for E2E
8. Write E2E tests (T119) → ALL RED
9. Complete Phase 8 (T120, T121) → 10 E2E tests green
10. Phase 9 → verify 100% coverage, all 95+ backend + 20 E2E tests green
```

### Parallel Opportunities

```text
Phase 1: T101, T102, T103, T104 can run in parallel (different entity files)
Phase 2: T105, T106 can run in parallel (different interface files)
Phase 3: T107, T108 can run in parallel (different service files)
Phase 5: T110, T111, T112 can run in parallel (schemas, error handlers, repos)
          T113, T114 depend on T110, T111, T112
Phase 7: T116, T117, T118 can run in parallel (different test files)
```

### Task → Test File Mapping

| Task | Production Module | Test File | Test Count |
|------|------------------|-----------|------------|
| T101 | `domain/entities/chat_session.py` | `tests/unit/domain/test_chat_session.py` | 3 |
| T102 | `domain/entities/user_query.py` | `tests/unit/domain/test_user_query.py` | 6 |
| T103 | `domain/entities/retrieved_context.py` | `tests/unit/domain/test_retrieved_context.py` | 5 |
| T104 | `domain/entities/ai_response.py` | `tests/unit/domain/test_ai_response.py` | 5 |
| T105 | `services/interfaces/llm_service.py` | `tests/conftest.py` (import) | — |
| T106 | `services/interfaces/vector_search_service.py` | `tests/conftest.py` (import) | — |
| T107 | `services/question_validator.py` | `tests/unit/services/test_question_validation.py` | 5 |
| T108 | `services/prompt_builder.py` | `tests/unit/services/test_prompt_builder.py` | 4 |
| T109 | `services/rag_pipeline_service.py` | `tests/unit/services/test_rag_pipeline.py` | 11 |
| T110 | `api/schemas.py` | Integration tests (transitive) | — |
| T111 | `api/error_handlers.py` | Integration tests (transitive) | — |
| T112 | `domain/repositories.py` | Integration tests (transitive) | — |
| T113 | `api/routes/sessions.py` | `tests/integration/test_session_api.py`, `test_rag_pipeline_api.py` | 15 |
| T114 | `main.py` | `tests/integration/conftest.py` (import) | — |
| T115 | `services/stubs/stub_services.py` | E2E tests (transitive) | — |
| T116 | (tests only) | 4 domain test files | 19 |
| T117 | (tests only) | 3 service test files | 20 |
| T118 | (tests only) | 2 integration test files | 15 |
| T119 | (tests only) | `e2e/chat-question-answering.spec.ts` | 10 |
| T120 | `frontend/src/ChatPage.tsx` + api + styles | `e2e/chat-question-answering.spec.ts` | 10 |
| T121 | Playwright config + stubs | E2E tests (transitive) | — |
| T122 | (verification only) | All test files | — |
| **Total** | **~16 production modules** | **~12 test files** | **~54 new backend + 10 new E2E** |

### Notes

- [P] tasks = different files, no dependencies between them
- Each task maps to exactly one commit
- Verify tests pass after each task before proceeding
- All external services remain behind interfaces — never implement real providers in this feature
- In-memory repositories are sufficient for the MVP
- SSE streaming uses FastAPI's `StreamingResponse` with `text/event-stream` content type
- Existing Feature 001 tests (75 backend + 10 E2E) must remain green throughout
