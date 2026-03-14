from __future__ import annotations

import uuid as _uuid
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import JSONResponse, Response

from app.api.schemas import DocumentListResponse, DocumentResponse, DocumentStatusResponse
from app.domain.entities.document import Document, DocumentStatus
from app.services.document_validator import DocumentValidationError, validate_upload

router = APIRouter()


async def _require_document(request: Request, doc_id: UUID) -> Document:
    repo = request.app.state.document_repository
    doc = await repo.find_by_id(doc_id)
    if doc is None:
        raise DocumentValidationError(
            "DOCUMENT_NOT_FOUND", "Document with the given ID does not exist."
        )
    return doc


@router.post("/documents", status_code=201)
async def upload_document(
    request: Request,
    background_tasks: BackgroundTasks,
) -> JSONResponse:
    file_info = None
    file_content = b""

    form = await request.form()
    upload_file = form.get("file")
    if upload_file is not None and hasattr(upload_file, "read"):
        file_content = await upload_file.read()
        file_info = {
            "filename": upload_file.filename,
            "content_type": upload_file.content_type,
            "size": len(file_content),
        }

    validate_upload(file_info)

    doc = Document(
        id=_uuid.uuid4(),
        filename=file_info["filename"],
        mime_type=file_info["content_type"],
        file_size=file_info["size"],
        page_count=None,
        status=DocumentStatus.UPLOADING,
        failure_reason=None,
        chunk_count=0,
        embedding_count=0,
        uploaded_at=datetime.now(timezone.utc),
        processed_at=None,
    )

    repo = request.app.state.document_repository
    await repo.save(doc)

    ingestion = request.app.state.ingestion_service
    background_tasks.add_task(ingestion.ingest, doc, file_content=file_content)

    resp = DocumentResponse.from_entity(doc)
    return JSONResponse(
        status_code=201,
        content=resp.model_dump(by_alias=True),
    )


@router.get("/documents")
async def list_documents(request: Request) -> JSONResponse:
    repo = request.app.state.document_repository
    docs = await repo.find_all()
    items = [DocumentResponse.from_entity(d) for d in docs]
    body = DocumentListResponse(documents=items, total=len(items))
    return JSONResponse(content=body.model_dump(by_alias=True))


@router.get("/documents/{doc_id}")
async def get_document(request: Request, doc_id: UUID) -> JSONResponse:
    doc = await _require_document(request, doc_id)
    resp = DocumentResponse.from_entity(doc)
    return JSONResponse(content=resp.model_dump(by_alias=True))


@router.get("/documents/{doc_id}/status")
async def get_document_status(request: Request, doc_id: UUID) -> JSONResponse:
    doc = await _require_document(request, doc_id)
    resp = DocumentStatusResponse.from_entity(doc)
    return JSONResponse(content=resp.model_dump(by_alias=True))


@router.delete("/documents/{doc_id}", status_code=204)
async def delete_document(request: Request, doc_id: UUID) -> Response:
    doc = await _require_document(request, doc_id)
    emb_repo = request.app.state.embedding_repository
    await emb_repo.delete_by_document_id(doc.id)

    repo = request.app.state.document_repository
    await repo.delete(doc.id)
    return Response(status_code=204)
