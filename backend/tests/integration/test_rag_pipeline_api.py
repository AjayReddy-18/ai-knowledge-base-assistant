"""
Integration tests for the RAG query pipeline via API endpoints.

Covers:
  - IT-107  Submit question returns SSE stream with answer
  - IT-108  Submit empty question returns 400
  - IT-109  Submit oversized question returns 400
  - IT-110  Submit question with no indexed documents returns 422
  - IT-111  Submit question to nonexistent session returns 404
  - IT-112  Full RAG pipeline produces completed query with sources
  - IT-113  LLM failure sends SSE error event
  - IT-114  Session title auto-set from first question
  - IT-115  Pipeline emits structured logs at each stage

Uses real internal wiring with mocked external services.
"""

from __future__ import annotations

import json
import logging
import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient

from tests.integration.conftest import make_pdf_upload, make_search_results

EMBEDDING_DIMENSION = 1536


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _setup_session_with_docs(
    client: AsyncClient,
    mock_embedding_service: AsyncMock,
    mock_vector_search_service: AsyncMock,
) -> str:
    """Create a session and upload a document so the knowledge base is non-empty."""
    await client.post("/api/documents", files=make_pdf_upload())

    create_resp = await client.post("/api/sessions")
    assert create_resp.status_code == 201
    return create_resp.json()["id"]


def _parse_sse_events(text: str) -> list[dict]:
    """Parse SSE text into a list of {event, data} dicts."""
    events = []
    current_event = None
    current_data = []

    for line in text.split("\n"):
        if line.startswith("event: "):
            current_event = line[7:].strip()
        elif line.startswith("data: "):
            current_data.append(line[6:])
        elif line == "" and current_event is not None:
            data_str = "\n".join(current_data)
            try:
                data = json.loads(data_str)
            except json.JSONDecodeError:
                data = data_str
            events.append({"event": current_event, "data": data})
            current_event = None
            current_data = []

    if current_event is not None and current_data:
        data_str = "\n".join(current_data)
        try:
            data = json.loads(data_str)
        except json.JSONDecodeError:
            data = data_str
        events.append({"event": current_event, "data": data})

    return events


# =========================================================================
# IT-107 — SSE Stream
# =========================================================================


@pytest.mark.asyncio
class TestQuerySSE:

    async def test_it107_submit_question_returns_sse_stream(
        self,
        client: AsyncClient,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        mock_llm_service: AsyncMock,
    ) -> None:
        """IT-107: POST /api/sessions/:id/query → SSE events in order."""
        mock_vector_search_service.search.return_value = make_search_results(3)
        session_id = await _setup_session_with_docs(
            client, mock_embedding_service, mock_vector_search_service
        )

        response = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": "How does authentication work?"},
        )
        assert response.status_code == 200
        assert "text/event-stream" in response.headers.get("content-type", "")

        events = _parse_sse_events(response.text)
        event_types = [e["event"] for e in events]

        assert "query_created" in event_types
        assert "retrieval_complete" in event_types
        assert "token" in event_types
        assert "complete" in event_types

        query_created = next(e for e in events if e["event"] == "query_created")
        assert "queryId" in query_created["data"]

        retrieval = next(e for e in events if e["event"] == "retrieval_complete")
        assert "sources" in retrieval["data"]
        assert len(retrieval["data"]["sources"]) == 3

        complete = next(e for e in events if e["event"] == "complete")
        assert "answerText" in complete["data"]
        assert "modelId" in complete["data"]


# =========================================================================
# IT-108 … IT-111 — Validation Errors
# =========================================================================


@pytest.mark.asyncio
class TestQueryValidation:

    async def test_it108_submit_empty_question_returns_400(
        self, client: AsyncClient
    ) -> None:
        """IT-108: POST with empty question → 400 QUESTION_REQUIRED."""
        create_resp = await client.post("/api/sessions")
        session_id = create_resp.json()["id"]

        response = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": ""},
        )
        assert response.status_code == 400

        body = response.json()
        assert body["error"] == "QUESTION_REQUIRED"

    async def test_it109_submit_oversized_question_returns_400(
        self, client: AsyncClient
    ) -> None:
        """IT-109: POST with 1001-char question → 400 QUESTION_TOO_LONG."""
        create_resp = await client.post("/api/sessions")
        session_id = create_resp.json()["id"]

        response = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": "a" * 1001},
        )
        assert response.status_code == 400

        body = response.json()
        assert body["error"] == "QUESTION_TOO_LONG"

    async def test_it110_no_indexed_documents_returns_422(
        self, client: AsyncClient
    ) -> None:
        """IT-110: POST question with empty document repo → 422."""
        create_resp = await client.post("/api/sessions")
        session_id = create_resp.json()["id"]

        response = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": "How does auth work?"},
        )
        assert response.status_code == 422

        body = response.json()
        assert body["error"] == "NO_DOCUMENTS_INDEXED"

    async def test_it111_submit_to_nonexistent_session_returns_404(
        self, client: AsyncClient
    ) -> None:
        """IT-111: POST to unknown session → 404."""
        fake_id = str(uuid.uuid4())
        response = await client.post(
            f"/api/sessions/{fake_id}/query",
            json={"question": "Test"},
        )
        assert response.status_code == 404

        body = response.json()
        assert body["error"] == "SESSION_NOT_FOUND"


