# Feature Specification: Chat and Question Answering (RAG Query Pipeline)

**Feature Branch**: `002-chat-and-question-answering`
**Created**: 2026-03-14
**Status**: Draft
**Constitution**: v1.0.0
**Depends on**: `001-document-upload-indexing` (Documents must be indexed before they can be queried)

---

## Overview

Users ask questions about their uploaded documents through a chat interface. The system embeds the user's question, retrieves the most relevant document chunks from the vector index via similarity search, constructs a grounded prompt combining the question with retrieved context, sends the prompt to an LLM, and streams the generated answer back to the user.

This is the second foundational feature of the RAG pipeline. Feature 001 populated the knowledge base; this feature makes it queryable. Together they form the complete Retrieval-Augmented Generation loop.

### Scope

**In scope:**

- Chat session creation and management
- Free-text question submission via the UI
- Question embedding via `EmbeddingService`
- Similarity search against the vector index via `VectorSearchService`
- Context assembly from retrieved document chunks
- Prompt construction combining question + retrieved context + system instructions
- Answer generation via `LLMService`
- Streaming response delivery to the UI
- Chat history display (questions and answers within a session)
- Source attribution (which document chunks informed the answer)
- Empty knowledge base handling (no documents indexed)

**Out of scope:**

- Multi-turn conversation memory / follow-up question resolution (future feature)
- User authentication and per-user sessions (separate feature)
- Custom system prompts or prompt templates configurable by users
- Fine-tuning or model selection by the user
- Document upload (covered by Feature 001)
- Chat session search or export

---

## User Scenarios & Testing

### User Story 1 — Ask a Question and Receive an Answer (Priority: P1)

A user types a question about their uploaded documents and submits it. The system retrieves relevant context, generates an answer using the LLM, and displays it in the chat.

**Why this priority**: This is the core RAG action — the reason the system exists. Without it, the knowledge base has no utility.

**Independent Test**: Upload a document, ask a question about its content, verify the system returns an answer with source references.

**Acceptance Scenarios**:

1. **Given** at least one document is in `ready` state, **When** the user submits a question, **Then** the system returns a generated answer within the chat interface.
2. **Given** the user submits a question, **When** the RAG pipeline completes, **Then** the answer includes source attributions listing the document filename(s) and chunk text used as context.
3. **Given** the user submits a question, **When** the system processes it, **Then** the response is streamed token-by-token to the UI so the user sees progressive output.

---

### User Story 2 — View Retrieved Context Sources (Priority: P2)

After receiving an answer, the user wants to know which documents and passages informed it. The UI displays collapsible source references beneath the answer.

**Why this priority**: Transparency and trust are critical for RAG systems. Users must verify answers against original sources.

**Independent Test**: Ask a question, verify the response includes source references with document filenames, chunk text excerpts, and relevance scores.

**Acceptance Scenarios**:

1. **Given** an answer has been generated, **When** the user views the answer, **Then** source references are displayed showing: document filename, chunk excerpt (first 200 characters), and relevance score.
2. **Given** an answer used context from multiple documents, **When** sources are displayed, **Then** they are ordered by relevance score (highest first).
3. **Given** an answer was generated, **When** the user clicks a source reference, **Then** the full chunk text is revealed in an expandable section.

---

### User Story 3 — Manage Chat Sessions (Priority: P3)

A user can create new chat sessions and view their chat history. Each session maintains an independent conversation thread.

**Why this priority**: Session management enables users to organize different lines of inquiry. Lower priority because the core ask-and-answer flow must work first.

**Independent Test**: Create a session, ask two questions, verify both question-answer pairs appear in chronological order.

**Acceptance Scenarios**:

1. **Given** the user navigates to the chat page, **When** no session exists, **Then** a new session is created automatically and an empty state message is displayed with a prompt to ask a question.
2. **Given** the user is in a session, **When** they submit multiple questions, **Then** all question-answer pairs are displayed in chronological order within the session.
3. **Given** the user wants a fresh conversation, **When** they click "New Chat", **Then** a new empty session is created and the UI switches to it.
4. **Given** multiple sessions exist, **When** the user views the session list, **Then** each session shows its title (derived from the first question), creation date, and message count.

---

### User Story 4 — Handle Empty Knowledge Base (Priority: P4)

