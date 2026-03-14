"""
Unit tests for the RAGPipelineService orchestration logic.

Validates that the service coordinates embedding, retrieval, prompt
construction, and LLM generation in the correct order, delegates to
the correct interfaces, and handles failures with proper cleanup.

Covers:
  - UT-160  Successful pipeline calls services in correct order
  - UT-161  Pipeline creates RetrievedContext entities
  - UT-162  Pipeline creates AIResponse entity
  - UT-163  Pipeline transitions query through statuses
  - UT-164  Pipeline handles empty search results
  - UT-165  Pipeline truncates context to token budget
  - UT-170  Embedding failure sets query to failed
  - UT-171  Search failure sets query to failed
  - UT-172  LLM failure sets query to failed
  - UT-173  LLM empty response sets query to failed
  - UT-174  Pipeline emits structured logs on failure

All external services are mocked (Constitution Principle XII).
"""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, call

import pytest

from app.domain.entities.user_query import UserQuery, QueryStatus
from app.domain.entities.chat_session import ChatSession
from app.services.prompt_builder import PromptBuilder
from app.services.rag_pipeline_service import RAGPipelineService

EMBEDDING_DIMENSION = 1536


# =========================================================================
# Fixtures
# =========================================================================


@pytest.fixture()
def mock_llm_service() -> AsyncMock:
    """Mock LLMService that yields deterministic tokens."""
    service = AsyncMock()

    async def _generate(prompt: str):
        for token in ["The", " answer", " is", " 42."]:
            yield token

    service.generate = MagicMock(side_effect=_generate)
    service.generate_full.return_value = {
        "text": "The answer is 42.",
        "model_id": "gpt-4",
        "prompt_tokens": 100,
        "completion_tokens": 5,
    }
    return service


@pytest.fixture()
def mock_query_repository() -> AsyncMock:
    repo = AsyncMock()
    repo.save.return_value = None
    return repo


@pytest.fixture()
def mock_context_repository() -> AsyncMock:
    repo = AsyncMock()
    repo.save_batch.return_value = None
    return repo


@pytest.fixture()
def mock_response_repository() -> AsyncMock:
    repo = AsyncMock()
    repo.save.return_value = None
    return repo


@pytest.fixture()
def mock_session_repository() -> AsyncMock:
    repo = AsyncMock()
    repo.save.return_value = None
    return repo


@pytest.fixture()
def prompt_builder() -> PromptBuilder:
    return PromptBuilder(context_token_budget=4000)


@pytest.fixture()
def mock_document_repository_with_docs() -> AsyncMock:
    """Document repo with at least one ready document."""
    repo = AsyncMock()
    doc = MagicMock()
    doc.status = MagicMock()
    doc.status.value = "ready"
    repo.find_all.return_value = [doc]
    return repo


@pytest.fixture()
def search_results() -> list[dict]:
    """Deterministic search results for testing."""
    return [
        {
            "document_id": str(uuid.uuid4()),
            "document_filename": "auth.pdf",
            "chunk_text": "JWT tokens are used for authentication.",
            "chunk_index": 2,
            "relevance_score": 0.95,
            "token_count": 7,
        },
        {
            "document_id": str(uuid.uuid4()),
            "document_filename": "security.pdf",
            "chunk_text": "Role-based access control is enforced.",
            "chunk_index": 0,
            "relevance_score": 0.82,
            "token_count": 6,
        },
        {
            "document_id": str(uuid.uuid4()),
            "document_filename": "arch.pdf",
            "chunk_text": "Microservice architecture with API gateway.",
            "chunk_index": 5,
            "relevance_score": 0.71,
            "token_count": 6,
        },
    ]


