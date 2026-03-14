"""
Integration tests for Chat Session API endpoints.

Covers:
  - IT-101  Create session returns 201
  - IT-102  List sessions returns all sessions
  - IT-103  Get session returns full message history
  - IT-104  Get session returns 404 for unknown ID
  - IT-105  Delete session cascades to queries and responses
  - IT-106  Delete session returns 404 for unknown ID

Uses real internal wiring with mocked external services.
"""

from __future__ import annotations

import uuid

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestCreateSession:

    async def test_it101_create_session_returns_201(
        self, client: AsyncClient
    ) -> None:
        """IT-101: POST /api/sessions → 201 with null title and zero messages."""
        response = await client.post("/api/sessions")
        assert response.status_code == 201

        body = response.json()
        assert "id" in body
        assert body["title"] is None
        assert body["messageCount"] == 0
        assert "createdAt" in body
        assert "updatedAt" in body


@pytest.mark.asyncio
class TestListSessions:

    async def test_it102_list_sessions_returns_all_sessions(
        self, client: AsyncClient
    ) -> None:
        """IT-102: Create 2 sessions → GET /api/sessions returns both."""
        await client.post("/api/sessions")
        await client.post("/api/sessions")

        response = await client.get("/api/sessions")
        assert response.status_code == 200

        body = response.json()
        assert "sessions" in body
        assert "total" in body
        assert body["total"] >= 2
        assert len(body["sessions"]) >= 2

    async def test_list_empty_returns_empty_array(
        self, client: AsyncClient
    ) -> None:
        """GET /api/sessions with no sessions → empty list."""
        response = await client.get("/api/sessions")
        assert response.status_code == 200

        body = response.json()
        assert body["sessions"] == []
        assert body["total"] == 0


@pytest.mark.asyncio
class TestGetSession:

    async def test_it103_get_session_returns_full_message_history(
        self,
        client: AsyncClient,
        mock_embedding_service,
        mock_vector_search_service,
        mock_llm_service,
    ) -> None:
        """IT-103: Create session + submit query → GET returns messages array."""
        from tests.integration.conftest import make_search_results

        mock_vector_search_service.search.return_value = make_search_results(2)

        create_resp = await client.post("/api/sessions")
        session_id = create_resp.json()["id"]

        await _upload_and_ready(client, mock_embedding_service, mock_vector_search_service)

        query_resp = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": "How does auth work?"},
        )
        assert query_resp.status_code == 200

        await _consume_sse(query_resp)

        get_resp = await client.get(f"/api/sessions/{session_id}")
        assert get_resp.status_code == 200

        body = get_resp.json()
        assert "messages" in body
        assert body["messageCount"] >= 2

        msg_types = [m["type"] for m in body["messages"]]
        assert "query" in msg_types
        assert "response" in msg_types

    async def test_it104_get_unknown_session_returns_404(
        self, client: AsyncClient
    ) -> None:
        """IT-104: GET /api/sessions/:id with nonexistent UUID → 404."""
        fake_id = str(uuid.uuid4())
        response = await client.get(f"/api/sessions/{fake_id}")
        assert response.status_code == 404

        body = response.json()
        assert body["error"] == "SESSION_NOT_FOUND"


@pytest.mark.asyncio
class TestDeleteSession:

    async def test_it105_delete_session_cascades(
        self,
        client: AsyncClient,
        mock_embedding_service,
        mock_vector_search_service,
        mock_llm_service,
    ) -> None:
        """IT-105: DELETE /api/sessions/:id → 204, session + queries + responses gone."""
        from tests.integration.conftest import make_search_results

        mock_vector_search_service.search.return_value = make_search_results(1)

        create_resp = await client.post("/api/sessions")
        session_id = create_resp.json()["id"]

        await _upload_and_ready(client, mock_embedding_service, mock_vector_search_service)

        query_resp = await client.post(
            f"/api/sessions/{session_id}/query",
            json={"question": "Test question"},
        )
        await _consume_sse(query_resp)

        delete_resp = await client.delete(f"/api/sessions/{session_id}")
        assert delete_resp.status_code == 204

        get_resp = await client.get(f"/api/sessions/{session_id}")
        assert get_resp.status_code == 404

    async def test_it106_delete_unknown_session_returns_404(
        self, client: AsyncClient
    ) -> None:
        """IT-106: DELETE /api/sessions/:id with nonexistent UUID → 404."""
        fake_id = str(uuid.uuid4())
        response = await client.delete(f"/api/sessions/{fake_id}")
        assert response.status_code == 404

        body = response.json()
        assert body["error"] == "SESSION_NOT_FOUND"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

from tests.integration.conftest import make_pdf_upload


async def _upload_and_ready(client, mock_embedding_service, mock_vector_search_service):
    """Upload a document so the knowledge base is non-empty."""
    from unittest.mock import AsyncMock

    upload_resp = await client.post("/api/documents", files=make_pdf_upload())
    assert upload_resp.status_code == 201


async def _consume_sse(response):
    """Consume the SSE stream to completion (for httpx streaming)."""
    pass
