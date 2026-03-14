# Implementation Plan: Production AI Providers (Gemini Integration)

**Branch**: `003-production-ai-providers` | **Date**: 2026-03-14 | **Spec**: `specs/003-production-ai-providers/spec.md`
**Input**: Feature specification from `specs/003-production-ai-providers/spec.md`
**Depends on**: Feature 001 (merged), Feature 002 (merged)

## Summary

Replace the stub AI service implementations with production providers backed by the Google Gemini API. Two new classes — `GeminiEmbeddingService` and `GeminiLLMService` — implement the existing `EmbeddingServiceInterface` and `LLMServiceInterface` respectively. The app factory selects between stubs and real providers based on the `GEMINI_API_KEY` environment variable. All existing APIs, tests, and frontend code remain unchanged.

## Technical Context

**Language/Version**: Python 3.11+ (backend only — no frontend changes)
**Primary Dependencies**: FastAPI, Pydantic, uvicorn (existing); `google-genai` (new)
**Storage**: In-memory repositories (unchanged)
**Testing**: pytest, pytest-asyncio, pytest-cov, httpx (existing); all new tests mock the `google-genai` client
**Target Platform**: Linux/macOS server
**Project Type**: Web service (REST API + React SPA — only backend services change)
**Performance Goals**: Embedding <5s single / <15s batch; first LLM token <5s; 30s timeout ceiling
**Constraints**: 100% line coverage; `google-genai` imported only inside `services/gemini/`; existing tests unmodified
**Scale/Scope**: Single-user MVP; adds 2 service classes, modifies 1 file (`main.py`)

## Constitution Check

*GATE: Must pass before implementation begins.*

- [X] **Specification Gate**: Written specification exists at `specs/003-production-ai-providers/spec.md`
- [X] **Test Gate**: 28 unit tests + 4 integration tests defined in spec (TDD — tests written first)
- [X] **Coverage Gate**: `pyproject.toml` configured with `fail_under = 100`; new Gemini modules must achieve 100%
- [X] **Architecture Gate**: Gemini services live in Application/AI Pipeline layer behind interfaces; no domain or API layer changes
- [X] **SOLID Gate**: `GeminiEmbeddingService` and `GeminiLLMService` implement existing ABCs via constructor injection
- [X] **DRY Gate**: Shared error mapping logic extracted within the `gemini/` package; no duplication with stubs
- [X] **UI Test Gate**: No new UI tests needed — existing 20 Playwright E2E tests remain valid (use stubs)
- [X] **Commit Gate**: Each task maps to one atomic commit; all tests must pass at each commit
- [X] **AI Isolation Gate**: `google-genai` is imported exclusively inside `services/gemini/` (Principles X, XII)
- [X] **Observability Gate**: Structured logging at each API call (model, tokens, latency, success/error)

## Project Structure

### Documentation (this feature)

```text
specs/003-production-ai-providers/
├── spec.md              # Feature specification (done)
├── plan.md              # This file
└── tasks.md             # Task breakdown
```

### Source Code — New and Modified Files

```text
backend/src/app/
├── services/
│   ├── gemini/                          # NEW — production Gemini implementations
│   │   ├── __init__.py                 # NEW — exports GeminiEmbeddingService, GeminiLLMService
│   │   ├── gemini_embedding_service.py # NEW — EmbeddingServiceInterface implementation
│   │   └── gemini_llm_service.py       # NEW — LLMServiceInterface implementation
│   ├── stubs/
│   │   └── stub_services.py            # UNCHANGED
│   └── interfaces/
│       ├── embedding_service.py        # UNCHANGED
│       ├── llm_service.py              # UNCHANGED
│       └── vector_search_service.py    # UNCHANGED
└── main.py                              # MODIFIED — provider selection logic

backend/tests/
├── unit/
│   └── services/
│       ├── test_gemini_embedding_service.py  # NEW — 10 unit tests
│       ├── test_gemini_llm_service.py        # NEW — 9 unit tests
│       └── test_provider_selection.py        # NEW — 5 unit tests
└── integration/
    ├── test_ingestion_pipeline.py            # UNCHANGED (uses mocks)
    └── test_rag_pipeline_api.py              # UNCHANGED (uses mocks)

backend/requirements.txt                      # MODIFIED — add google-genai
```

**Structure Decision**: Extends the existing backend service layout. The new `services/gemini/` package mirrors `services/stubs/` — both are concrete implementations selected by the app factory. No frontend, domain, or API layer changes.

## Key Architecture Decisions

### 1. Package Isolation for Gemini Client

All `google-genai` imports are confined to `services/gemini/`. This means:
- If Gemini is replaced with another provider later, only this package changes.
- Tests outside `services/gemini/` never need to mock Google-specific types.
- CI can run all existing tests without `google-genai` installed (stubs don't import it).

### 2. Lazy Import in App Factory

The app factory imports `GeminiEmbeddingService` and `GeminiLLMService` **only when `GEMINI_API_KEY` is set**. This prevents import errors in environments where `google-genai` is not installed (though it will be in `requirements.txt`).

### 3. Constructor Injection of API Key

The API key is passed as a constructor argument, not read from `os.environ` inside the service classes. This enables:
- Unit tests to instantiate services with a fake key.
- The app factory to remain the single configuration authority.

### 4. Coverage Strategy for External Client

The `google-genai` client is mocked at the `genai.Client` level in all unit tests. The mock is patched at the module level inside `services/gemini/`. Integration tests use the `overrides` mechanism to inject mock services, identical to the existing test pattern.

## Complexity Tracking

No Constitution Check violations. All gates pass. No justifications needed.
