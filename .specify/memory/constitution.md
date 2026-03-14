<!--
SYNC IMPACT REPORT
==================
Version change: 0.0.0 (template) → 1.0.0
Bump rationale: MAJOR — initial ratification of project constitution from template.

Modified principles: N/A (first ratification)

Added sections:
  - Core Principles (13 principles)
  - Code Quality Standards (8 quality gates)
  - Domain Model (7 entities)
  - Governance (authority, amendment, enforcement)
  - Compliance Review (periodic verification)
  - Version Metadata

Removed sections: None

Templates requiring updates:
  - .specify/templates/plan-template.md — ✅ updated (Constitution Check gates aligned)
  - .specify/templates/spec-template.md — ✅ reviewed (no changes required)
  - .specify/templates/tasks-template.md — ✅ reviewed (no changes required)

Follow-up TODOs: None
-->

# AI Knowledge Assistant Constitution

This constitution governs how the AI Knowledge Base Assistant project MUST be designed, implemented, tested, and maintained. It is the supreme engineering authority. All contributors, tools, and automated agents MUST comply.

---

## Core Principles

### I. Specification-Driven Development

All features MUST begin with a written specification before any implementation work starts.

Each specification MUST define:

- User stories with acceptance criteria
- Expected behavior for all scenarios
- Test scenarios covering happy paths, edge cases, and error states

No implementation code may be written, generated, or committed until its specification exists and has been reviewed. This is **non-negotiable** when leveraging AI coding tools (Cursor, GitHub Copilot) to prevent unspecified drift.

---

### II. Test-First Development (TDD)

Tests MUST be written before implementation code. The mandatory development cycle is:

**Specification → Failing Tests → Implementation → Passing Tests → Refactor**

- Tests MUST exist and MUST fail before corresponding production code is written.
- No production code may exist without covering tests.
- The Red-Green-Refactor cycle is strictly enforced.

---

### III. Multi-Layer Testing Strategy

Testing MUST exist at three distinct layers:

**Unit Tests** — Validate deterministic logic in isolation:

- Document parsing and chunking
- Embedding pipeline orchestration
- Prompt construction
- Vector retrieval logic
- Domain services

External services MUST NOT be called. All external dependencies MUST be mocked or stubbed.

**Integration Tests** — Validate internal component interaction:

- API layer with application services
- RAG pipeline orchestration end-to-end (with mocked externals)
- Dependency wiring and configuration

External services MUST be mocked. Internal wiring MUST be real.

**End-to-End UI Tests** — Validate critical user flows with Playwright:

- Document upload flow
- Question submission flow
- AI answer rendering
- Error states (network failure, invalid input, server errors)
- Loading states and skeleton screens

All critical user journeys MUST have Playwright coverage.

---

### IV. 100% Coverage Requirement

The project MUST maintain **100% line coverage** across the entire codebase:

- Domain logic
- Application services
- API layer
- UI components
- Integration flows

Coverage MUST never decrease. There are no exceptions. Every pull request MUST maintain or increase coverage. Coverage reports MUST be generated and verified on every build.

---

### V. Deterministic AI Testing

LLM outputs are non-deterministic. Tests MUST NOT rely on exact AI-generated wording.

Tests MUST validate:

- Pipeline execution correctness (correct services called in correct order)
- Prompt construction (expected context and instructions assembled)
- Retrieved context correctness (relevant documents returned)
- Response schema structure (correct shape, required fields present)

LLM responses MUST be mocked in unit and integration tests. Structural and schema-based assertions MUST replace verbatim text matching.

---

### VI. Modular Architecture

The system MUST be organized into clearly separated layers:

| Layer | Responsibility |
|---|---|
| **Domain Layer** | Entities, value objects, domain rules |
| **Application Services** | Use-case orchestration, business workflows |
| **AI Pipeline Services** | RAG pipeline, embedding, retrieval, generation |
| **API Layer** | HTTP controllers, request/response mapping |
| **UI Layer** | Components, pages, user interaction |

Business logic MUST NOT exist in controllers or UI components. Each layer MUST be independently testable. Dependencies MUST flow inward (UI → API → Application → Domain).

---

### VII. SOLID Principles

All code MUST adhere to:

- **Single Responsibility** — Each module, class, and function has exactly one reason to change.
- **Open/Closed** — Modules are open for extension, closed for modification.
- **Liskov Substitution** — Subtypes MUST be substitutable for their base types without altering correctness.
- **Interface Segregation** — No client should depend on methods it does not use.
- **Dependency Inversion** — High-level modules MUST NOT depend on low-level modules; both depend on abstractions.

All dependencies MUST be injected to support test isolation and substitution.

---

### VIII. KISS Principle

The system MUST remain simple. The following are prohibited unless explicitly justified with documented rationale:

- Unnecessary abstractions that add indirection without value
- Premature optimization before profiling demonstrates a bottleneck
- Overengineered patterns (e.g., adding a message bus when direct calls suffice)

When in doubt, choose the simpler solution.

---

### IX. DRY Principle

No duplicated logic is permitted. When the same logic appears in more than one location, it MUST be extracted into a shared, well-named module or utility.

Reusable logic MUST be identified during code review and refactoring phases.

---

### X. AI Integration Boundaries

All AI and external intelligence interactions MUST be isolated behind dedicated service interfaces:

- `LLMService` — Language model inference
- `EmbeddingService` — Text-to-vector embedding
- `VectorSearchService` — Similarity search against vector stores
- `DocumentProcessingService` — Document ingestion, parsing, chunking

