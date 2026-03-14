# Implementation Plan: Chat and Question Answering (RAG Query Pipeline)

**Branch**: `002-chat-and-question-answering` | **Date**: 2026-03-14 | **Spec**: `specs/002-chat-and-question-answering/spec.md`
**Input**: Feature specification from `specs/002-chat-and-question-answering/spec.md`
**Depends on**: `001-document-upload-indexing` (merged)

## Summary

Implement the RAG query pipeline for the AI Knowledge Base Assistant. Users submit questions through a chat interface. The system embeds the question, retrieves relevant document chunks via similarity search, constructs a grounded prompt, generates an answer via LLM, and streams the response back to the user via SSE. The full test suite (unit, integration, E2E) will be written in the Red state first — every task in this plan produces production code that turns failing tests Green.

## Technical Context

**Language/Version**: Python 3.11+ (backend), TypeScript + React 19 (frontend)
**Primary Dependencies**: FastAPI, Pydantic, uvicorn, sse-starlette (backend); React, Vite (frontend)
**Storage**: In-memory repositories (extending existing pattern from Feature 001)
**Testing**: pytest, pytest-asyncio, pytest-cov, httpx (backend); Playwright (E2E)
**Target Platform**: Linux/macOS server
**Project Type**: Web service (REST API + React SPA)
**Performance Goals**: First SSE token <5s; full answer <30s; acknowledgment <1s
**Constraints**: 1000-char max question; top-5 retrieval; 4000-token context budget; 100% line coverage
**Scale/Scope**: Single-user MVP; single knowledge index; streaming SSE responses

## Constitution Check

*GATE: Must pass before implementation begins.*

- [X] **Specification Gate**: Written specification exists at `specs/002-chat-and-question-answering/spec.md`
- [X] **Test Gate**: Tests written in Red state — 9 backend test files + 1 Playwright E2E file
- [X] **Coverage Gate**: `pyproject.toml` configured with `fail_under = 100`
- [X] **Architecture Gate**: Domain → Application → AI Pipeline → API layer separation defined below
- [X] **SOLID Gate**: All external services behind abstract interfaces; constructor injection throughout
- [X] **DRY Gate**: Shared concerns identified: question validation, error formatting, SSE event construction, prompt template
- [X] **UI Test Gate**: 10 Playwright E2E tests written in `frontend/e2e/chat-question-answering.spec.ts`
- [X] **Commit Gate**: Each task maps to one atomic commit; all tests must pass at each commit
- [X] **AI Isolation Gate**: `LLMService` (new), `EmbeddingService` (existing), `VectorSearchService` (extended with `search()`) behind interfaces
- [X] **Observability Gate**: Structured logging at each pipeline stage (embed, retrieve, prompt, generate)

## Project Structure

### Documentation (this feature)

```text
specs/002-chat-and-question-answering/
├── spec.md              # Feature specification (done)
├── plan.md              # This file
├── contracts/           # API contracts
│   └── sessions-api.md
└── tasks.md             # Task breakdown
```

### Source Code — New and Modified Files

```text
backend/src/app/
├── domain/
│   ├── entities/
│   │   ├── chat_session.py            # NEW — ChatSession entity
│   │   ├── user_query.py              # NEW — UserQuery entity + status machine
│   │   ├── retrieved_context.py       # NEW — RetrievedContext entity
│   │   └── ai_response.py            # NEW — AIResponse entity
│   └── repositories.py               # MODIFIED — add 4 new in-memory repos
├── services/
│   ├── interfaces/
│   │   ├── llm_service.py            # NEW — LLMServiceInterface (ABC)
│   │   └── vector_search_service.py  # MODIFIED — add search() method
│   ├── question_validator.py          # NEW — question validation logic
│   ├── prompt_builder.py             # NEW — prompt construction + context truncation
│   ├── rag_pipeline_service.py       # NEW — RAG orchestration service
│   └── stubs/
│       └── stub_services.py          # MODIFIED — add StubLLMService, extend StubVectorSearchService
├── api/
│   ├── routes/
│   │   └── sessions.py               # NEW — chat session + query endpoints
│   ├── schemas.py                     # MODIFIED — add session/query/response schemas
│   └── error_handlers.py             # MODIFIED — add chat-specific error codes
└── main.py                            # MODIFIED — wire new services and routes

backend/tests/
├── conftest.py                        # MODIFIED — add fixtures for new entities + mocks
├── unit/
│   ├── domain/
│   │   ├── test_chat_session.py       # NEW — ChatSession invariant tests
│   │   ├── test_user_query.py         # NEW — UserQuery status transition tests
│   │   ├── test_retrieved_context.py  # NEW — RetrievedContext invariant tests
│   │   └── test_ai_response.py       # NEW — AIResponse invariant tests
│   └── services/
│       ├── test_question_validation.py  # NEW — question validation tests
│       ├── test_prompt_builder.py       # NEW — prompt construction tests
│       └── test_rag_pipeline.py         # NEW — RAG pipeline orchestration tests
└── integration/
    ├── conftest.py                    # MODIFIED — add session test client setup
    ├── test_session_api.py            # NEW — session CRUD endpoint tests
    └── test_rag_pipeline_api.py       # NEW — query submission + SSE stream tests

frontend/
├── src/
│   ├── ChatPage.tsx                   # NEW — chat interface page
│   ├── api.ts                         # MODIFIED — add session/query API functions
│   ├── main.tsx                       # MODIFIED — add /chat route
│   └── index.css                      # MODIFIED — add chat styles
└── e2e/
    └── chat-question-answering.spec.ts  # NEW — 10 Playwright E2E tests
```

**Structure Decision**: Extends the existing web application layout from Feature 001. Backend adds new domain entities, a new RAG pipeline service, and new API routes. Frontend adds a chat page. The `VectorSearchServiceInterface` is extended with a `search()` method. A new `LLMServiceInterface` is introduced.

## Key Architecture Decisions

### 1. SSE for Streaming (not WebSocket)

Server-Sent Events are sufficient for unidirectional server→client streaming of LLM tokens. SSE is simpler than WebSocket, works through HTTP proxies, and auto-reconnects. The question is sent via a regular POST; the response streams back as SSE events.

### 2. VectorSearchService Extension

The existing `VectorSearchServiceInterface` has `store()` and `delete_by_document()`. This feature adds `search(query_vector, top_k) -> list[SearchResult]` where `SearchResult` contains `document_id`, `chunk_text`, `chunk_index`, `relevance_score`, and `document_filename`. This is additive — no existing tests break.

### 3. Prompt Builder as Separate Service

Prompt construction is extracted into its own `PromptBuilder` service (not embedded in the RAG pipeline). This supports:
- Independent testing of prompt logic
- Future prompt template swapping
- Token budget management in isolation

### 4. RAG Pipeline as Orchestration Service

`RAGPipelineService` follows the same pattern as `DocumentIngestionService` from Feature 001: constructor-injected dependencies, async execution, structured logging, status transitions, and failure handling.

## Complexity Tracking

No Constitution Check violations. All gates pass or are marked for completion during the TDD phase. No justifications needed.
