# API Contract: Chat Sessions and Question Answering

**Feature**: 002 — Chat and Question Answering (RAG Query Pipeline)
**Base URL**: `/api`

---

## POST /api/sessions — Create Chat Session

**Request**: Empty body.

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

## GET /api/sessions — List Chat Sessions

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

## GET /api/sessions/:id — Get Chat Session with Messages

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
|--------|-----------|------|
| 404 | Session not found | `{ "error": "SESSION_NOT_FOUND", "message": "Chat session with the given ID does not exist." }` |

---

## DELETE /api/sessions/:id — Delete Chat Session

**Response (204 No Content)**: Empty body on success.

Cascade-deletes all associated UserQuery, AIResponse, and RetrievedContext entities.

**Error Responses**:

| Status | Condition | Body |
|--------|-----------|------|
| 404 | Session not found | `{ "error": "SESSION_NOT_FOUND", "message": "Chat session with the given ID does not exist." }` |

---

## POST /api/sessions/:id/query — Submit Question (SSE)

**Request**:

```json
{
  "question": "How does the authentication module work?"
}
```

**Response (200 OK, SSE stream)**: `Content-Type: text/event-stream`

Events are sent in the following order:

```text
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

**SSE Error Event** (when pipeline fails mid-stream):

```text
event: error
data: {"queryId": "uuid", "error": "LLM_UNAVAILABLE", "message": "Unable to generate an answer at this time. Please try again later."}
```

**Error Responses** (returned as standard JSON, not SSE, before the stream begins):

| Status | Condition | Body |
|--------|-----------|------|
| 400 | Empty question | `{ "error": "QUESTION_REQUIRED", "message": "Please enter a question." }` |
| 400 | Question > 1000 chars | `{ "error": "QUESTION_TOO_LONG", "message": "Question must not exceed 1000 characters." }` |
| 404 | Session not found | `{ "error": "SESSION_NOT_FOUND", "message": "Chat session with the given ID does not exist." }` |
| 422 | No documents indexed | `{ "error": "NO_DOCUMENTS_INDEXED", "message": "No documents have been indexed yet. Please upload documents before asking questions." }` |

---

## Error Response Format

All error responses follow this consistent structure:

```json
{
  "error": "ERROR_CODE",
  "message": "Human-readable description."
}
```

| Error Code | HTTP Status | Description |
|------------|-------------|-------------|
| `SESSION_NOT_FOUND` | 404 | The specified session ID does not exist. |
| `QUESTION_REQUIRED` | 400 | The question field is empty or whitespace-only. |
| `QUESTION_TOO_LONG` | 400 | The question exceeds the 1000 character limit. |
| `NO_DOCUMENTS_INDEXED` | 422 | No documents are in `ready` state for querying. |
| `LLM_UNAVAILABLE` | SSE error | LLM service failed during answer generation. |
| `EMBEDDING_UNAVAILABLE` | SSE error | Embedding service failed during question encoding. |
| `SEARCH_UNAVAILABLE` | SSE error | Vector search service failed during retrieval. |
