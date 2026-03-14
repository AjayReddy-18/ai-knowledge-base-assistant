# Feature Specification: Document Upload and Indexing

**Feature Branch**: `001-document-upload-indexing`
**Created**: 2026-03-14
**Status**: Draft
**Constitution**: v1.0.0

---

## Overview

Users upload documents (initially PDF) through the UI. The system validates, stores, parses, chunks, and generates vector embeddings for each document. Embeddings are persisted in a vector index (KnowledgeIndex) so that the AI assistant can later retrieve relevant context when answering questions.

This is the foundational feature of the RAG pipeline. Without document upload and indexing, no knowledge base exists and no queries can be answered.

### Scope

**In scope:**

- Single-document PDF upload via the UI
- Server-side document validation (type, size)
- Document text extraction (parsing)
- Text chunking into segments suitable for embedding
- Embedding generation via `EmbeddingService`
- Embedding storage in a vector index via `VectorSearchService`
- Upload progress and indexing status feedback in the UI
- Document listing with status
- Document deletion (cascade to embeddings)

**Out of scope:**

- Batch/multi-file upload (future feature)
- Non-PDF formats (future feature)
- Chat and question-answering (separate feature)
- User authentication and authorization (separate feature)
- Knowledge index management beyond single-index CRUD

---

## User Scenarios & Testing

### User Story 1 — Upload a PDF Document (Priority: P1)

A user selects a PDF file from their local machine and uploads it through the UI. The system accepts the file, validates it, and begins processing. Once processing completes, the document content is indexed and available for future queries.

**Why this priority**: This is the core action of the entire feature. Without upload, nothing else functions. It is the minimum viable product.

**Independent Test**: Upload a valid PDF, verify the system stores the document, generates embeddings, and the document appears in a "ready" state.

**Acceptance Scenarios**:

1. **Given** the user is on the upload page, **When** they select a valid PDF file (≤20 MB) and submit, **Then** the system accepts the file, returns a document ID, and begins processing.
2. **Given** the system has accepted a PDF, **When** processing completes successfully, **Then** the document status transitions to `ready`, embeddings exist in the vector index, and the document appears in the document list.
3. **Given** the system has accepted a PDF, **When** text extraction yields at least one chunk, **Then** each chunk has a corresponding embedding stored in the knowledge index.

---

### User Story 2 — View Upload and Indexing Status (Priority: P2)

A user uploads a document and wants to know whether it is still processing or ready. The UI displays the current status of the document through its lifecycle: `uploading → processing → ready` (or `failed`).

**Why this priority**: Without status feedback, users cannot tell if their upload succeeded. This is essential UX for any asynchronous operation.

**Independent Test**: Upload a document, observe status transitions in the UI from `uploading` through `processing` to `ready`.

**Acceptance Scenarios**:

1. **Given** a document has been submitted for upload, **When** the UI polls or receives a status update, **Then** the current status (`uploading`, `processing`, `ready`, or `failed`) is displayed.
2. **Given** a document is in `processing` state, **When** embedding generation completes, **Then** the status changes to `ready` without requiring a page refresh.
3. **Given** a document processing fails, **When** the UI receives the `failed` status, **Then** an error message is displayed describing the failure reason.

---

### User Story 3 — View Uploaded Documents (Priority: P3)

A user wants to see all documents they have uploaded, along with each document's metadata and current status.

**Why this priority**: Users need to manage their knowledge base. Listing documents is the prerequisite for any management action (view details, delete).

**Independent Test**: Upload two documents, navigate to the document list, verify both appear with correct filenames, sizes, and statuses.

**Acceptance Scenarios**:

1. **Given** one or more documents have been uploaded, **When** the user navigates to the documents page, **Then** a list of all documents is displayed showing: filename, file size, page count, status, and upload date.
2. **Given** no documents have been uploaded, **When** the user navigates to the documents page, **Then** an empty state message is displayed with a prompt to upload.
3. **Given** a document is in `processing` state, **When** it appears in the list, **Then** a progress indicator is shown alongside its entry.

---

### User Story 4 — Delete a Document (Priority: P4)

A user wants to remove a document they previously uploaded. Deleting a document removes it and all its associated embeddings from the knowledge index.

**Why this priority**: Users must be able to manage their knowledge base by removing outdated or incorrect documents. Lower priority because upload and listing must exist first.