When no documents have been uploaded and the user submits a question, the system should return a clear error message prompting the user to upload documents first.

**Why this priority**: Graceful degradation prevents user confusion when the prerequisite (indexed documents) is missing.

**Independent Test**: With no documents uploaded, ask a question, verify the system returns a helpful message rather than an error.

**Acceptance Scenarios**:

1. **Given** no documents are in `ready` state, **When** the user submits a question, **Then** the system returns a message: "No documents have been indexed yet. Please upload documents before asking questions."
2. **Given** all documents are in `failed` state, **When** the user submits a question, **Then** the same "No documents have been indexed" message is returned (failed documents are not queryable).

---

### User Story 5 — Handle Pipeline Failures Gracefully (Priority: P5)

When the RAG pipeline encounters failures (LLM unavailable, embedding service down, vector search failure), the user receives a clear error message.

**Why this priority**: Error handling ensures robustness. Required for production readiness.

**Independent Test**: Mock the LLM service to fail, submit a question, verify the user sees an error message without a crash.

**Acceptance Scenarios**:

1. **Given** the `LLMService` is unavailable, **When** the user submits a question, **Then** the system displays: "Unable to generate an answer at this time. Please try again later."
2. **Given** the `EmbeddingService` is unavailable, **When** the user submits a question, **Then** the system displays: "Unable to process your question. Please try again later."
3. **Given** the `VectorSearchService` returns zero results for a well-formed question, **When** the answer is generated, **Then** the system indicates that no relevant context was found but still attempts an answer, noting the low confidence.

---

## Edge Cases

- **Very long question**: A question exceeding 1000 characters. System MUST truncate or reject with a message: "Question must not exceed 1000 characters."
- **Empty question**: A question that is empty or whitespace-only. System MUST reject with a message: "Please enter a question."
- **Single-word question**: A question like "What?" System MUST process it normally; the vector search may return low-relevance results.
- **Question about non-indexed content**: A question about a topic not covered by any uploaded document. System MUST still return an answer, but the answer should note that limited relevant context was found.
- **Special characters in question**: Questions with unicode, code snippets, or markdown. System MUST handle them without parsing errors.
- **Concurrent questions in same session**: Two questions submitted rapidly in the same session. System MUST process both independently without interference and maintain correct ordering.
- **Very large context window**: When retrieved chunks exceed the LLM's context limit, the system MUST truncate context to fit, preferring the highest-relevance chunks.
- **All documents in `failed` state**: Same behavior as empty knowledge base — no `ready` documents means no searchable index.

---

## Failure Scenarios

| ID | Trigger | Expected Behavior |
|---|---|---|
| **FS-101** | `LLMService` unavailable or returns error | UserQuery status set to `failed`. Reason: "LLM service unavailable." AIResponse not created. Structured log emitted. |
| **FS-102** | `EmbeddingService` unavailable (cannot embed question) | UserQuery status set to `failed`. Reason: "Embedding service unavailable." Pipeline aborts before retrieval. |
| **FS-103** | `VectorSearchService` unavailable | UserQuery status set to `failed`. Reason: "Search service unavailable." Pipeline aborts before generation. |
| **FS-104** | `VectorSearchService` returns zero results | Pipeline continues. LLM receives question with no context. Response includes a low-confidence notice. |
| **FS-105** | `LLMService` response exceeds timeout (>30 seconds) | UserQuery status set to `failed`. Reason: "Answer generation timed out." Partial response discarded. |
| **FS-106** | `LLMService` returns empty response | UserQuery status set to `failed`. Reason: "LLM returned an empty response." |
| **FS-107** | Question embedding dimension mismatch with index | UserQuery status set to `failed`. Reason: "Embedding dimension mismatch." Logged with expected vs actual. |

---

## Requirements

### Functional Requirements

