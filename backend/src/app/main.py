from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.error_handlers import register_error_handlers
from app.api.routes.documents import router as document_router
from app.api.routes.sessions import router as session_router
from app.domain.repositories import (
    InMemoryAIResponseRepository,
    InMemoryChatSessionRepository,
    InMemoryDocumentRepository,
    InMemoryEmbeddingRepository,
    InMemoryRetrievedContextRepository,
    InMemoryUserQueryRepository,
)
from app.services.document_ingestion_service import DocumentIngestionService
from app.services.interfaces.document_processing_service import DocumentProcessingServiceInterface
from app.services.interfaces.embedding_service import EmbeddingServiceInterface
from app.services.interfaces.llm_service import LLMServiceInterface
from app.services.interfaces.storage_service import StorageServiceInterface
from app.services.interfaces.vector_search_service import VectorSearchServiceInterface
from app.services.prompt_builder import PromptBuilder
from app.services.rag_pipeline_service import RAGPipelineService
from app.services.stubs import (
    StubDocumentProcessingService,
    StubEmbeddingService,
    StubLLMService,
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
    session_repo = InMemoryChatSessionRepository()
    query_repo = InMemoryUserQueryRepository()
    context_repo = InMemoryRetrievedContextRepository()
    response_repo = InMemoryAIResponseRepository()

    embedding_service = overrides.get(EmbeddingServiceInterface, StubEmbeddingService())
    vector_search_service = overrides.get(VectorSearchServiceInterface, StubVectorSearchService())
    document_processing_service = overrides.get(DocumentProcessingServiceInterface, StubDocumentProcessingService())
    storage_service = overrides.get(StorageServiceInterface, StubStorageService())
    llm_service = overrides.get(LLMServiceInterface, StubLLMService())

    ingestion_service = DocumentIngestionService(
        document_processing_service=document_processing_service,
        embedding_service=embedding_service,
        vector_search_service=vector_search_service,
        storage_service=storage_service,
        document_repository=doc_repo,
        embedding_repository=emb_repo,
    )

    prompt_builder = PromptBuilder()
    rag_pipeline = RAGPipelineService(
        embedding_service=embedding_service,
        vector_search_service=vector_search_service,
        llm_service=llm_service,
        prompt_builder=prompt_builder,
        query_repository=query_repo,
        context_repository=context_repo,
        response_repository=response_repo,
        session_repository=session_repo,
        document_repository=doc_repo,
    )

    app.state.document_repository = doc_repo
    app.state.embedding_repository = emb_repo
    app.state.session_repository = session_repo
    app.state.query_repository = query_repo
    app.state.context_repository = context_repo
    app.state.response_repository = response_repo
    app.state.ingestion_service = ingestion_service
    app.state.rag_pipeline_service = rag_pipeline

    @app.post("/api/test/reset")
    async def reset_state() -> dict:  # pragma: no cover
        app.state.document_repository = InMemoryDocumentRepository()
        app.state.embedding_repository = InMemoryEmbeddingRepository()
        app.state.session_repository = InMemoryChatSessionRepository()
        app.state.query_repository = InMemoryUserQueryRepository()
        app.state.context_repository = InMemoryRetrievedContextRepository()
        app.state.response_repository = InMemoryAIResponseRepository()
        ingestion_service._document_repository = app.state.document_repository
        ingestion_service._embedding_repository = app.state.embedding_repository
        if hasattr(vector_search_service, "_index"):
            vector_search_service._index = []
        rag_pipeline._query_repository = app.state.query_repository
        rag_pipeline._context_repository = app.state.context_repository
        rag_pipeline._response_repository = app.state.response_repository
        rag_pipeline._session_repository = app.state.session_repository
        rag_pipeline._document_repository = app.state.document_repository
        return {"status": "reset"}

    app.include_router(document_router, prefix="/api")
    app.include_router(session_router, prefix="/api")
    register_error_handlers(app)

    return app
