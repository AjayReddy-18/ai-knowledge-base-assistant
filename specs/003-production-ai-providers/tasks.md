# Tasks: Production AI Providers (Gemini Integration)

**Input**: Design documents from `specs/003-production-ai-providers/`
**Prerequisites**: plan.md (required), spec.md (required), Features 001 and 002 merged
**Tests**: All test files MUST be written first (Red state). Every task below implements production code to turn specific failing tests Green.
**TDD**: Specification → Failing Tests (first) → **Implementation (this plan)** → Passing Tests → Refactor

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel (different files, no dependencies)
- **[Story]**: Which user story this task belongs to (US1–US4, or INFRA for shared infrastructure)

---

## Phase 1: Setup and Dependencies

**Purpose**: Add the new dependency and create the package structure.

- [X] T301 [INFRA] Add `google-genai` to `backend/requirements.txt`
  - **Description**: Add `google-genai>=1.0.0` to `backend/requirements.txt`. Run `pip install -r requirements.txt` to verify installation.
  - **Tests**: None (infrastructure)
  - **Modules**: `backend/requirements.txt`
  - **Commit**: `chore: add google-genai dependency`

- [X] T302 [INFRA] Create `backend/src/app/services/gemini/` package with `__init__.py`
  - **Description**: Create the `gemini/` package directory with an `__init__.py` that will export `GeminiEmbeddingService` and `GeminiLLMService`. Initially import nothing (the classes don't exist yet). Add the `gemini/` package to coverage omit in `pyproject.toml` temporarily — it will be un-omitted once tests cover it.
  - **Tests**: None (infrastructure)
  - **Modules**: `backend/src/app/services/gemini/__init__.py`
  - **Commit**: `chore: create gemini service package structure`

**Checkpoint**: Package structure created, dependency installed.

---

## Phase 2: Tests — Red State

**Purpose**: Write all unit and integration tests before any production code. Tests MUST fail at this point.

**⚠ CRITICAL**: All tests in this phase must be written and committed while still failing. The subsequent phases turn them Green.

- [X] T303 [P] [US1] Write unit tests for `GeminiEmbeddingService` in `backend/tests/unit/services/gemini/test_gemini_embedding_service.py`
  - **Description**: Write 10 unit tests covering:
    - UT-301: `embed()` returns 768-dimensional vector; mock verifies correct model and `output_dimensionality=768`
    - UT-302: `embed_batch()` with 3 texts returns 3 vectors of 768 dimensions; single API call
    - UT-303: `embed_batch([])` returns `[]` without API call
    - UT-304: `embed("")` raises `ValueError`
    - UT-305: API 429 rate limit → raises error with "rate limited" message
    - UT-306: API 500 server error → raises error with "service unavailable" message
    - UT-307: API timeout → raises timeout error
    - UT-308: Authentication error → raises error with "Authentication failed" message
    - UT-309: Successful call produces structured log (model, count, latency, status=success)
    - UT-310: Failed call produces structured log (model, error type, status=error)
  - All tests mock `genai.Client` at the module level. No real API calls.
  - **Tests**: `backend/tests/unit/services/test_gemini_embedding_service.py` (10 tests)
  - **Modules**: Test file only
  - **Commit**: `test: add unit tests for GeminiEmbeddingService (Red state)`

- [X] T304 [P] [US2] Write unit tests for `GeminiLLMService` in `backend/tests/unit/services/gemini/test_gemini_llm_service.py`
  - **Description**: Write 9 unit tests covering:
    - UT-320: `generate()` yields token strings from mocked stream
    - UT-321: `generate()` with API failure mid-stream raises error
    - UT-322: `generate_full()` returns dict with `text`, `model_id="gemini-2.0-flash"`, `prompt_tokens`, `completion_tokens`
    - UT-323: `generate_full()` with API error raises descriptive error
    - UT-324: API 429 rate limit → raises error with "rate limited" message
    - UT-325: API timeout → raises timeout error
    - UT-326: Generation config uses `temperature=0.3`, `max_output_tokens=2048`
    - UT-327: Streaming call produces structured log (model, prompt length, latency)
    - UT-328: Non-streaming call produces structured log (model, tokens, latency)
  - All tests mock `genai.Client` at the module level. No real API calls.
  - **Tests**: `backend/tests/unit/services/test_gemini_llm_service.py` (9 tests)
  - **Modules**: Test file only
  - **Commit**: `test: add unit tests for GeminiLLMService (Red state)`

- [X] T305 [P] [US3] Write unit tests for provider selection in `backend/tests/unit/services/gemini/test_provider_selection.py`
  - **Description**: Write 5 unit tests covering:
    - UT-340: `GEMINI_API_KEY` not set → `create_app()` uses stub services
    - UT-341: `GEMINI_API_KEY` set to valid value → `create_app()` uses Gemini services
    - UT-342: `GEMINI_API_KEY` set to empty string → `create_app()` raises `ValueError`
    - UT-343: `GEMINI_API_KEY` set to whitespace → `create_app()` raises `ValueError`
    - UT-344: `overrides` dict overrides Gemini provider even when key is set
  - Tests use `monkeypatch` to set/unset environment variables. Mock `GeminiEmbeddingService` and `GeminiLLMService` imports to avoid requiring a real API key.
  - **Tests**: `backend/tests/unit/services/test_provider_selection.py` (5 tests)
  - **Modules**: Test file only
  - **Commit**: `test: add unit tests for environment-based provider selection (Red state)`

**Checkpoint**: 24 new unit tests written, all failing. Existing 154 tests still pass.

---

## Phase 3: GeminiEmbeddingService Implementation

**Purpose**: Implement the embedding service to turn the 10 embedding unit tests Green.

**Prerequisites**: Phase 2 (test files committed).

- [X] T306 [US1] Implement `GeminiEmbeddingService` in `backend/src/app/services/gemini/gemini_embedding_service.py`
  - **Description**: Create `GeminiEmbeddingService` implementing `EmbeddingServiceInterface`:
    - Constructor accepts `api_key: str`, creates `genai.Client(api_key=api_key)` once.
    - `async embed(text: str) -> list[float]`:
      1. Validate text is non-empty; raise `ValueError` if empty.
      2. Call `self._client.aio.models.embed_content(model="gemini-embedding-001", contents=text, config={"output_dimensionality": 768})`.
      3. Extract embedding vector from response.
      4. Log: model, latency, status.
      5. Return the vector.
    - `async embed_batch(texts: list[str]) -> list[list[float]]`:
      1. If `texts` is empty, return `[]` immediately.
      2. Call `self._client.aio.models.embed_content(model="gemini-embedding-001", contents=texts, config={"output_dimensionality": 768})`.
      3. Extract embedding vectors from response.
      4. Log: model, count, latency, status.
      5. Return list of vectors.
    - Error handling: catch `google.genai` exceptions and map to descriptive error messages (rate limit, auth, timeout, server error).
    - All logging is structured with model name, input count, latency, and status.
  - **Tests**: `backend/tests/unit/services/test_gemini_embedding_service.py` (10 tests → Green)
  - **Modules**: `backend/src/app/services/gemini/gemini_embedding_service.py`
  - **Commit**: `feat: implement GeminiEmbeddingService with error handling and logging`

- [X] T307 [INFRA] Update `backend/src/app/services/gemini/__init__.py` to export `GeminiEmbeddingService`
  - **Description**: Add import and `__all__` entry for `GeminiEmbeddingService`.
  - **Tests**: Validated transitively by import in unit tests
  - **Modules**: `backend/src/app/services/gemini/__init__.py`
  - **Commit**: `chore: export GeminiEmbeddingService from gemini package`

**Checkpoint**: 10 embedding unit tests pass. `pytest tests/unit/services/test_gemini_embedding_service.py -v` green.

---

## Phase 4: GeminiLLMService Implementation

**Purpose**: Implement the LLM service to turn the 9 LLM unit tests Green.

**Prerequisites**: Phase 2 (test files committed). Can run in parallel with Phase 3.

- [ ] T308 [US2] Implement `GeminiLLMService` in `backend/src/app/services/gemini/gemini_llm_service.py`
  - **Description**: Create `GeminiLLMService` implementing `LLMServiceInterface`:
    - Constructor accepts `api_key: str`, creates `genai.Client(api_key=api_key)` once.
    - `generate(prompt: str) -> AsyncIterator[str]`:
      1. Call `self._client.aio.models.generate_content_stream(model="gemini-2.0-flash", contents=prompt, config={"temperature": 0.3, "max_output_tokens": 2048})`.
      2. Async iterate over response chunks, yielding `chunk.text` for each.
      3. Log: model, prompt length, latency, status.
    - `async generate_full(prompt: str) -> dict`:
      1. Call `self._client.aio.models.generate_content(model="gemini-2.0-flash", contents=prompt, config={"temperature": 0.3, "max_output_tokens": 2048})`.
      2. Extract text, usage metadata.
      3. Return `{"text": response.text, "model_id": "gemini-2.0-flash", "prompt_tokens": usage.prompt_token_count, "completion_tokens": usage.candidates_token_count}`.
      4. Log: model, prompt/completion tokens, latency, status.
    - Error handling: catch `google.genai` exceptions and map to descriptive error messages.
  - **Tests**: `backend/tests/unit/services/test_gemini_llm_service.py` (9 tests → Green)
  - **Modules**: `backend/src/app/services/gemini/gemini_llm_service.py`
  - **Commit**: `feat: implement GeminiLLMService with streaming and error handling`

- [ ] T309 [INFRA] Update `backend/src/app/services/gemini/__init__.py` to export `GeminiLLMService`
  - **Description**: Add import and `__all__` entry for `GeminiLLMService`.
  - **Tests**: Validated transitively by import in unit tests
  - **Modules**: `backend/src/app/services/gemini/__init__.py`
  - **Commit**: `chore: export GeminiLLMService from gemini package`

**Checkpoint**: 19 new unit tests pass (10 embedding + 9 LLM). `pytest tests/unit/services/test_gemini_*.py -v` green.

---

## Phase 5: Provider Selection in App Factory

**Purpose**: Wire Gemini services into the app factory based on environment configuration. Turns the 5 provider selection tests Green.

**Prerequisites**: Phases 3 and 4 (Gemini service classes exist).

- [ ] T310 [US3] Update `backend/src/app/main.py` with environment-based provider selection
  - **Description**: Modify `create_app()`:
    1. Import `os` at the top of the file.
    2. Read `gemini_api_key = os.environ.get("GEMINI_API_KEY")`.
    3. If `gemini_api_key is not None`:
       - If `gemini_api_key.strip() == ""`: raise `ValueError("GEMINI_API_KEY is set but empty. Provide a valid key or unset the variable.")`.
       - Otherwise: import and instantiate `GeminiEmbeddingService(api_key=gemini_api_key)` and `GeminiLLMService(api_key=gemini_api_key)`.
    4. If `gemini_api_key is None`: use existing stubs (current behavior).
    5. The `overrides` dict MUST still take precedence: check overrides first, then environment, then stubs.
    6. Log which provider was selected at startup (INFO level).
  - **Tests**: `backend/tests/unit/services/test_provider_selection.py` (5 tests → Green)
  - **Modules**: `backend/src/app/main.py`
  - **Commit**: `feat: add environment-based Gemini provider selection in app factory`

**Checkpoint**: All 24 new unit tests pass. All 154 existing tests still pass. `pytest tests/ -v` green.

---

## Phase 6: Coverage and Omission Cleanup

**Purpose**: Ensure 100% coverage across all new and existing code. Remove any temporary coverage omissions.

- [ ] T311 [INFRA] Update `backend/pyproject.toml` coverage configuration
  - **Description**: The `gemini/` package was temporarily added to coverage omit in Phase 1. Now that all Gemini code is tested, remove the omit entry so `services/gemini/` is included in coverage reporting. Verify 100% coverage with `pytest --cov=src --cov-report=term-missing`.
  - **Tests**: All test files
  - **Modules**: `backend/pyproject.toml`
  - **Commit**: `chore: include gemini package in coverage reporting`

**Checkpoint**: `pytest --cov=src --cov-report=term-missing` shows 100% coverage including all `services/gemini/` files.

---

## Phase 7: Final Verification

**Purpose**: Run the full test suite and verify backward compatibility.

- [ ] T312 [INFRA] Run full test suite and verify 100% coverage
  - **Description**: Execute all verification steps:
    1. `pytest --cov=src --cov-report=term-missing` — all backend tests pass with 100% coverage.
    2. `cd frontend && npx playwright test` — all 20 E2E tests pass (using stubs).
    3. Verify no existing test was modified.
    4. Verify `google-genai` is not imported outside `services/gemini/`.
  - **Tests**: All test files
  - **Commit**: `test: verify 100% coverage with Gemini providers`

**Checkpoint**: ALL tests pass. 100% coverage. Full backward compatibility confirmed.

---

## Dependencies & Execution Order

### Phase Dependencies

```text
Phase 1 (Setup) ──────────────────────────────── No dependencies
Phase 2 (Tests — Red state) ──────────────────── Depends on Phase 1 (package exists for imports)
Phase 3 (GeminiEmbeddingService) ─────────────── Depends on Phase 2 (tests exist)
Phase 4 (GeminiLLMService) ───────────────────── Depends on Phase 2 (parallel with Phase 3)
Phase 5 (Provider Selection) ─────────────────── Depends on Phases 3 and 4
Phase 6 (Coverage Cleanup) ───────────────────── Depends on Phase 5
Phase 7 (Final Verification) ─────────────────── Depends on all above
```

### Parallel Opportunities

```text
Phase 2: T303, T304, T305 can run in parallel (different test files)
Phase 3 and Phase 4 can run in parallel (different service files)
```

### Task → Test File Mapping

| Task | Production Module | Test File | Test Count |
|------|------------------|-----------|------------|
| T303 | (test only) | `tests/unit/services/test_gemini_embedding_service.py` | 10 |
| T304 | (test only) | `tests/unit/services/test_gemini_llm_service.py` | 9 |
| T305 | (test only) | `tests/unit/services/test_provider_selection.py` | 5 |
| T306 | `services/gemini/gemini_embedding_service.py` | `test_gemini_embedding_service.py` | 10 |
| T307 | `services/gemini/__init__.py` | (transitive) | — |
| T308 | `services/gemini/gemini_llm_service.py` | `test_gemini_llm_service.py` | 9 |
| T309 | `services/gemini/__init__.py` | (transitive) | — |
| T310 | `main.py` | `test_provider_selection.py` | 5 |
| T311 | `pyproject.toml` | All tests (transitive) | — |
| T312 | (verification only) | All test files | 174+ existing + 24 new |
| **Total** | **4 production modules** | **3 new test files** | **24 new + 174 existing** |

### Implementation Strategy: TDD Green Phase

1. Complete Phase 1 → package structure ready
2. Complete Phase 2 → 24 new tests committed, all failing (Red)
3. Complete Phase 3 → `pytest tests/unit/services/test_gemini_embedding_service.py -v` → **10 tests Green**
4. Complete Phase 4 → `pytest tests/unit/services/test_gemini_llm_service.py -v` → **9 more tests Green** (19 total)
5. Complete Phase 5 → `pytest tests/unit/services/test_provider_selection.py -v` → **5 more tests Green** (24 total)
6. Complete Phase 6 → coverage omits removed
7. Complete Phase 7 → **ALL tests Green**, 100% coverage, backward compatibility verified

### Notes

- [P] tasks = different files, no dependencies between them
- Each task maps to exactly one commit
- Verify tests pass after each task before proceeding
- The `google-genai` client is ALWAYS mocked in tests — no real API calls
- Existing 154 backend tests + 20 E2E tests must remain untouched and passing throughout