- **FR-101**: System MUST accept a question as a text string via a REST API endpoint.
- **FR-102**: System MUST embed the user's question into a vector via `EmbeddingService`.
- **FR-103**: System MUST perform similarity search against the vector index via `VectorSearchService`, returning the top-K most relevant chunks (default K=5).
- **FR-104**: System MUST construct a prompt combining: (a) a system instruction, (b) retrieved context chunks with source metadata, and (c) the user's question.
- **FR-105**: System MUST send the constructed prompt to `LLMService` and return the generated answer.
- **FR-106**: System MUST stream the LLM response token-by-token to the client via Server-Sent Events (SSE).
- **FR-107**: System MUST create a `UserQuery` entity for each submitted question with the original question text and processing status.
- **FR-108**: System MUST create `RetrievedContext` entities for each chunk returned by similarity search, recording the chunk text, document source, relevance score, and rank.
- **FR-109**: System MUST create an `AIResponse` entity for the generated answer, linked to the `UserQuery` and its `RetrievedContext` entries.
- **FR-110**: System MUST create and manage `ChatSession` entities grouping related queries and responses.
- **FR-111**: System MUST provide an API endpoint to create a new chat session.
- **FR-112**: System MUST provide an API endpoint to list all chat sessions with summary metadata.
- **FR-113**: System MUST provide an API endpoint to retrieve a single chat session with its full message history.
- **FR-114**: System MUST provide an API endpoint to delete a chat session and cascade-delete all associated queries, responses, and retrieved contexts.
- **FR-115**: System MUST validate that the question is non-empty and does not exceed 1000 characters.
- **FR-116**: System MUST return a helpful message when no documents are in `ready` state.
- **FR-117**: System MUST log the full RAG pipeline execution with structured logs at each stage: embed question, retrieve context, construct prompt, generate answer — each with timing.
- **FR-118**: System MUST include source attributions in the API response, listing retrieved document filenames, chunk excerpts, and relevance scores.
- **FR-119**: System MUST auto-generate a chat session title from the first question (first 80 characters, truncated at a word boundary).
- **FR-120**: System MUST handle context window limits by truncating retrieved context to fit within the LLM's maximum token budget (configurable, default: 4000 tokens for context).

### Non-Functional Requirements

- **NFR-101**: Question submission MUST return an initial acknowledgment (query ID + status) within 1 second.
- **NFR-102**: First token of the streamed response MUST arrive within 5 seconds of question submission for a typical query.
- **NFR-103**: Full answer generation MUST complete within 30 seconds.
- **NFR-104**: The system MUST handle at least 3 concurrent question submissions without degradation.
- **NFR-105**: All AI service calls (`LLMService`, `EmbeddingService`, `VectorSearchService`) MUST be behind interfaces per Constitution Principle X.
- **NFR-106**: All pipeline stages MUST emit structured logs per Constitution Principle XI.
- **NFR-107**: No external service may be called directly from application logic; all MUST flow through service interfaces per Constitution Principle XII.
- **NFR-108**: The chat UI MUST be accessible (WCAG 2.1 AA) — keyboard-navigable, screen-reader compatible, with proper ARIA roles for the chat message list.

---

## Domain Entities

### ChatSession

Represents a conversation thread containing a sequence of user queries and AI responses.

| Attribute | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier, generated on creation. |
| `title` | string \| null | Session title, auto-generated from the first question. Null until first query. |
| `messageCount` | integer | Total number of messages (queries + responses) in this session. |
| `createdAt` | datetime | Timestamp when the session was created. |
| `updatedAt` | datetime | Timestamp of the most recent message in this session. |

**Invariants**:
- `messageCount` MUST be ≥ 0.
- `updatedAt` MUST be ≥ `createdAt`.

### UserQuery

Represents a question submitted by the user within a chat session.

| Attribute | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier. |
| `sessionId` | UUID | Reference to the parent ChatSession. |
| `questionText` | string | The original question text submitted by the user. |
| `questionEmbedding` | float[] \| null | The vector embedding of the question. Null until embedding completes. |
| `status` | enum | One of: `pending`, `retrieving`, `generating`, `completed`, `failed`. |
| `failureReason` | string \| null | Human-readable failure description. Null unless status is `failed`. |
| `createdAt` | datetime | Timestamp when the query was submitted. |
| `completedAt` | datetime \| null | Timestamp when the answer was fully generated (or query failed). |

**Invariants**:
- `questionText` MUST be non-empty and ≤ 1000 characters.
- `failureReason` MUST be non-null when `status` is `failed` and null otherwise.
- `status` MUST transition only in valid directions: `pending → retrieving → generating → completed` or any active state → `failed`.
- `sessionId` MUST reference an existing ChatSession.