**Independent Test**: Upload a document, wait for `ready` status, delete it, verify document and embeddings are removed.

**Acceptance Scenarios**:

1. **Given** a document exists in `ready` state, **When** the user requests deletion, **Then** the document, its chunks, and all associated embeddings are removed from the system.
2. **Given** a document exists in `processing` state, **When** the user requests deletion, **Then** the processing is cancelled and all partial data is cleaned up.
3. **Given** deletion succeeds, **When** the user views the document list, **Then** the deleted document no longer appears.
4. **Given** the user clicks delete, **When** a confirmation dialog appears and the user confirms, **Then** deletion proceeds. If the user cancels the dialog, no deletion occurs.

---

### User Story 5 — Handle Upload Errors Gracefully (Priority: P5)

When a user attempts to upload an invalid file (wrong type, too large, corrupted), the system rejects it with a clear error message. When server-side processing fails, the document is marked `failed` with a reason.

**Why this priority**: Error handling ensures robustness. It is required for production readiness but is not the happy-path MVP.

**Independent Test**: Attempt to upload a .txt file, a 25 MB PDF, and a corrupted PDF. Verify each produces a specific, user-readable error message.

**Acceptance Scenarios**:

1. **Given** the user selects a non-PDF file, **When** they attempt to upload, **Then** the system rejects the file before upload with the message: "Only PDF files are accepted."
2. **Given** the user selects a PDF exceeding 20 MB, **When** they attempt to upload, **Then** the system rejects the file with the message: "File size must not exceed 20 MB."
3. **Given** the user uploads a valid PDF, **When** text extraction fails (corrupted file), **Then** the document status is set to `failed` with reason: "Unable to extract text from document."
4. **Given** the user uploads a valid PDF, **When** embedding generation fails (service error), **Then** the document status is set to `failed` with reason: "Embedding generation failed. Please retry."

---

## Edge Cases

- **Empty PDF**: A valid PDF with zero extractable text (e.g., scanned image without OCR). System MUST set status to `failed` with reason: "No extractable text found in document."
- **Single-character document**: A PDF with minimal content (one word). System MUST process it and produce at least one chunk and one embedding.
- **Exact size boundary**: A PDF file that is exactly 20 MB. System MUST accept it (≤20 MB, not <20 MB).
- **Duplicate filename**: Uploading a file with the same name as an existing document. System MUST accept it as a separate document (documents are identified by ID, not filename).
- **Very large page count**: A PDF with 500+ pages. System MUST process it, but chunking MUST handle memory efficiently (streaming/batching, not loading all pages into memory simultaneously).
- **Special characters in filename**: Filenames with unicode, spaces, or special characters. System MUST preserve the original filename in metadata without sanitization errors.
- **Concurrent uploads**: Two documents uploaded simultaneously. System MUST process both independently without interference.
- **Network interruption during upload**: Connection drops mid-upload. System MUST NOT leave partial/orphaned records. Upload MUST be atomic at the storage layer.

---

## Failure Scenarios

| ID | Trigger | Expected Behavior |
|---|---|---|
| **FS-001** | `EmbeddingService` unavailable | Document status set to `failed`. Reason: "Embedding service unavailable." Structured log emitted with error details and timing. |
| **FS-002** | `VectorSearchService` write failure | Document status set to `failed`. Reason: "Failed to store embeddings." Partial embeddings cleaned up. |
| **FS-003** | PDF parsing library throws exception | Document status set to `failed`. Reason: "Unable to extract text from document." Exception logged with stack trace. |
| **FS-004** | Storage write failure (disk/S3) | Upload rejected with HTTP 500. No document record created. Error logged. |
| **FS-005** | Request payload exceeds server limit | Upload rejected with HTTP 413. User-facing message: "File size must not exceed 20 MB." |
| **FS-006** | Processing timeout (>5 minutes) | Document status set to `failed`. Reason: "Processing timed out." Partial data cleaned up. |
| **FS-007** | Embedding dimension mismatch | Document status set to `failed`. Reason: "Embedding generation failed." Logged with expected vs actual dimensions. |

---

## Requirements

### Functional Requirements

