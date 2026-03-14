from __future__ import annotations

MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB


class DocumentValidationError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def validate_upload(file_info: dict | None) -> None:
    if file_info is None:
        raise DocumentValidationError(
            "FILE_REQUIRED", "A file must be provided."
        )

    size = file_info.get("size", 0)
    if size <= 0:
        raise DocumentValidationError(
            "FILE_REQUIRED", "A file must be provided."
        )

    content_type = file_info.get("content_type", "")
    filename = file_info.get("filename", "")

    if content_type != "application/pdf" or not filename.lower().endswith(".pdf"):
        raise DocumentValidationError(
            "INVALID_FILE_TYPE", "Only PDF files are accepted."
        )

    if size > MAX_FILE_SIZE:
        raise DocumentValidationError(
            "FILE_TOO_LARGE", "File size must not exceed 20 MB."
        )

    return None
