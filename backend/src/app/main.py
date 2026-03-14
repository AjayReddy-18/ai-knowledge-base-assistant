from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.error_handlers import register_error_handlers
from app.api.routes.documents import router as document_router
from app.domain.repositories import InMemoryDocumentRepository, InMemoryEmbeddingRepository
from app.services.document_ingestion_service import DocumentIngestionService
from app.services.interfaces.document_processing_service import DocumentProcessingServiceInterface
from app.services.interfaces.embedding_service import EmbeddingServiceInterface
from app.services.interfaces.storage_service import StorageServiceInterface
from app.services.interfaces.vector_search_service import VectorSearchServiceInterface
from app.services.stubs import (
    StubDocumentProcessingService,
    StubEmbeddingService,
    StubStorageService,
    StubVectorSearchService,
)


def create_app(overrides: dict | None = None) -> FastAPI:
    app = FastAPI()
    overrides = overrides or {}

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    doc_repo = InMemoryDocumentRepository()
    emb_repo = InMemoryEmbeddingRepository()

    embedding_service = overrides.get(EmbeddingServiceInterface, StubEmbeddingService())
    vector_search_service = overrides.get(VectorSearchServiceInterface, StubVectorSearchService())
    document_processing_service = overrides.get(DocumentProcessingServiceInterface, StubDocumentProcessingService())
    storage_service = overrides.get(StorageServiceInterface, StubStorageService())

    ingestion_service = DocumentIngestionService(
        document_processing_service=document_processing_service,
        embedding_service=embedding_service,
        vector_search_service=vector_search_service,
        storage_service=storage_service,
        document_repository=doc_repo,
        embedding_repository=emb_repo,
    )

    app.state.document_repository = doc_repo
    app.state.embedding_repository = emb_repo
    app.state.ingestion_service = ingestion_service

    @app.post("/api/test/reset")
    async def reset_state() -> dict:  # pragma: no cover
        app.state.document_repository = InMemoryDocumentRepository()
        app.state.embedding_repository = InMemoryEmbeddingRepository()
        ingestion_service._document_repository = app.state.document_repository
        ingestion_service._embedding_repository = app.state.embedding_repository
        return {"status": "reset"}

    app.include_router(document_router, prefix="/api")
    register_error_handlers(app)

    return app