- **FR-001**: System MUST accept PDF file uploads via a multipart HTTP endpoint.
- **FR-002**: System MUST validate file type is PDF (by MIME type and file extension) before processing.
- **FR-003**: System MUST reject files exceeding 20 MB with an appropriate error message.
- **FR-004**: System MUST extract text content from uploaded PDF documents via `DocumentProcessingService`.
- **FR-005**: System MUST split extracted text into chunks of configurable size (default: 512 tokens with 50-token overlap).
- **FR-006**: System MUST generate vector embeddings for each chunk via `EmbeddingService`.
- **FR-007**: System MUST store embeddings in the vector index via `VectorSearchService`.
- **FR-008**: System MUST track document processing status through its lifecycle: `uploading → processing → ready | failed`.
- **FR-009**: System MUST persist the raw uploaded file in storage for reference.
- **FR-010**: System MUST create a `Document` entity with metadata (filename, size, page count, status, timestamps).
- **FR-011**: System MUST create `Embedding` entities linked to their source `Document` and chunk.
- **FR-012**: System MUST associate all embeddings with a `KnowledgeIndex`.
- **FR-013**: System MUST provide an API endpoint to list all documents with metadata and status.
- **FR-014**: System MUST provide an API endpoint to retrieve a single document's details and status.
- **FR-015**: System MUST provide an API endpoint to delete a document and cascade-delete all associated embeddings.
- **FR-016**: System MUST return structured error responses with machine-readable error codes and human-readable messages.
- **FR-017**: System MUST emit structured logs at each pipeline stage (upload, parse, chunk, embed, index) with timing information.
- **FR-018**: System MUST clean up partial data (chunks, embeddings) when processing fails at any stage.

### Non-Functional Requirements

- **NFR-001**: Upload endpoint MUST respond with acknowledgment (document ID + status) within 2 seconds of receiving the file.
- **NFR-002**: End-to-end processing (upload to `ready`) MUST complete within 60 seconds for a 10-page PDF.
- **NFR-003**: Processing MUST timeout after 5 minutes for any single document.
- **NFR-004**: The system MUST handle at least 5 concurrent uploads without degradation.
- **NFR-005**: All AI service calls (`EmbeddingService`, `VectorSearchService`, `DocumentProcessingService`) MUST be behind interfaces per Constitution Principle X.
- **NFR-006**: All pipeline stages MUST emit structured logs per Constitution Principle XI.
- **NFR-007**: No external service may be called directly from application logic; all MUST flow through service interfaces per Constitution Principle XII.
- **NFR-008**: The upload UI MUST be accessible (WCAG 2.1 AA) — keyboard-navigable, screen-reader compatible.

---

## Domain Entities

### Document

Represents an uploaded source file and its processing state.

| Attribute | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier, generated on creation. |
| `filename` | string | Original filename as uploaded by the user. |
| `mimeType` | string | MIME type of the uploaded file (e.g., `application/pdf`). |
| `fileSize` | integer | File size in bytes. |
| `pageCount` | integer \| null | Number of pages extracted. Null until parsing completes. |
| `status` | enum | One of: `uploading`, `processing`, `ready`, `failed`. |
| `failureReason` | string \| null | Human-readable failure description. Null unless status is `failed`. |
| `chunkCount` | integer | Number of text chunks generated from this document. |
| `embeddingCount` | integer | Number of embeddings generated and stored. |
| `uploadedAt` | datetime | Timestamp when the upload was initiated. |
| `processedAt` | datetime \| null | Timestamp when processing completed (success or failure). |

**Invariants**:
- `status` MUST transition only in valid directions: `uploading → processing → ready` or `uploading → processing → failed`.
- `failureReason` MUST be non-null when `status` is `failed` and null otherwise.
- `pageCount` MUST be non-null when `status` is `ready`.
- `fileSize` MUST be > 0.

### Embedding

Represents a vector embedding of a single document chunk.

| Attribute | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier. |
| `documentId` | UUID | Reference to the parent Document. |
| `knowledgeIndexId` | UUID | Reference to the KnowledgeIndex this embedding belongs to. |
| `chunkIndex` | integer | Zero-based position of this chunk within the document. |
| `chunkText` | string | The raw text content of the chunk. |
| `tokenCount` | integer | Number of tokens in the chunk. |
| `vector` | float[] | The embedding vector. Dimension determined by the embedding model. |
| `createdAt` | datetime | Timestamp when the embedding was generated. |

**Invariants**:
- `chunkIndex` MUST be ≥ 0.
- `chunkText` MUST be non-empty.
- `vector` length MUST match the configured embedding model dimension.
- `documentId` MUST reference an existing Document.

