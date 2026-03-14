from __future__ import annotations

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.services.document_validator import DocumentValidationError

ERROR_CODE_TO_HTTP_STATUS: dict[str, int] = {
    "INVALID_FILE_TYPE": 400,
    "FILE_REQUIRED": 400,
    "FILE_TOO_LARGE": 413,
    "UPLOAD_FAILED": 500,
    "DOCUMENT_NOT_FOUND": 404,
    "DELETE_FAILED": 500,
}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DocumentValidationError)
    async def _handle_validation_error(
        request: Request, exc: DocumentValidationError
    ) -> JSONResponse:
        status_code = ERROR_CODE_TO_HTTP_STATUS.get(exc.code, 400)
        return JSONResponse(
            status_code=status_code,
            content={"error": exc.code, "message": exc.message},
        )
