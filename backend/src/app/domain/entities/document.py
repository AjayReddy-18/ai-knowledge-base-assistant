from __future__ import annotations

import enum
from datetime import datetime, timezone


class DocumentStatus(enum.Enum):
    UPLOADING = "uploading"
    PROCESSING = "processing"
    READY = "ready"
    FAILED = "failed"


_VALID_TRANSITIONS: dict[DocumentStatus, set[DocumentStatus]] = {
    DocumentStatus.UPLOADING: {DocumentStatus.PROCESSING},
    DocumentStatus.PROCESSING: {DocumentStatus.READY, DocumentStatus.FAILED},
    DocumentStatus.READY: set(),
    DocumentStatus.FAILED: set(),
}


class InvalidStatusTransition(Exception):
    pass


class Document:
    def __init__(
        self,
        *,
        id,
        filename: str,
        mime_type: str,
        file_size: int,
        page_count: int | None,
        status: DocumentStatus | str,
        failure_reason: str | None,
        chunk_count: int,
        embedding_count: int,
        uploaded_at: datetime,
        processed_at: datetime | None,
    ) -> None:
        if isinstance(status, str):
            status = DocumentStatus(status)

        if file_size <= 0:
            raise ValueError("file_size must be greater than 0")

        if status == DocumentStatus.FAILED and failure_reason is None:
            raise ValueError("failure_reason is required when status is failed")

        if status != DocumentStatus.FAILED and failure_reason is not None:
            raise ValueError("failure_reason must be null when status is not failed")

        if status == DocumentStatus.READY and page_count is None:
            raise ValueError("page_count is required when status is ready")

        self.id = id
        self.filename = filename
        self.mime_type = mime_type
        self.file_size = file_size
        self.page_count = page_count
        self.status = status
        self.failure_reason = failure_reason
        self.chunk_count = chunk_count
        self.embedding_count = embedding_count
        self.uploaded_at = uploaded_at
        self.processed_at = processed_at

    def transition_to(
        self,
        new_status: DocumentStatus,
        *,
        page_count: int | None = None,
        failure_reason: str | None = None,
    ) -> None:
        allowed = _VALID_TRANSITIONS.get(self.status, set())
        if new_status not in allowed:
            raise InvalidStatusTransition(
                f"Cannot transition from {self.status.value} to {new_status.value}"
            )

        if new_status == DocumentStatus.FAILED and failure_reason is None:
            raise ValueError("failure_reason is required when transitioning to failed")

        self.status = new_status

        if new_status in (DocumentStatus.READY, DocumentStatus.FAILED):
            self.processed_at = datetime.now(timezone.utc)

        if new_status == DocumentStatus.READY:
            self.page_count = page_count

        if new_status == DocumentStatus.FAILED:
            self.failure_reason = failure_reason