### KnowledgeIndex

Represents a collection of embeddings forming a searchable knowledge base.

| Attribute | Type | Description |
|---|---|---|
| `id` | UUID | Unique identifier. |
| `name` | string | Human-readable name for the index. |
| `documentCount` | integer | Number of documents in this index. |
| `embeddingCount` | integer | Total number of embeddings across all documents. |
| `embeddingDimension` | integer | Vector dimension for all embeddings in this index. |
| `status` | enum | One of: `active`, `building`, `error`. |
| `createdAt` | datetime | Timestamp when the index was created. |
| `updatedAt` | datetime | Timestamp of the most recent modification. |

**Invariants**:
- All embeddings in a KnowledgeIndex MUST have the same vector dimension.
- `documentCount` MUST equal the actual count of unique documents referenced by embeddings.

---

## API Contract

### POST /api/documents — Upload Document

**Request**:
- Content-Type: `multipart/form-data`
- Body: `file` field containing the PDF binary.

**Response (201 Created)**:
```json
{
  "id": "uuid",
  "filename": "report.pdf",
  "fileSize": 1048576,
  "mimeType": "application/pdf",
  "status": "uploading",
  "uploadedAt": "2026-03-14T10:00:00Z"
}
```

**Error Responses**:

| Status | Condition | Body |
|---|---|---|
| 400 | Non-PDF file type | `{ "error": "INVALID_FILE_TYPE", "message": "Only PDF files are accepted." }` |
| 400 | No file provided | `{ "error": "FILE_REQUIRED", "message": "A file must be provided." }` |
| 413 | File exceeds 20 MB | `{ "error": "FILE_TOO_LARGE", "message": "File size must not exceed 20 MB." }` |
| 500 | Storage failure | `{ "error": "UPLOAD_FAILED", "message": "Failed to store document. Please retry." }` |

---

### GET /api/documents — List Documents

**Response (200 OK)**:
```json
{
  "documents": [
    {
      "id": "uuid",
      "filename": "report.pdf",
      "fileSize": 1048576,
      "mimeType": "application/pdf",
      "pageCount": 12,
      "status": "ready",
      "chunkCount": 45,
      "embeddingCount": 45,
      "uploadedAt": "2026-03-14T10:00:00Z",
      "processedAt": "2026-03-14T10:00:35Z"
    }
  ],
  "total": 1
}
```

---

### GET /api/documents/:id — Get Document Details

**Response (200 OK)**:
```json
{
  "id": "uuid",
  "filename": "report.pdf",
  "fileSize": 1048576,
  "mimeType": "application/pdf",
  "pageCount": 12,
  "status": "ready",
  "failureReason": null,
  "chunkCount": 45,
  "embeddingCount": 45,
  "uploadedAt": "2026-03-14T10:00:00Z",
  "processedAt": "2026-03-14T10:00:35Z"
}
```

**Error Responses**:

| Status | Condition | Body |
|---|---|---|
| 404 | Document not found | `{ "error": "DOCUMENT_NOT_FOUND", "message": "Document with the given ID does not exist." }` |

---

### DELETE /api/documents/:id — Delete Document

**Response (204 No Content)**: Empty body on success.

**Error Responses**:

| Status | Condition | Body |
|---|---|---|
| 404 | Document not found | `{ "error": "DOCUMENT_NOT_FOUND", "message": "Document with the given ID does not exist." }` |
| 500 | Deletion failure | `{ "error": "DELETE_FAILED", "message": "Failed to delete document. Please retry." }` |

---

### GET /api/documents/:id/status — Get Document Processing Status

**Response (200 OK)**:
```json
{
  "id": "uuid",
  "status": "processing",
  "failureReason": null
}
```

This lightweight endpoint supports polling for status updates without fetching full document details.

---

## Test Scenarios

All test scenarios below are organized by the constitution's multi-layer testing strategy (Principle III). Tests MUST be written before implementation (Principle II).

### Unit Tests

These tests validate deterministic logic in isolation. All external services are mocked.