### RetrievedContext

Represents a document chunk returned by similarity search as context for answer generation.

| Attribute | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier. |
| `queryId` | UUID | Reference to the parent UserQuery. |
| `documentId` | UUID | Reference to the source Document. |
| `documentFilename` | string | Filename of the source document (denormalized for display). |
| `chunkText` | string | The full text of the retrieved chunk. |
| `chunkIndex` | integer | Position of this chunk within the source document. |
| `relevanceScore` | float | Similarity score from vector search (0.0 to 1.0, higher is more relevant). |
| `rank` | integer | Position in the result set (1 = most relevant). |
| `tokenCount` | integer | Number of tokens in the chunk text. |

**Invariants**:
- `relevanceScore` MUST be between 0.0 and 1.0 inclusive.
- `rank` MUST be ≥ 1.
- `chunkText` MUST be non-empty.
- `queryId` MUST reference an existing UserQuery.
- `documentId` MUST reference an existing Document.

### AIResponse

Represents the generated answer produced by the LLM from retrieved context.

| Attribute | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier. |
| `queryId` | UUID | Reference to the parent UserQuery. |
| `answerText` | string | The full generated answer text. |
| `modelId` | string | Identifier of the LLM model used (e.g., `gpt-4`, `claude-3`). |
| `promptTokenCount` | integer | Number of tokens in the prompt sent to the LLM. |
| `completionTokenCount` | integer | Number of tokens in the generated response. |
| `latencyMs` | integer | Time in milliseconds from prompt submission to last token received. |
| `createdAt` | datetime | Timestamp when the response was generated. |

**Invariants**:
- `answerText` MUST be non-empty.
- `queryId` MUST reference an existing UserQuery (one-to-one).
- `promptTokenCount` MUST be ≥ 0.
- `completionTokenCount` MUST be ≥ 0.
- `latencyMs` MUST be ≥ 0.

---

## API Contract

### POST /api/sessions — Create Chat Session

**Request**: Empty body (session created with defaults).

**Response (201 Created)**:
```json
{
  "id": "uuid",
  "title": null,
  "messageCount": 0,
  "createdAt": "2026-03-14T12:00:00Z",
  "updatedAt": "2026-03-14T12:00:00Z"
}
```

---

### GET /api/sessions — List Chat Sessions

**Response (200 OK)**:
```json
{
  "sessions": [
    {
      "id": "uuid",
      "title": "How does the authentication module work?",
      "messageCount": 4,
      "createdAt": "2026-03-14T12:00:00Z",
      "updatedAt": "2026-03-14T12:05:00Z"
    }
  ],
  "total": 1
}
```

---

### GET /api/sessions/:id — Get Chat Session with Messages

**Response (200 OK)**:
```json
{
  "id": "uuid",
  "title": "How does the authentication module work?",
  "messageCount": 2,
  "createdAt": "2026-03-14T12:00:00Z",
  "updatedAt": "2026-03-14T12:01:00Z",
  "messages": [
    {
      "type": "query",
      "id": "uuid",
      "questionText": "How does the authentication module work?",
      "status": "completed",
      "createdAt": "2026-03-14T12:00:05Z"
    },
    {
      "type": "response",
      "id": "uuid",
      "queryId": "uuid",
      "answerText": "The authentication module uses JWT tokens...",
      "sources": [
        {
          "documentFilename": "architecture.pdf",
          "chunkExcerpt": "The authentication layer implements...",
          "relevanceScore": 0.92,
          "rank": 1
        }
      ],
      "modelId": "gpt-4",
      "createdAt": "2026-03-14T12:00:08Z"
    }
  ]
}
```

**Error Responses**:

| Status | Condition | Body |
|---|---|---|
| 404 | Session not found | `{ "error": "SESSION_NOT_FOUND", "message": "Chat session with the given ID does not exist." }` |

---

### DELETE /api/sessions/:id — Delete Chat Session

**Response (204 No Content)**: Empty body on success.

**Error Responses**:

| Status | Condition | Body |
|---|---|---|
| 404 | Session not found | `{ "error": "SESSION_NOT_FOUND", "message": "Chat session with the given ID does not exist." }` |

---

### POST /api/sessions/:id/query — Submit Question

