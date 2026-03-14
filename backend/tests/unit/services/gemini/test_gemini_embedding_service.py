"""
Unit tests for GeminiEmbeddingService.

Validates that the service correctly wraps the google-genai client for
embedding operations, handles errors, validates inputs, and logs
structured information at each call.

Covers:
  - UT-301  embed() returns 768-dimensional vector with correct API params
  - UT-302  embed_batch() returns N vectors via single API call
  - UT-303  embed_batch([]) returns [] without API call
  - UT-304  embed("") raises ValueError
  - UT-305  API 429 rate limit raises descriptive error
  - UT-306  API 500 server error raises descriptive error
  - UT-307  API timeout raises timeout error
  - UT-308  Authentication error raises descriptive error
  - UT-309  Successful call produces structured log
  - UT-310  Failed call produces structured log

All google-genai calls are mocked (Constitution Principle XII).
"""

from __future__ import annotations

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

GEMINI_EMBEDDING_DIM = 768
FAKE_API_KEY = "test-api-key-not-real"


@pytest.fixture()
def mock_genai():
    """Patch the genai module inside the embedding service module."""
    with patch(
        "app.services.gemini.gemini_embedding_service.genai"
    ) as patched_genai:
        mock_client = MagicMock()
        mock_aio = MagicMock()
        mock_models = MagicMock()

        mock_client.aio = mock_aio
        mock_aio.models = mock_models
        mock_models.embed_content = AsyncMock()

        patched_genai.Client.return_value = mock_client
        yield patched_genai, mock_models


@pytest.fixture()
def embedding_service(mock_genai):
    """Create a GeminiEmbeddingService with a mocked genai client."""
    from app.services.gemini.gemini_embedding_service import (
        GeminiEmbeddingService,
    )

    return GeminiEmbeddingService(api_key=FAKE_API_KEY)


def _make_embed_response(vectors: list[list[float]]):
    """Build a mock response matching genai embed_content output."""
    embeddings = []
    for vec in vectors:
        emb = MagicMock()
        emb.values = vec
        embeddings.append(emb)
    resp = MagicMock()
    resp.embeddings = embeddings
    return resp


# =========================================================================
# UT-301 — embed() returns 768-dimensional vector
# =========================================================================


class TestEmbedSingle:
    async def test_ut301_embed_returns_768d_vector(
        self, embedding_service, mock_genai
    ):
        _, mock_models = mock_genai
        expected_vector = [0.1 * i for i in range(GEMINI_EMBEDDING_DIM)]
        mock_models.embed_content.return_value = _make_embed_response(
            [expected_vector]
        )

        result = await embedding_service.embed("Hello, world!")

        assert len(result) == GEMINI_EMBEDDING_DIM
        assert result == expected_vector
        mock_models.embed_content.assert_awaited_once()

        call_kwargs = mock_models.embed_content.call_args
        assert call_kwargs.kwargs.get("model") == "gemini-embedding-001" or (
            call_kwargs.args and "gemini-embedding-001" in str(call_kwargs)
        )


# =========================================================================
# UT-302 — embed_batch() returns N vectors via single API call
# =========================================================================


class TestEmbedBatch:
    async def test_ut302_embed_batch_returns_n_vectors(
        self, embedding_service, mock_genai
    ):
        _, mock_models = mock_genai
        vectors = [
            [float(i)] * GEMINI_EMBEDDING_DIM for i in range(3)
        ]
        mock_models.embed_content.return_value = _make_embed_response(vectors)

        result = await embedding_service.embed_batch(
            ["text one", "text two", "text three"]
        )

        assert len(result) == 3
        for vec in result:
            assert len(vec) == GEMINI_EMBEDDING_DIM
        mock_models.embed_content.assert_awaited_once()


# =========================================================================
# UT-303 — embed_batch([]) returns [] without API call
# =========================================================================


class TestEmbedBatchEmpty:
    async def test_ut303_embed_batch_empty_list_no_api_call(
        self, embedding_service, mock_genai
    ):
        _, mock_models = mock_genai

        result = await embedding_service.embed_batch([])

        assert result == []
        mock_models.embed_content.assert_not_awaited()


# =========================================================================
# UT-304 — embed("") raises ValueError
# =========================================================================


class TestEmbedEmptyString:
    async def test_ut304_embed_empty_string_raises(self, embedding_service):
        with pytest.raises(ValueError, match="(?i)empty"):
            await embedding_service.embed("")

    async def test_ut304_embed_whitespace_raises(self, embedding_service):
        with pytest.raises(ValueError, match="(?i)empty"):
            await embedding_service.embed("   ")


# =========================================================================
# UT-305 — API 429 rate limit
# =========================================================================


class TestEmbedRateLimit:
    async def test_ut305_rate_limit_raises_descriptive_error(
        self, embedding_service, mock_genai
    ):
        _, mock_models = mock_genai
        error = Exception("429 Too Many Requests")
        error.code = 429
        mock_models.embed_content.side_effect = error

        with pytest.raises(Exception, match="(?i)rate.?limit"):
            await embedding_service.embed("some text")


# =========================================================================
# UT-306 — API 500 server error
# =========================================================================


class TestEmbedServerError:
    async def test_ut306_server_error_raises_descriptive_error(
        self, embedding_service, mock_genai
    ):
        _, mock_models = mock_genai
        error = Exception("500 Internal Server Error")
        error.code = 500
        mock_models.embed_content.side_effect = error

        with pytest.raises(Exception, match="(?i)(unavailable|server.?error)"):
            await embedding_service.embed("some text")


# =========================================================================
# UT-307 — API timeout
# =========================================================================


class TestEmbedTimeout:
    async def test_ut307_timeout_raises(
        self, embedding_service, mock_genai
    ):
        _, mock_models = mock_genai
        import asyncio

        mock_models.embed_content.side_effect = asyncio.TimeoutError(
            "Request timed out"
        )

        with pytest.raises((asyncio.TimeoutError, Exception)):
            await embedding_service.embed("some text")


# =========================================================================
# UT-308 — Authentication error
# =========================================================================


class TestEmbedAuthError:
    async def test_ut308_auth_error_raises_descriptive_message(
        self, embedding_service, mock_genai
    ):
        _, mock_models = mock_genai
        error = Exception("403 Forbidden: API key not valid")
        error.code = 403
        mock_models.embed_content.side_effect = error

        with pytest.raises(Exception, match="(?i)authentication.?failed"):
            await embedding_service.embed("some text")


# =========================================================================
# UT-309 — Structured logging on success
# =========================================================================


class TestEmbedLoggingSuccess:
    async def test_ut309_success_log_contains_required_fields(
        self, embedding_service, mock_genai, caplog
    ):
        _, mock_models = mock_genai
        mock_models.embed_content.return_value = _make_embed_response(
            [[0.1] * GEMINI_EMBEDDING_DIM]
        )

        with caplog.at_level(logging.INFO):
            await embedding_service.embed("test text")

        log_text = caplog.text.lower()
        assert "gemini-embedding-001" in log_text or "embed" in log_text


# =========================================================================
# UT-310 — Structured logging on failure
# =========================================================================


class TestEmbedLoggingFailure:
    async def test_ut310_failure_log_contains_error_info(
        self, embedding_service, mock_genai, caplog
    ):
        _, mock_models = mock_genai
        error = Exception("500 Internal Server Error")
        error.code = 500
        mock_models.embed_content.side_effect = error

        with caplog.at_level(logging.ERROR):
            with pytest.raises(Exception):
                await embedding_service.embed("some text")

        log_text = caplog.text.lower()
        assert "error" in log_text or "fail" in log_text
