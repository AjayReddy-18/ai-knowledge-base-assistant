# API Contract: Documents

**Base path**: `/api/documents`

## POST /api/documents

Upload a PDF document for indexing.

**Request**: `multipart/form-data` with `file` field.

| Response | Condition |
|----------|-----------|
| `201 Created` | Valid PDF accepted. Body: `DocumentResponse`. |
| `400 Bad Request` | Non-PDF file (`INVALID_FILE_TYPE`) or missing file (`FILE_REQUIRED`). |
| `413 Payload Too Large` | File exceeds 20 MB (`FILE_TOO_LARGE`). |
| `500 Internal Server Error` | Storage failure (`UPLOAD_FAILED`). |

## GET /api/documents

List all documents.

| Response | Condition |
|----------|-----------|
| `200 OK` | Body: `DocumentListResponse` with `documents[]` and `total`. |

## GET /api/documents/{id}

Get a single document's full details.

| Response | Condition |
|----------|-----------|
| `200 OK` | Body: `DocumentResponse`. |
| `404 Not Found` | `DOCUMENT_NOT_FOUND`. |

## GET /api/documents/{id}/status

Lightweight status polling endpoint.

| Response | Condition |
|----------|-----------|
| `200 OK` | Body: `DocumentStatusResponse` with `id`, `status`, `failureReason`. |
| `404 Not Found` | `DOCUMENT_NOT_FOUND`. |

## DELETE /api/documents/{id}

Delete a document and cascade-delete all associated embeddings.

| Response | Condition |
|----------|-----------|
| `204 No Content` | Document and embeddings deleted. |
| `404 Not Found` | `DOCUMENT_NOT_FOUND`. |
| `500 Internal Server Error` | `DELETE_FAILED`. |

## Response Schemas

### DocumentResponse

```json
{
  "id": "uuid",
  "filename": "string",
  "fileSize": 0,
  "mimeType": "string",
  "pageCount": null,
  "status": "uploading | processing | ready | failed",
  "failureReason": null,
  "chunkCount": 0,
  "embeddingCount": 0,
  "uploadedAt": "ISO 8601",
  "processedAt": null
}
```

### DocumentListResponse

```json
{
  "documents": [ DocumentResponse ],
  "total": 0
}
```

### DocumentStatusResponse

```json
{
  "id": "uuid",
  "status": "string",
  "failureReason": null
}
```

### ErrorResponse

```json
{
  "error": "ERROR_CODE",
  "message": "Human-readable description."
}
```