# =========================================================================
# IT-112 — Full Pipeline
# =========================================================================


@pytest.mark.asyncio
class TestFullPipeline:

    async def test_it112_full_rag_pipeline_produces_completed_query_with_sources(
        self,
        client: AsyncClient,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        mock_llm_service: AsyncMock,
    ) -> None:
        """IT-112: Full pipeline → query completed, contexts created, response created."""
        mock_vector_search_service.search.return_value = make_search_results(3)
        session_id = await _setup_session_with_docs(
            client, mock_embedding_service, mock_vector_search_service
        )

        response = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": "What security measures are in place?"},
        )
        assert response.status_code == 200

        events = _parse_sse_events(response.text)

        complete = next(e for e in events if e["event"] == "complete")
        assert complete["data"]["answerText"] != ""
        assert "modelId" in complete["data"]
        assert "promptTokenCount" in complete["data"]
        assert "completionTokenCount" in complete["data"]
        assert "latencyMs" in complete["data"]

        get_resp = await client.get(f"/api/sessions/{session_id}")
        body = get_resp.json()

        response_msgs = [m for m in body["messages"] if m["type"] == "response"]
        assert len(response_msgs) >= 1
        assert "sources" in response_msgs[0]
        assert len(response_msgs[0]["sources"]) == 3


# =========================================================================
# IT-113 — LLM Failure
# =========================================================================


@pytest.mark.asyncio
class TestPipelineFailure:

    async def test_it113_llm_failure_sends_sse_error_event(
        self,
        client: AsyncClient,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        mock_llm_service: AsyncMock,
    ) -> None:
        """IT-113: LLM throws → SSE error event with LLM_UNAVAILABLE."""
        mock_vector_search_service.search.return_value = make_search_results(2)

        async def _fail_generate(prompt: str):
            raise Exception("LLM service down")
            yield  # noqa: unreachable — makes it an async generator

        mock_llm_service.generate = MagicMock(side_effect=_fail_generate)

        session_id = await _setup_session_with_docs(
            client, mock_embedding_service, mock_vector_search_service
        )

        response = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": "Test question"},
        )
        assert response.status_code == 200

        events = _parse_sse_events(response.text)
        error_events = [e for e in events if e["event"] == "error"]
        assert len(error_events) >= 1
        assert "LLM_UNAVAILABLE" in error_events[0]["data"].get("error", "") or \
               "llm" in error_events[0]["data"].get("message", "").lower()


# =========================================================================
# IT-114 — Session Title
# =========================================================================


@pytest.mark.asyncio
class TestSessionTitle:

    async def test_it114_session_title_auto_set_from_first_question(
        self,
        client: AsyncClient,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        mock_llm_service: AsyncMock,
    ) -> None:
        """IT-114: First question sets session title to first 80 chars."""
        mock_vector_search_service.search.return_value = make_search_results(1)
        session_id = await _setup_session_with_docs(
            client, mock_embedding_service, mock_vector_search_service
        )

        question = "How does the authentication module handle token refresh?"
        response = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": question},
        )
        assert response.status_code == 200

        get_resp = await client.get(f"/api/sessions/{session_id}")
        body = get_resp.json()
        assert body["title"] is not None
        assert body["title"].startswith("How does the authentication")


# =========================================================================
# IT-115 — Observability
# =========================================================================


@pytest.mark.asyncio
class TestPipelineObservability:

    async def test_it115_pipeline_emits_structured_logs_at_each_stage(
        self,
        client: AsyncClient,
        mock_embedding_service: AsyncMock,
        mock_vector_search_service: AsyncMock,
        mock_llm_service: AsyncMock,
        caplog: pytest.LogCaptureFixture,
    ) -> None:
        """IT-115: Structured logs for embed, retrieve, prompt, generate — each with timing."""
        mock_vector_search_service.search.return_value = make_search_results(2)
        session_id = await _setup_session_with_docs(
            client, mock_embedding_service, mock_vector_search_service
        )

        with caplog.at_level(logging.INFO):
            response = await client.post(
                f"/api/sessions/{session_id}/query",
                json={"question": "What is the system architecture?"},
            )

        events = _parse_sse_events(response.text)
        assert any(e["event"] == "complete" for e in events)

        log_text = " ".join(caplog.text.lower().split())
        expected_stages = ["embed", "retriev", "prompt", "generat"]
        for stage in expected_stages:
            assert stage in log_text, (
                f"Missing structured log for RAG pipeline stage: {stage}"
            )