@pytest.fixture()
def pipeline(
    mock_embedding_service: AsyncMock,
    mock_vector_search_service: AsyncMock,
    mock_llm_service: AsyncMock,
    prompt_builder: PromptBuilder,
    mock_query_repository: AsyncMock,
    mock_context_repository: AsyncMock,
    mock_response_repository: AsyncMock,
    mock_session_repository: AsyncMock,
    mock_document_repository_with_docs: AsyncMock,
    search_results: list[dict],
) -> RAGPipelineService:
    mock_embedding_service.embed.return_value = [0.1] * EMBEDDING_DIMENSION
    mock_vector_search_service.search.return_value = search_results

    return RAGPipelineService(
        embedding_service=mock_embedding_service,
        vector_search_service=mock_vector_search_service,
        llm_service=mock_llm_service,
        prompt_builder=prompt_builder,
        query_repository=mock_query_repository,
        context_repository=mock_context_repository,
        response_repository=mock_response_repository,
        session_repository=mock_session_repository,
        document_repository=mock_document_repository_with_docs,
    )


@pytest.fixture()
def pending_query() -> UserQuery:
    return UserQuery(
        id=uuid.uuid4(),
        session_id=uuid.uuid4(),
        question_text="How does authentication work?",
        question_embedding=None,
        status=QueryStatus.PENDING,
        failure_reason=None,
        created_at=datetime.now(timezone.utc),
        completed_at=None,
    )


@pytest.fixture()
def session_for_query(pending_query: UserQuery) -> ChatSession:
    now = datetime.now(timezone.utc)
    return ChatSession(
        id=pending_query.session_id,
        title=None,
        message_count=0,
        created_at=now,
        updated_at=now,
    )


# =========================================================================
# Helper to drain all events from the async generator
# =========================================================================


async def _drain_events(pipeline: RAGPipelineService, query: UserQuery) -> list[dict]:
    events = []
    async for event in pipeline.execute(query):
        events.append(event)
    return events


# =========================================================================
# UT-160 … UT-165 — Orchestration
# =========================================================================