Application logic MUST NOT call AI provider APIs directly. All AI interactions flow through these service boundaries, enabling mock substitution and provider portability.

---

### XI. Observability and Debuggability

AI pipelines MUST include structured logging for:

- Prompts sent to the language model
- Retrieved context documents and relevance scores
- Model responses (or summaries for large outputs)
- Failure details with stack traces and context
- Pipeline timing (total latency and per-stage breakdown)

Logs MUST be structured (JSON or key-value) to support automated analysis. Every pipeline execution MUST be traceable end-to-end.

---

### XII. External Dependency Isolation

All external services MUST be abstracted behind interfaces (protocols, abstract classes, or equivalent):

- Language model APIs (OpenAI, Anthropic, etc.)
- Vector databases (Pinecone, Weaviate, ChromaDB, etc.)
- Storage systems (S3, local filesystem, etc.)
- Any third-party HTTP service

Tests MUST use mocks, stubs, or fakes for all external dependencies. No test may make a real network call to an external service.

---

### XIII. Frequent Small Commits

Commits MUST be small, focused, and frequent. Each commit MUST satisfy all of the following before being pushed:

- All tests pass (unit, integration, and E2E)
- Coverage remains at 100%
- No failing Playwright UI tests
- Build succeeds without errors or warnings

Atomic commits representing a single logical change are preferred over large, multi-concern commits.

---

## Code Quality Standards

### Quality Gates

Every change MUST pass all gates before merge. Failure at any gate blocks the change.

| Gate | Requirement |
|---|---|
| **Specification Gate** | A written specification exists and is approved before implementation begins. |
| **Test Gate** | Tests are written first and fail before implementation. All tests pass after implementation. |
| **Coverage Gate** | 100% line coverage maintained. No decrease permitted. |
| **Architecture Gate** | Changes respect layer boundaries. No business logic in controllers or UI. |
| **SOLID Gate** | Code adheres to all five SOLID principles. Dependencies are injected. |
| **DRY Gate** | No duplicated logic. Shared concerns are extracted. |
| **UI Test Gate** | All Playwright E2E tests pass for critical user flows. |
| **Commit Gate** | Commit is atomic, all tests pass, coverage holds, build succeeds. |

---

### Domain Model

The system MUST define and maintain the following core domain entities:

| Entity | Description |
|---|---|
| **Document** | An uploaded source document (PDF or other format) with metadata. |
| **Embedding** | A vector representation of a document chunk, stored for similarity search. |
| **KnowledgeIndex** | A collection of embeddings representing an indexed knowledge base. |
| **ChatSession** | A conversation session containing a sequence of user queries and AI responses. |
| **UserQuery** | A question submitted by the user within a chat session. |
| **RetrievedContext** | Document chunks retrieved via vector search as context for answer generation. |
| **AIResponse** | The generated answer produced by the LLM from retrieved context. |

Domain entities MUST be defined in the Domain Layer and MUST NOT contain infrastructure concerns (database annotations, serialization decorators, etc.).

---

## Governance

### Authority

This constitution is the **supreme engineering authority** for the AI Knowledge Base Assistant project. It supersedes all other practices, conventions, ad-hoc decisions, and tool-generated suggestions.

All contributors — human and AI — MUST comply. AI coding tools (Cursor, GitHub Copilot) MUST be guided by specifications and tests that enforce these principles.

### Amendment Procedure

Amendments to this constitution MUST follow this process:

1. **Documented Rationale** — A written proposal explaining what changes, why, and the expected impact.
2. **Semantic Version Increment** — Version MUST be incremented per semantic versioning:
   - MAJOR: Principle removal, redefinition, or backward-incompatible governance change.
   - MINOR: New principle added or existing principle materially expanded.
   - PATCH: Clarification, wording fix, or non-semantic refinement.
3. **Consensus Approval** — All active project maintainers MUST review and approve the amendment.
4. **Documentation Update** — All dependent templates, specifications, and guidance documents MUST be updated to reflect the amendment.
5. **Sync Impact Report** — An impact report MUST be generated and embedded in the updated constitution.

### Enforcement Mechanism

- All pull requests and code reviews MUST verify compliance with this constitution.
- CI pipelines MUST enforce the Coverage Gate (100%), Test Gate, and Build Gate automatically.
- Architecture violations detected during review MUST be resolved before merge.
- Non-compliance MUST be treated as a blocking issue.

---

## Compliance Review

Periodic reviews MUST be conducted to verify ongoing compliance:

| Check | Frequency | Verification |
|---|---|---|
| **100% coverage maintained** | Every CI build | Automated coverage report; build fails if coverage drops. |
| **UI tests remain stable** | Every CI build | Playwright test suite passes; flaky tests are fixed immediately. |
| **Architecture remains modular** | Every pull request | Reviewer verifies layer boundaries are respected. |
| **AI integrations remain isolated** | Every pull request | No direct AI API calls outside designated service interfaces. |
| **Domain model integrity** | Monthly | Entities align with specification; no infrastructure leakage. |
| **Constitution currency** | Quarterly | Constitution reviewed for relevance; amended if project scope evolves. |

Non-compliance discovered during review MUST be addressed with a remediation plan and timeline.

---

## Version Metadata

**Version**: 1.0.0 | **Ratified**: 2026-03-14 | **Last Amended**: 2026-03-14