**Request**:
```json
{
  "question": "How does the authentication module work?"
}
```

**Response (200 OK, SSE stream)**:

The response uses `Content-Type: text/event-stream`. Events are sent in the following order:

```
event: query_created
data: {"queryId": "uuid", "status": "pending"}

event: retrieval_complete
data: {"sources": [{"documentFilename": "arch.pdf", "chunkExcerpt": "The auth...", "relevanceScore": 0.92, "rank": 1}]}

event: token
data: {"token": "The"}

event: token
data: {"token": " authentication"}

event: token
data: {"token": " module"}

...

event: complete
data: {"queryId": "uuid", "answerText": "The authentication module...", "modelId": "gpt-4", "promptTokenCount": 1200, "completionTokenCount": 350, "latencyMs": 2800}
```

**Error Responses**:

| Status | Condition | Body |
|---|---|---|
| 400 | Empty question | `{ "error": "QUESTION_REQUIRED", "message": "Please enter a question." }` |
| 400 | Question exceeds 1000 chars | `{ "error": "QUESTION_TOO_LONG", "message": "Question must not exceed 1000 characters." }` |
| 404 | Session not found | `{ "error": "SESSION_NOT_FOUND", "message": "Chat session with the given ID does not exist." }` |
| 422 | No documents indexed | `{ "error": "NO_DOCUMENTS_INDEXED", "message": "No documents have been indexed yet. Please upload documents before asking questions." }` |

**SSE Error Event** (when pipeline fails mid-stream):
```
event: error
data: {"queryId": "uuid", "error": "LLM_UNAVAILABLE", "message": "Unable to generate an answer at this time. Please try again later."}
```

---

## Test Scenarios

All test scenarios below are organized by the constitution's multi-layer testing strategy (Principle III). Tests MUST be written before implementation (Principle II).

### Unit Tests

These tests validate deterministic logic in isolation. All external services are mocked.

**Question Validation**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-101 | Accept valid question | "How does auth work?" | Validation passes |
| UT-102 | Reject empty question | "" | Validation fails: `QUESTION_REQUIRED` |
| UT-103 | Reject whitespace-only question | "   " | Validation fails: `QUESTION_REQUIRED` |
| UT-104 | Reject question exceeding 1000 chars | 1001-char string | Validation fails: `QUESTION_TOO_LONG` |
| UT-105 | Accept question at exactly 1000 chars | 1000-char string | Validation passes |

**Prompt Construction**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-110 | Build prompt with context and question | Question + 3 context chunks | Prompt contains system instruction, all 3 chunks with source metadata, and the question |
| UT-111 | Build prompt with empty context | Question + 0 chunks | Prompt contains system instruction, a "no context available" note, and the question |
| UT-112 | Truncate context to token budget | Question + chunks totaling 6000 tokens, budget=4000 | Only highest-ranked chunks fitting within budget are included |
| UT-113 | Preserve chunk rank order in prompt | 5 chunks with different scores | Chunks appear in rank order (highest relevance first) |

**UserQuery Status Transitions**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-120 | Valid transition: pending → retrieving | Query in `pending` | Status updates to `retrieving` |
| UT-121 | Valid transition: retrieving → generating | Query in `retrieving` | Status updates to `generating` |
| UT-122 | Valid transition: generating → completed | Query in `generating` | Status updates to `completed`, `completedAt` set |
| UT-123 | Valid transition: any active → failed | Query in `retrieving` | Status updates to `failed`, `failureReason` set |
| UT-124 | Invalid transition: completed → generating | Query in `completed` | Transition rejected with error |
| UT-125 | Failed status requires reason | Transition to `failed` without reason | Transition rejected with error |

**ChatSession Entity Invariants**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-130 | Valid construction | All valid fields | Entity created successfully |
| UT-131 | messageCount must be ≥ 0 | messageCount = -1 | Validation error |
| UT-132 | Title auto-generation from question | "How does the authentication module handle token refresh in the distributed system?" | Title: "How does the authentication module handle token refresh in the..." |

**RetrievedContext Entity Invariants**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-140 | relevanceScore must be 0.0–1.0 | score = 1.5 | Validation error |
| UT-141 | relevanceScore must be 0.0–1.0 | score = -0.1 | Validation error |
| UT-142 | rank must be ≥ 1 | rank = 0 | Validation error |
| UT-143 | chunkText must be non-empty | chunkText = "" | Validation error |
| UT-144 | Valid construction | All valid fields | Entity created successfully |