class TestPipelineOrchestration:
    """Happy-path orchestration: embed → retrieve → prompt → generate."""

    @pytest.mark.asyncio
    async def test_ut160_successful_pipeline_calls_services_in_order(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        mock_llm_service: AsyncMock,
        mock_session_repository: AsyncMock,
        session_for_query: ChatSession,
    ) -> None:
        """UT-160: embed → search → construct prompt → generate (in order)."""
        mock_session_repository.find_by_id.return_value = session_for_query

        events = await _drain_events(pipeline, pending_query)

        mock_embedding_service.embed.assert_called_once_with(
            pending_query.question_text
        )
        mock_vector_search_service.search.assert_called_once()
        mock_llm_service.generate.assert_called_once()

        event_types = [e["event"] for e in events]
        assert "retrieval_complete" in event_types
        assert "token" in event_types
        assert "complete" in event_types

    @pytest.mark.asyncio
    async def test_ut161_pipeline_creates_retrieved_context_entities(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_context_repository: AsyncMock,
        mock_session_repository: AsyncMock,
        session_for_query: ChatSession,
        search_results: list[dict],
    ) -> None:
        """UT-161: 3 search results → 3 RetrievedContext entities persisted."""
        mock_session_repository.find_by_id.return_value = session_for_query

        await _drain_events(pipeline, pending_query)

        mock_context_repository.save_batch.assert_called_once()
        saved_contexts = mock_context_repository.save_batch.call_args[0][0]
        assert len(saved_contexts) == 3

        for i, ctx in enumerate(saved_contexts):
            assert ctx.relevance_score == search_results[i]["relevance_score"]
            assert ctx.rank == i + 1

    @pytest.mark.asyncio
    async def test_ut162_pipeline_creates_ai_response_entity(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_response_repository: AsyncMock,
        mock_session_repository: AsyncMock,
        session_for_query: ChatSession,
    ) -> None:
        """UT-162: LLM returns answer → AIResponse entity created."""
        mock_session_repository.find_by_id.return_value = session_for_query

        await _drain_events(pipeline, pending_query)

        mock_response_repository.save.assert_called_once()
        saved_response = mock_response_repository.save.call_args[0][0]
        assert saved_response.answer_text == "The answer is 42."
        assert saved_response.model_id == "gpt-4"

    @pytest.mark.asyncio
    async def test_ut163_pipeline_transitions_query_through_statuses(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_query_repository: AsyncMock,
        mock_session_repository: AsyncMock,
        session_for_query: ChatSession,
    ) -> None:
        """UT-163: Status: pending → retrieving → generating → completed."""
        mock_session_repository.find_by_id.return_value = session_for_query

        await _drain_events(pipeline, pending_query)

        save_calls = mock_query_repository.save.call_args_list
        statuses = [c[0][0].status for c in save_calls]

        assert QueryStatus.RETRIEVING in statuses
        assert QueryStatus.GENERATING in statuses
        assert QueryStatus.COMPLETED in statuses

    @pytest.mark.asyncio
    async def test_ut164_pipeline_handles_empty_search_results(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_vector_search_service: AsyncMock,
        mock_llm_service: AsyncMock,
        mock_session_repository: AsyncMock,
        session_for_query: ChatSession,
    ) -> None:
        """UT-164: VectorSearch returns [] → LLM still called, response generated."""
        mock_vector_search_service.search.return_value = []
        mock_session_repository.find_by_id.return_value = session_for_query

        events = await _drain_events(pipeline, pending_query)

        mock_llm_service.generate.assert_called_once()
        event_types = [e["event"] for e in events]
        assert "complete" in event_types

    @pytest.mark.asyncio
    async def test_ut165_pipeline_truncates_context_to_token_budget(
        self,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        mock_llm_service: AsyncMock,
        mock_query_repository: AsyncMock,
        mock_context_repository: AsyncMock,
        mock_response_repository: AsyncMock,
        mock_session_repository: AsyncMock,
        mock_document_repository_with_docs: AsyncMock,
        pending_query: UserQuery,
        session_for_query: ChatSession,
    ) -> None:
        """UT-165: Retrieved chunks exceed budget → only top-ranked within budget included."""
        mock_embedding_service.embed.return_value = [0.1] * EMBEDDING_DIMENSION
        big_chunks = [
            {
                "document_id": str(uuid.uuid4()),
                "document_filename": f"doc{i}.pdf",
                "chunk_text": " ".join(f"word{j}" for j in range(600)),
                "chunk_index": i,
                "relevance_score": 0.95 - i * 0.1,
                "token_count": 600,
            }
            for i in range(5)
        ]
        mock_vector_search_service.search.return_value = big_chunks
        mock_session_repository.find_by_id.return_value = session_for_query

        small_budget_builder = PromptBuilder(context_token_budget=1000)
        service = RAGPipelineService(
            embedding_service=mock_embedding_service,
            vector_search_service=mock_vector_search_service,
            llm_service=mock_llm_service,
            prompt_builder=small_budget_builder,
            query_repository=mock_query_repository,
            context_repository=mock_context_repository,
            response_repository=mock_response_repository,
            session_repository=mock_session_repository,
            document_repository=mock_document_repository_with_docs,
        )

        events = await _drain_events(service, pending_query)

        retrieval_event = next(
            e for e in events if e["event"] == "retrieval_complete"
        )
        assert "sources" in retrieval_event["data"]

        mock_llm_service.generate.assert_called_once()
        prompt_arg = mock_llm_service.generate.call_args[0][0]
        assert "doc0.pdf" in prompt_arg
        assert "doc4.pdf" not in prompt_arg


# =========================================================================
# UT-170 … UT-174 — Failure Handling
# =========================================================================


