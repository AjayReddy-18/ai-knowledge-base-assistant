from __future__ import annotations

import copy
import logging
import time
import uuid
from collections.abc import AsyncIterator
from datetime import datetime, timezone
from uuid import UUID

from app.domain.entities.ai_response import AIResponse
from app.domain.entities.retrieved_context import RetrievedContext
from app.domain.entities.user_query import QueryStatus, UserQuery
from app.services.prompt_builder import PromptBuilder

logger = logging.getLogger(__name__)


class RAGPipelineService:
    def __init__(
        self,
        *,
        embedding_service,
        vector_search_service,
        llm_service,
        prompt_builder: PromptBuilder,
        query_repository,
        context_repository,
        response_repository,
        session_repository,
        document_repository,
    ) -> None:
        self._embedding_service = embedding_service
        self._vector_search_service = vector_search_service
        self._llm_service = llm_service
        self._prompt_builder = prompt_builder
        self._query_repository = query_repository
        self._context_repository = context_repository
        self._response_repository = response_repository
        self._session_repository = session_repository
        self._document_repository = document_repository

    async def execute(self, query: UserQuery) -> AsyncIterator[dict]:
        start_time = time.monotonic()
        stage = "initialization"

        try:
            stage = "retrieving"
            query.transition_to(QueryStatus.RETRIEVING)
            await self._query_repository.save(copy.copy(query))
            logger.info("query=%s stage=retrieving", query.id)

            stage = "embedding"
            query_vector = await self._embedding_service.embed(query.question_text)
            query.question_embedding = query_vector
            logger.info("query=%s stage=embedding_complete", query.id)

            stage = "searching"
            search_results = await self._vector_search_service.search(
                query_vector, top_k=5
            )

            contexts = self._build_contexts(query.id, search_results)
            if contexts:
                await self._context_repository.save_batch(contexts)

            sources = [
                {
                    "document_filename": ctx.document_filename,
                    "chunk_index": ctx.chunk_index,
                    "relevance_score": ctx.relevance_score,
                    "rank": ctx.rank,
                }
                for ctx in contexts
            ]
            yield {"event": "retrieval_complete", "data": {"sources": sources}}

            stage = "generating"
            query.transition_to(QueryStatus.GENERATING)
            await self._query_repository.save(copy.copy(query))
            logger.info("query=%s stage=generating", query.id)

            context_chunks = [
                {
                    "document_id": r["document_id"],
                    "document_filename": r["document_filename"],
                    "chunk_text": r["chunk_text"],
                    "chunk_index": r["chunk_index"],
                    "relevance_score": r["relevance_score"],
                    "rank": i + 1,
                    "token_count": r["token_count"],
                }
                for i, r in enumerate(search_results)
            ]
            prompt = self._prompt_builder.build(query.question_text, context_chunks)
            logger.info("query=%s stage=prompt_built", query.id)

            stage = "llm_generation"
            answer_tokens: list[str] = []
            async for token in self._llm_service.generate(prompt):
                answer_tokens.append(token)
                yield {"event": "token", "data": {"token": token}}

            answer_text = "".join(answer_tokens)
            if not answer_text.strip():
                raise ValueError("LLM returned empty response")

            metadata = await self._llm_service.generate_full(prompt)

            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            ai_response = AIResponse(
                id=uuid.uuid4(),
                query_id=query.id,
                answer_text=answer_text,
                model_id=metadata["model_id"],
                prompt_token_count=metadata["prompt_tokens"],
                completion_token_count=metadata["completion_tokens"],
                latency_ms=elapsed_ms,
                created_at=datetime.now(timezone.utc),
            )
            await self._response_repository.save(ai_response)

            query.transition_to(QueryStatus.COMPLETED)
            await self._query_repository.save(copy.copy(query))

            session = await self._session_repository.find_by_id(query.session_id)
            if session:
                session.message_count += 1
                session.updated_at = datetime.now(timezone.utc)
                if session.title is None:
                    session.title = session.generate_title(query.question_text)
                await self._session_repository.save(session)

            logger.info(
                "query=%s stage=completed elapsed_ms=%d", query.id, elapsed_ms
            )
            yield {
                "event": "complete",
                "data": {
                    "answer_text": answer_text,
                    "model_id": ai_response.model_id,
                    "prompt_tokens": ai_response.prompt_token_count,
                    "completion_tokens": ai_response.completion_token_count,
                    "latency_ms": ai_response.latency_ms,
                    "sources": sources,
                },
            }

        except Exception as exc:
            elapsed_ms = int((time.monotonic() - start_time) * 1000)
            error_msg = self._error_message(stage, exc)
            error_code = self._error_code(stage)

            logger.error(
                "query=%s stage=%s error=%s elapsed_ms=%d",
                query.id,
                stage,
                str(exc),
                elapsed_ms,
            )

            query.transition_to(QueryStatus.FAILED, failure_reason=error_msg)
            await self._query_repository.save(copy.copy(query))

            yield {
                "event": "error",
                "data": {"message": error_msg, "error": error_code},
            }

    async def check_documents_available(self) -> bool:
        docs = await self._document_repository.find_all()
        return any(
            getattr(getattr(d, "status", None), "value", None) == "ready"
            for d in docs
        )

    @staticmethod
    def _build_contexts(
        query_id: UUID, search_results: list[dict]
    ) -> list[RetrievedContext]:
        return [
            RetrievedContext(
                id=uuid.uuid4(),
                query_id=query_id,
                document_id=UUID(r["document_id"]),
                document_filename=r["document_filename"],
                chunk_text=r["chunk_text"],
                chunk_index=r["chunk_index"],
                relevance_score=r["relevance_score"],
                rank=i + 1,
                token_count=r["token_count"],
            )
            for i, r in enumerate(search_results)
        ]

    @staticmethod
    def _error_message(stage: str, exc: Exception) -> str:
        labels = {
            "embedding": "Embedding service failed",
            "searching": "Search service failed",
            "llm_generation": "LLM generation failed",
        }
        label = labels.get(stage, f"Pipeline failed at {stage}")
        return f"{label}: {exc}"

    @staticmethod
    def _error_code(stage: str) -> str:
        codes = {
            "embedding": "EMBEDDING_UNAVAILABLE",
            "searching": "SEARCH_UNAVAILABLE",
            "llm_generation": "LLM_UNAVAILABLE",
        }
        return codes.get(stage, "PIPELINE_ERROR")