**AIResponse Entity Invariants**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-150 | answerText must be non-empty | answerText = "" | Validation error |
| UT-151 | promptTokenCount must be ≥ 0 | count = -1 | Validation error |
| UT-152 | completionTokenCount must be ≥ 0 | count = -1 | Validation error |
| UT-153 | latencyMs must be ≥ 0 | latency = -100 | Validation error |
| UT-154 | Valid construction | All valid fields | Entity created successfully |

**RAG Pipeline Orchestration**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-160 | Successful pipeline calls services in correct order | Valid question + mocked services | embed → search → construct prompt → generate answer (in order) |
| UT-161 | Pipeline creates RetrievedContext entities | 3 search results returned | 3 RetrievedContext entities created with correct scores and ranks |
| UT-162 | Pipeline creates AIResponse entity | LLM returns answer text | AIResponse created with answer, model ID, token counts, latency |
| UT-163 | Pipeline transitions query through statuses | Full pipeline run | Status: pending → retrieving → generating → completed |
| UT-164 | Pipeline handles empty search results | VectorSearch returns [] | LLM called with no-context prompt; response still generated |
| UT-165 | Pipeline truncates context to token budget | Retrieved chunks exceed budget | Only top-ranked chunks within budget are included in prompt |

**RAG Pipeline Failure Handling**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-170 | Embedding failure sets query to failed | EmbeddingService throws | Query status = `failed`, reason = "Embedding service unavailable." |
| UT-171 | Search failure sets query to failed | VectorSearchService throws | Query status = `failed`, reason = "Search service unavailable." |
| UT-172 | LLM failure sets query to failed | LLMService throws | Query status = `failed`, reason = "LLM service unavailable." |
| UT-173 | LLM empty response sets query to failed | LLMService returns "" | Query status = `failed`, reason = "LLM returned an empty response." |
| UT-174 | Pipeline emits structured logs on failure | Any service throws | Structured log with error details, stage, and timing |

---

### Integration Tests

These tests validate component interaction with real internal wiring. External services (`LLMService`, `EmbeddingService`, `VectorSearchService`) are mocked.

| ID | Scenario | Setup | Assertion |
|---|---|---|---|
| IT-101 | Create session returns 201 | POST `/api/sessions` | Response 201, session entity persisted with null title |
| IT-102 | List sessions returns all sessions | Create 2 sessions | Response 200, body contains 2 sessions |
| IT-103 | Get session returns full message history | Create session + submit query | Response 200, body contains session with messages array |
| IT-104 | Get session returns 404 for unknown ID | GET `/api/sessions/nonexistent-uuid` | Response 404, error body matches `SESSION_NOT_FOUND` |
| IT-105 | Delete session cascades to queries and responses | Create session + submit query, then DELETE | Response 204, session gone, queries gone, responses gone |
| IT-106 | Delete session returns 404 for unknown ID | DELETE `/api/sessions/nonexistent-uuid` | Response 404 |
| IT-107 | Submit question returns SSE stream with answer | POST `/api/sessions/:id/query` with valid question | SSE events: query_created, retrieval_complete, token(s), complete |
| IT-108 | Submit empty question returns 400 | POST with `{"question": ""}` | Response 400, error body matches `QUESTION_REQUIRED` |
| IT-109 | Submit oversized question returns 400 | POST with 1001-char question | Response 400, error body matches `QUESTION_TOO_LONG` |
| IT-110 | Submit question with no indexed documents returns 422 | Empty document repository | Response 422, error body matches `NO_DOCUMENTS_INDEXED` |
| IT-111 | Submit question to nonexistent session returns 404 | POST to unknown session ID | Response 404, error body matches `SESSION_NOT_FOUND` |
| IT-112 | Full RAG pipeline produces completed query with sources | Mock services return deterministic data | Query entity in `completed` state, RetrievedContext entities created, AIResponse created |
| IT-113 | LLM failure sends SSE error event | Mock LLMService to throw | SSE stream contains error event with `LLM_UNAVAILABLE` |
| IT-114 | Session title auto-set from first question | Submit first question to new session | Session title equals first 80 chars of question |
| IT-115 | Pipeline emits structured logs at each stage | Process a question end-to-end | Structured log entries exist for: embed, retrieve, prompt, generate — each with timing |

