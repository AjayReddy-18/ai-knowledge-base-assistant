# Technical Debt — Deferred Non-Functional Requirements

The system currently relies on **stub implementations** for all AI services
(embedding, vector search, and LLM). These stubs return deterministic,
hard-coded responses that are suitable for validating functional correctness
and integration wiring, but they cannot exercise real-world performance,
concurrency, or accessibility characteristics.

The non-functional requirements listed below are **deferred** until real AI
providers are integrated in a future phase.

---

## Deferred Items

### NFR-101 — Upload Acknowledgment Latency

| Field | Value |
|---|---|
| **Requirement** | Question submission MUST return an initial acknowledgment (query ID + status) within 1 second. |
| **Reason for deferral** | Stub services respond instantly. Latency budgets are only meaningful when real embedding and vector indexing services introduce network and compute overhead. |
| **Suggested phase** | Real AI provider integration (production services phase). |

### NFR-102 — First Token Latency

| Field | Value |
|---|---|
| **Requirement** | First token of the streamed response MUST arrive within 5 seconds of question submission for a typical query. |
| **Reason for deferral** | The stub LLM emits tokens synchronously with zero delay. Measuring first-token latency requires a real LLM endpoint with actual inference time. |
| **Suggested phase** | Real AI provider integration (production services phase). |

### NFR-103 — Full Answer Latency

| Field | Value |
|---|---|
| **Requirement** | Full answer generation MUST complete within 30 seconds. |
| **Reason for deferral** | Stub token generation completes in milliseconds. End-to-end timing is only testable with a real LLM service and real vector retrieval. |
| **Suggested phase** | Real AI provider integration (production services phase). |

### NFR-104 — Concurrent Request Handling

| Field | Value |
|---|---|
| **Requirement** | The system MUST handle at least 3 concurrent question submissions without degradation. |
| **Reason for deferral** | Stubs are stateless and lock-free, so concurrency testing against them does not reveal real contention or rate-limit behavior from external providers. |
| **Suggested phase** | Load testing phase, after real AI providers are integrated. |

### NFR-108 — WCAG 2.1 AA Accessibility Compliance

| Field | Value |
|---|---|
| **Requirement** | The chat UI MUST be accessible (WCAG 2.1 AA) — keyboard-navigable, screen-reader compatible, with proper ARIA roles for the chat message list. |
| **Reason for deferral** | Basic semantic HTML is in place, but a full accessibility audit (automated and manual) has not been performed. ARIA roles, focus management, and screen-reader testing are deferred. |
| **Suggested phase** | UI polish and accessibility audit phase. |