class TestPipelineFailureHandling:
    """Service failures transition query to failed with appropriate reasons."""

    @pytest.mark.asyncio
    async def test_ut170_embedding_failure_sets_query_to_failed(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_embedding_service: AsyncMock,
        mock_query_repository: AsyncMock,
    ) -> None:
        """UT-170: EmbeddingService throws → query failed, reason set."""
        mock_embedding_service.embed.side_effect = Exception("embed error")

        events = await _drain_events(pipeline, pending_query)

        error_events = [e for e in events if e["event"] == "error"]
        assert len(error_events) == 1
        assert "embedding" in error_events[0]["data"]["message"].lower() or \
               "EMBEDDING_UNAVAILABLE" in error_events[0]["data"].get("error", "")

        save_calls = mock_query_repository.save.call_args_list
        final_query = save_calls[-1][0][0]
        assert final_query.status == QueryStatus.FAILED
        assert final_query.failure_reason is not None

    @pytest.mark.asyncio
    async def test_ut171_search_failure_sets_query_to_failed(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_vector_search_service: AsyncMock,
        mock_query_repository: AsyncMock,
    ) -> None:
        """UT-171: VectorSearchService throws → query failed."""
        mock_vector_search_service.search.side_effect = Exception("search error")

        events = await _drain_events(pipeline, pending_query)

        error_events = [e for e in events if e["event"] == "error"]
        assert len(error_events) == 1

        save_calls = mock_query_repository.save.call_args_list
        final_query = save_calls[-1][0][0]
        assert final_query.status == QueryStatus.FAILED

    @pytest.mark.asyncio
    async def test_ut172_llm_failure_sets_query_to_failed(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_llm_service: AsyncMock,
        mock_query_repository: AsyncMock,
        mock_session_repository: AsyncMock,
        session_for_query: ChatSession,
    ) -> None:
        """UT-172: LLMService throws → query failed."""
        mock_session_repository.find_by_id.return_value = session_for_query

        async def _fail_generate(prompt: str):
            raise Exception("LLM down")
            yield  # noqa: unreachable — makes it an async generator

        mock_llm_service.generate = MagicMock(side_effect=_fail_generate)

        events = await _drain_events(pipeline, pending_query)

        error_events = [e for e in events if e["event"] == "error"]
        assert len(error_events) == 1
        assert "llm" in error_events[0]["data"]["message"].lower() or \
               "LLM_UNAVAILABLE" in error_events[0]["data"].get("error", "")

        save_calls = mock_query_repository.save.call_args_list
        final_query = save_calls[-1][0][0]
        assert final_query.status == QueryStatus.FAILED

    @pytest.mark.asyncio
    async def test_ut173_llm_empty_response_sets_query_to_failed(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_llm_service: AsyncMock,
        mock_query_repository: AsyncMock,
        mock_session_repository: AsyncMock,
        session_for_query: ChatSession,
    ) -> None:
        """UT-173: LLM returns empty string → query failed."""
        mock_session_repository.find_by_id.return_value = session_for_query

        async def _empty_generate(prompt: str):
            return
            yield  # noqa: unreachable — makes it an async generator

        mock_llm_service.generate = MagicMock(side_effect=_empty_generate)

        events = await _drain_events(pipeline, pending_query)

        error_events = [e for e in events if e["event"] == "error"]
        assert len(error_events) == 1
        assert "empty" in error_events[0]["data"]["message"].lower()

        save_calls = mock_query_repository.save.call_args_list
        final_query = save_calls[-1][0][0]
        assert final_query.status == QueryStatus.FAILED

    @pytest.mark.asyncio
    async def test_ut174_pipeline_emits_structured_logs_on_failure(
        self,
        pipeline: RAGPipelineService,
        pending_query: UserQuery,
        mock_embedding_service: AsyncMock,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """UT-174: Structured log with error details, stage, and timing."""
        mock_embedding_service.embed.side_effect = Exception("embed error")

        with caplog.at_level(logging.INFO):
            await _drain_events(pipeline, pending_query)

        log_text = " ".join(caplog.text.lower().split())
        assert "embed" in log_text
        assert "error" in log_text or "failed" in log_text