**Document Validation**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-001 | Accept valid PDF by MIME type | File with `application/pdf` MIME, 5 MB | Validation passes |
| UT-002 | Reject non-PDF MIME type | File with `text/plain` MIME | Validation fails: `INVALID_FILE_TYPE` |
| UT-003 | Reject file exceeding 20 MB | PDF file, 21 MB | Validation fails: `FILE_TOO_LARGE` |
| UT-004 | Accept file at exactly 20 MB | PDF file, 20 MB | Validation passes |
| UT-005 | Reject empty file (0 bytes) | File with 0 bytes | Validation fails: `FILE_REQUIRED` |
| UT-006 | Reject missing file | No file in request | Validation fails: `FILE_REQUIRED` |

**Text Chunking**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-010 | Chunk text into segments of configured size | 2000 tokens, chunk size 512, overlap 50 | 5 chunks, each ≤512 tokens, with 50-token overlap between consecutive chunks |
| UT-011 | Single chunk for short text | 100 tokens | 1 chunk containing all text |
| UT-012 | Overlap correctness | 1024 tokens, chunk size 512, overlap 50 | Chunk 2 starts at token 462 (512 - 50) |
| UT-013 | Empty text produces no chunks | "" | 0 chunks |
| UT-014 | Chunk preserves word boundaries | Text where token 512 falls mid-word | Chunk boundary adjusted to nearest word boundary |

**Document Status Transitions**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-020 | Valid transition: uploading → processing | Document in `uploading` | Status updates to `processing` |
| UT-021 | Valid transition: processing → ready | Document in `processing` | Status updates to `ready`, `processedAt` set |
| UT-022 | Valid transition: processing → failed | Document in `processing` | Status updates to `failed`, `failureReason` set |
| UT-023 | Invalid transition: ready → processing | Document in `ready` | Transition rejected with error |
| UT-024 | Invalid transition: uploading → ready | Document in `uploading` | Transition rejected (must go through `processing`) |
| UT-025 | Failed status requires reason | Transition to `failed` without reason | Transition rejected with error |

**Document Entity Invariants**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-030 | fileSize must be > 0 | Document with fileSize=0 | Validation error |
| UT-031 | failureReason null when status not failed | Document with status=`ready`, failureReason="oops" | Validation error |
| UT-032 | failureReason required when failed | Document with status=`failed`, failureReason=null | Validation error |
| UT-033 | pageCount non-null when ready | Document with status=`ready`, pageCount=null | Validation error |

**Embedding Entity Invariants**:

| ID | Scenario | Input | Expected |
|---|---|---|---|
| UT-040 | chunkIndex must be ≥ 0 | Embedding with chunkIndex=-1 | Validation error |
| UT-041 | chunkText must be non-empty | Embedding with chunkText="" | Validation error |
| UT-042 | vector dimension must match model config | Vector with 768 dims when model expects 1536 | Validation error |

---

### Integration Tests

These tests validate component interaction with real internal wiring. External services (`EmbeddingService`, `VectorSearchService`, storage) are mocked.

| ID | Scenario | Setup | Assertion |
|---|---|---|---|
| IT-001 | Upload endpoint accepts PDF and creates Document | POST `/api/documents` with valid PDF | Response 201, document entity persisted, status is `uploading` |
| IT-002 | Upload endpoint rejects non-PDF | POST `/api/documents` with .txt file | Response 400, error body matches `INVALID_FILE_TYPE` |
| IT-003 | Upload endpoint rejects oversized file | POST `/api/documents` with 25 MB PDF | Response 413, error body matches `FILE_TOO_LARGE` |
| IT-004 | Processing pipeline: parse → chunk → embed → index | Trigger processing for an uploaded document; mock `EmbeddingService` returns fixed vectors; mock `VectorSearchService` accepts writes | Document transitions to `ready`, expected number of embeddings created, `VectorSearchService.store` called with correct vectors |
| IT-005 | Processing pipeline handles parse failure | Mock `DocumentProcessingService.parse` throws error | Document transitions to `failed`, failureReason set, no embeddings created |
| IT-006 | Processing pipeline handles embedding failure | Mock `EmbeddingService.embed` throws error | Document transitions to `failed`, partial embeddings cleaned up |
| IT-007 | Processing pipeline handles vector store failure | Mock `VectorSearchService.store` throws error | Document transitions to `failed`, reason set, partial data cleaned up |
| IT-008 | List documents endpoint returns all documents | Create 3 documents with different statuses | Response 200, body contains 3 documents with correct metadata |
| IT-009 | Get document endpoint returns single document | Create 1 document | Response 200, body matches document entity |
| IT-010 | Get document returns 404 for unknown ID | GET `/api/documents/nonexistent-uuid` | Response 404, error body matches `DOCUMENT_NOT_FOUND` |
| IT-011 | Delete document cascades to embeddings | Create document with embeddings, then DELETE | Response 204, document gone, embeddings gone, vector index cleaned |
| IT-012 | Delete returns 404 for unknown ID | DELETE `/api/documents/nonexistent-uuid` | Response 404 |
| IT-013 | Status endpoint returns current status | Create document in `processing` state | Response 200, body contains `{ status: "processing" }` |
| IT-014 | Pipeline emits structured logs at each stage | Process a document end-to-end | Structured log entries exist for: upload, parse, chunk, embed, index — each with timing |