---

### End-to-End UI Tests (Playwright)

These tests validate critical user flows in a real browser.

| ID | Scenario | Steps | Assertion |
|---|---|---|---|
| E2E-101 | Ask a question and receive a streamed answer | 1. Ensure a document is indexed. 2. Navigate to chat. 3. Type question. 4. Submit. | Answer appears progressively in the chat. Source references are displayed below the answer. |
| E2E-102 | View source attributions | 1. Ask a question. 2. Wait for answer. 3. Inspect sources section. | Sources listed with filename, excerpt, and relevance score. Clicking a source expands full chunk text. |
| E2E-103 | Create a new chat session | 1. Navigate to chat. 2. Ask a question. 3. Click "New Chat". | New empty session displayed. Previous session still accessible in session list. |
| E2E-104 | View chat history in session | 1. Ask 2 questions in same session. | Both Q&A pairs displayed in chronological order. |
| E2E-105 | Empty knowledge base shows helpful message | 1. Delete all documents. 2. Navigate to chat. 3. Submit a question. | Error message: "No documents have been indexed yet." |
| E2E-106 | Empty chat state | 1. Navigate to chat with no messages. | Empty state message with prompt to ask a question. Input field and send button visible. |
| E2E-107 | Question validation in UI | 1. Try to submit empty question. 2. Try to submit 1001-char question. | Appropriate error messages shown. No request sent for empty question. |
| E2E-108 | Pipeline failure shows error in chat | 1. Mock LLM to fail. 2. Submit question. | Error message displayed in chat bubble: "Unable to generate an answer." |
| E2E-109 | Loading state during answer generation | 1. Submit question. 2. Observe UI while waiting. | Loading indicator visible. Disappears when first token arrives. |
| E2E-110 | Delete a chat session | 1. Create session. 2. Ask a question. 3. Delete session from list. | Session removed from list. |

---

## Success Criteria

### Measurable Outcomes

- **SC-101**: A user can ask a question about an indexed document and receive a streamed answer within 5 seconds (first token).
- **SC-102**: All 8 quality gates (Specification, Test, Coverage, Architecture, SOLID, DRY, UI Test, Commit) pass.
- **SC-103**: 100% line coverage across all code introduced by this feature.
- **SC-104**: All 10 Playwright E2E tests pass.
- **SC-105**: All AI service interactions (`LLMService`, `EmbeddingService`, `VectorSearchService`) are behind interfaces with no direct API calls.
- **SC-106**: Structured logs emitted for every pipeline stage with timing data.
- **SC-107**: Source attributions are included in every successful answer response.

---

## Constitution Compliance Checklist

| Principle | How This Spec Complies |
|---|---|
| I. Specification-Driven | This document exists before implementation. |
| II. Test-First (TDD) | Test scenarios defined above. Tests MUST be written and fail before implementation. |
| III. Multi-Layer Testing | Unit, integration, and E2E Playwright tests specified. |
| IV. 100% Coverage | SC-103 mandates 100% line coverage. |
| V. Deterministic AI Testing | LLM, embedding, and vector services are mocked; no tests depend on real AI output. Structural and schema-based assertions replace verbatim text matching. |
| VI. Modular Architecture | Domain entities defined separately; RAG pipeline as application service; API layer separate. |
| VII. SOLID | Services injected via interfaces; single-responsibility entities and services. |
| VIII. KISS | Straightforward pipeline: embed → retrieve → prompt → generate. No message bus, no complex orchestration framework. |
| IX. DRY | Shared concerns: question validation, error response formatting, SSE event construction, prompt template assembly. |
| X. AI Integration Boundaries | `LLMService`, `EmbeddingService`, `VectorSearchService` defined as interfaces. New `LLMServiceInterface` to be created. |
| XI. Observability | FR-117 mandates structured logging at every pipeline stage. IT-115 tests it. |
| XII. External Dependency Isolation | All external services behind interfaces; tests use mocks. |
| XIII. Frequent Small Commits | Implementation will follow atomic commit discipline. |
