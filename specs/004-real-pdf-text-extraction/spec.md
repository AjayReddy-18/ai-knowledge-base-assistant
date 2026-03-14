# Feature Specification: Real PDF Text Extraction

**Feature Branch**: `004-real-pdf-extraction`  
**Created**: 2026-03-14  
**Status**: Draft  
**Input**: Replace StubDocumentProcessingService with a real PDF text extraction implementation so the RAG pipeline indexes actual document content.

## User Scenarios & Testing *(mandatory)*

### User Story 1 — Extract and Index Real PDF Content (Priority: P1)

A user uploads a PDF document through the existing upload interface. Instead of the system generating fake placeholder text, the system extracts the actual text content from every page of the PDF and feeds it into the existing chunking and embedding pipeline. When the user later asks a question, the AI responses reference the real content from the uploaded document.

**Why this priority**: This is the core purpose of the feature. Without real text extraction, the entire RAG pipeline operates on meaningless stub data, making the product unusable for its intended purpose.

**Independent Test**: Upload a multi-page PDF with known text content. After ingestion completes, verify that the stored chunks contain actual text from the document rather than "word0 word1 word2" patterns.

**Acceptance Scenarios**:

1. **Given** a user has a valid single-page PDF with readable text, **When** they upload the file, **Then** the system extracts the text, chunks it, generates embeddings, and transitions the document to "ready" status.
2. **Given** a user has a valid multi-page PDF (e.g., 10 pages), **When** they upload the file, **Then** the system extracts text from all pages in reading order, combines them, chunks the combined text, and transitions the document to "ready" status.
3. **Given** a user uploads a PDF, **When** ingestion completes and the user asks a question about its contents, **Then** the RAG pipeline retrieves chunks containing the real document text — not placeholder text.

---

### User Story 2 — Graceful Handling of Unreadable PDFs (Priority: P2)

A user uploads a PDF that contains no extractable text (e.g., a scanned image-only PDF without OCR, or a completely blank document). The system detects that no text could be extracted and marks the document as "failed" with a clear reason, so the user understands why the document was not indexed.

**Why this priority**: Graceful error handling prevents silent failures and avoids indexing empty content that would degrade search quality.

**Independent Test**: Upload a PDF with no extractable text. Verify the document status transitions to "failed" and a meaningful failure reason is stored.

**Acceptance Scenarios**:

1. **Given** a PDF that contains only images and no embedded text, **When** the user uploads it, **Then** the document transitions to "failed" with the reason "No extractable text found in document."
2. **Given** a completely blank PDF (pages exist but contain no text), **When** the user uploads it, **Then** the document transitions to "failed" with the reason "No extractable text found in document."

---

### User Story 3 — Handling Corrupted or Malformed PDFs (Priority: P2)

A user uploads a file that has a `.pdf` extension and correct MIME type but is actually corrupted or malformed (e.g., truncated, invalid internal structure). The system detects the parsing failure and marks the document as "failed" rather than crashing or hanging.

**Why this priority**: Robustness against bad input is essential for a production service that accepts user-uploaded files.

**Independent Test**: Upload a corrupted file with a `.pdf` extension. Verify the document transitions to "failed" with an appropriate error reason.

**Acceptance Scenarios**:

1. **Given** a corrupted PDF file that cannot be parsed, **When** the user uploads it, **Then** the document transitions to "failed" with the reason "Unable to extract text from document."
2. **Given** a truncated PDF file (incomplete bytes), **When** the user uploads it, **Then** the document transitions to "failed" with the reason "Unable to extract text from document."

---

### User Story 4 — Unicode and Special Character Support (Priority: P3)

A user uploads a PDF containing text in non-ASCII scripts (e.g., Chinese, Arabic, Cyrillic) or documents with special characters, ligatures, and mathematical symbols. The extracted text preserves the original characters accurately so that the indexed content remains faithful to the source document.

**Why this priority**: International content support is important for broad usability but is lower priority than core extraction and error handling.

**Independent Test**: Upload a PDF with known Unicode content. Verify the extracted chunks contain the correct characters.

**Acceptance Scenarios**:

1. **Given** a PDF containing Chinese, Arabic, or Cyrillic text, **When** the user uploads it, **Then** the extracted text preserves the original characters without corruption or replacement.

---

### Edge Cases

- What happens when a PDF has pages with mixed content (some pages with text, some image-only)? The system extracts text from pages that have it and ignores image-only pages. If no page yields any text, the document is marked as failed.
- What happens when extracted text is only whitespace? The existing ingestion pipeline already handles empty/whitespace-only text by marking the document as failed with "No extractable text found in document."
- What happens when a PDF is password-protected? The system cannot extract text from encrypted PDFs. The document is marked as failed with "Unable to extract text from document."
- What happens with extremely large PDFs (within the 20 MB limit)? Processing completes within a reasonable time. The existing 20 MB upload limit constrains the maximum document size.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: The system MUST extract text content from all pages of a valid PDF file during the ingestion pipeline.
- **FR-002**: The system MUST combine extracted text from multiple pages into a single string, preserving the natural page order.
- **FR-003**: The system MUST pass the extracted text through the existing TextChunker for segmentation into chunks.
- **FR-004**: The system MUST return a dictionary containing both the extracted `text` and the `page_count` from the `parse()` method, matching the existing `DocumentProcessingServiceInterface` contract.
- **FR-005**: The system MUST mark the document as "failed" when no extractable text is found in any page of the PDF.
- **FR-006**: The system MUST mark the document as "failed" when the PDF is corrupted, malformed, or cannot be parsed.
- **FR-007**: The system MUST preserve Unicode characters, special characters, and non-ASCII text during extraction.
- **FR-008**: The system MUST continue to respect the existing 20 MB file size limit enforced by the upload validator.
- **FR-009**: The system MUST preserve the original filename in document metadata (no changes to existing upload behavior).
- **FR-010**: The system MUST handle password-protected PDFs by treating them as parse failures, marking the document as "failed."

### Key Entities

- **PDFDocumentProcessingService**: A new service that implements `DocumentProcessingServiceInterface`. Accepts raw PDF bytes, extracts text from all pages, and returns the combined text and page count. Replaces `StubDocumentProcessingService` as the default document processor when available.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: When a user uploads a valid multi-page PDF, 100% of pages with embedded text have their content extracted and available in the indexed chunks.
- **SC-002**: When a user uploads a PDF with no extractable text, the document is marked as "failed" within the normal ingestion cycle — no silent failures or empty indexes.
- **SC-003**: When a user uploads a corrupted PDF, the system marks it as failed without crashing, hanging, or producing unhandled exceptions visible to the user.
- **SC-004**: After uploading a valid PDF, a user asking a question about the document's content receives an AI response that references the actual document text, not placeholder text.
- **SC-005**: PDF text extraction for a typical document (under 5 MB) completes within the ingestion pipeline without noticeably delaying the upload response.

## Assumptions

- OCR is out of scope. The system extracts only embedded (selectable) text from PDFs. Scanned image-only documents will fail gracefully.
- The `pypdf` Python library is used for extraction. It is a pure-Python library with no system-level dependencies.
- Page separator handling: pages are joined with a single newline character between them. No special page-break markers are inserted.
- The existing upload validator, file size limits, and content-type checks remain unchanged.
- The `StubDocumentProcessingService` remains available for test environments and local development without PDF dependencies.