---

### End-to-End UI Tests (Playwright)

These tests validate critical user flows in a real browser.

| ID | Scenario | Steps | Assertion |
|---|---|---|---|
| E2E-001 | Upload a PDF and see it indexed | 1. Navigate to upload page. 2. Select valid PDF. 3. Click upload. 4. Wait for status to reach `ready`. | Document appears in list with status `ready`, filename, size, and page count displayed. |
| E2E-002 | Upload progress and status feedback | 1. Upload a PDF. 2. Observe the UI. | Status indicator shows `uploading`, then `processing`, then `ready`. No page refresh required. |
| E2E-003 | View document list | 1. Upload 2 documents. 2. Navigate to document list. | Both documents visible with correct metadata. |
| E2E-004 | Delete a document | 1. Upload a document, wait for `ready`. 2. Click delete. 3. Confirm deletion dialog. | Document removed from list. |
| E2E-005 | Cancel deletion dialog | 1. Click delete on a document. 2. Click "Cancel" in dialog. | Document remains in the list. |
| E2E-006 | Reject non-PDF file | 1. Select a .txt file. 2. Attempt upload. | Error message: "Only PDF files are accepted." No upload request sent. |
| E2E-007 | Reject oversized file | 1. Select a 25 MB PDF. 2. Attempt upload. | Error message: "File size must not exceed 20 MB." |
| E2E-008 | Display failure state | 1. Upload a corrupted PDF (server fails to parse). | Document appears in list with `failed` status and a visible error reason. |
| E2E-009 | Empty state | 1. Navigate to documents page with no documents uploaded. | Empty state message displayed with upload prompt. |
| E2E-010 | Loading state | 1. Navigate to documents page while data is loading. | Skeleton/loading indicator is visible until data arrives. |

---

## Success Criteria

### Measurable Outcomes

- **SC-001**: A user can upload a 10-page PDF and see it reach `ready` status within 60 seconds.
- **SC-002**: All 8 quality gates (Specification, Test, Coverage, Architecture, SOLID, DRY, UI Test, Commit) pass.
- **SC-003**: 100% line coverage across all code introduced by this feature.
- **SC-004**: All 10 Playwright E2E tests pass.
- **SC-005**: All external service interactions (`EmbeddingService`, `VectorSearchService`, `DocumentProcessingService`) are behind interfaces with no direct API calls.
- **SC-006**: Structured logs emitted for every pipeline stage with timing data.

---

## Constitution Compliance Checklist

| Principle | How This Spec Complies |
|---|---|
| I. Specification-Driven | This document exists before implementation. |
| II. Test-First (TDD) | Test scenarios defined above. Tests MUST be written and fail before implementation. |
| III. Multi-Layer Testing | Unit, integration, and E2E Playwright tests specified. |
| IV. 100% Coverage | SC-003 mandates 100% line coverage. |
| V. Deterministic AI Testing | Embedding and vector services are mocked; no tests depend on real AI output. |
| VI. Modular Architecture | Domain entities defined separately; services behind interfaces; API layer separate. |
| VII. SOLID | Services injected via interfaces; single-responsibility entities and services. |
| VIII. KISS | No unnecessary abstractions; straightforward pipeline: parse → chunk → embed → store. |
| IX. DRY | Shared validation logic, error response formatting, and status transition logic extracted. |
| X. AI Integration Boundaries | `EmbeddingService`, `VectorSearchService`, `DocumentProcessingService` defined as interfaces. |
| XI. Observability | FR-017 mandates structured logging at every pipeline stage. IT-014 tests it. |
| XII. External Dependency Isolation | All external services behind interfaces; tests use mocks. |
| XIII. Frequent Small Commits | Implementation will follow atomic commit discipline. |
