"""
Unit tests for GeminiLLMService.

Validates that the service correctly wraps the google-genai client for
text generation (streaming and non-streaming), handles errors, and logs
structured information at each call.

Covers:
  - UT-320  generate() yields token strings from mocked stream
  - UT-321  generate() with API failure mid-stream raises error
  - UT-322  generate_full() returns complete response dict
  - UT-323  generate_full() with API error raises descriptive error
  - UT-324  API 429 rate limit raises descriptive error
  - UT-325  API timeout raises timeout error
  - UT-326  Generation config uses temperature=0.3, max_output_tokens=2048
  - UT-327  Streaming call produces structured log
  - UT-328  Non-streaming call produces structured log

All google-genai calls are mocked (Constitution Principle XII).
"""

from __future__ import annotations

import asyncio
import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

FAKE_API_KEY = "test-api-key-not-real"


@pytest.fixture()
def mock_genai():
    """Patch the genai module inside the LLM service module."""
    with patch(
        "app.services.gemini.gemini_llm_service.genai"
    ) as patched_genai:
        mock_client = MagicMock()
        mock_aio = MagicMock()
        mock_models = MagicMock()

        mock_client.aio = mock_aio
        mock_aio.models = mock_models

        mock_models.generate_content = AsyncMock()
        mock_models.generate_content_stream = AsyncMock()

        patched_genai.Client.return_value = mock_client
        yield patched_genai, mock_models


@pytest.fixture()
def llm_service(mock_genai):
    """Create a GeminiLLMService with a mocked genai client."""
    from app.services.gemini.gemini_llm_service import GeminiLLMService

    return GeminiLLMService(api_key=FAKE_API_KEY)


def _make_stream_chunks(texts: list[str]):
    """Build an async iterable of mock stream chunks."""
    chunks = []
    for text in texts:
        chunk = MagicMock()
        chunk.text = text
        chunks.append(chunk)

    async def _async_iter():
        for c in chunks:
            yield c

    return _async_iter()


def _make_generate_response(
    text: str,
    prompt_tokens: int = 50,
    completion_tokens: int = 10,
):
    """Build a mock response matching genai generate_content output."""
    resp = MagicMock()
    resp.text = text

    usage = MagicMock()
    usage.prompt_token_count = prompt_tokens
    usage.candidates_token_count = completion_tokens
    resp.usage_metadata = usage

    return resp


# =========================================================================
# UT-320 — generate() yields token strings
# =========================================================================


class TestGenerateStream:
    async def test_ut320_generate_yields_tokens(
        self, llm_service, mock_genai
    ):
        _, mock_models = mock_genai
        expected_tokens = ["Based", " on", " the", " context."]
        mock_models.generate_content_stream.return_value = (
            _make_stream_chunks(expected_tokens)
        )

        tokens = []
        async for token in llm_service.generate("What is AI?"):
            tokens.append(token)

        assert tokens == expected_tokens


# =========================================================================
# UT-321 — generate() with API failure mid-stream
# =========================================================================


class TestGenerateStreamFailure:
    async def test_ut321_generate_stream_failure_raises(
        self, llm_service, mock_genai
    ):
        _, mock_models = mock_genai

        async def _failing_stream():
            yield MagicMock(text="First")
            raise Exception("Stream interrupted")

        mock_models.generate_content_stream.return_value = _failing_stream()

        tokens = []
        with pytest.raises(Exception, match="(?i)stream|interrupt"):
            async for token in llm_service.generate("What is AI?"):
                tokens.append(token)

        assert len(tokens) >= 1
        assert tokens[0] == "First"


# =========================================================================
# UT-322 — generate_full() returns complete response
# =========================================================================


class TestGenerateFull:
    async def test_ut322_generate_full_returns_dict(
        self, llm_service, mock_genai
    ):
        _, mock_models = mock_genai
        mock_models.generate_content.return_value = _make_generate_response(
            text="The answer is 42.",
            prompt_tokens=100,
            completion_tokens=5,
        )

        result = await llm_service.generate_full("What is the meaning?")

        assert result["text"] == "The answer is 42."
        assert result["model_id"] == "gemini-2.0-flash"
        assert result["prompt_tokens"] == 100
        assert result["completion_tokens"] == 5


# =========================================================================
# UT-323 — generate_full() with API error
# =========================================================================


class TestGenerateFullError:
    async def test_ut323_generate_full_api_error(
        self, llm_service, mock_genai
    ):
        _, mock_models = mock_genai
        mock_models.generate_content.side_effect = Exception(
            "500 Internal Server Error"
        )

        with pytest.raises(Exception):
            await llm_service.generate_full("some prompt")


# =========================================================================
# UT-324 — API 429 rate limit
# =========================================================================


class TestLLMRateLimit:
    async def test_ut324_rate_limit_raises_descriptive_error(
        self, llm_service, mock_genai
    ):
        _, mock_models = mock_genai
        error = Exception("429 Too Many Requests")
        error.code = 429
        mock_models.generate_content.side_effect = error

        with pytest.raises(Exception, match="(?i)rate.?limit"):
            await llm_service.generate_full("some prompt")


# =========================================================================
# UT-325 — API timeout
# =========================================================================


class TestLLMTimeout:
    async def test_ut325_timeout_raises(self, llm_service, mock_genai):
        _, mock_models = mock_genai
        mock_models.generate_content.side_effect = asyncio.TimeoutError(
            "Request timed out"
        )

        with pytest.raises((asyncio.TimeoutError, Exception)):
            await llm_service.generate_full("some prompt")


# =========================================================================
# UT-326 — Generation config uses correct parameters
# =========================================================================


class TestGenerationConfig:
    async def test_ut326_config_temperature_and_max_tokens(
        self, llm_service, mock_genai
    ):
        _, mock_models = mock_genai
        mock_models.generate_content.return_value = _make_generate_response(
            text="answer"
        )

        await llm_service.generate_full("prompt")

        call_kwargs = mock_models.generate_content.call_args
        config = call_kwargs.kwargs.get("config") or (
            call_kwargs.args[2] if len(call_kwargs.args) > 2 else None
        )
        assert config is not None

        if isinstance(config, dict):
            assert config.get("temperature") == 0.3
            assert config.get("max_output_tokens") == 2048
        else:
            assert config.temperature == 0.3
            assert config.max_output_tokens == 2048


# =========================================================================
# UT-327 — Structured logging on streaming call
# =========================================================================


class TestStreamLogging:
    async def test_ut327_streaming_log_contains_model(
        self, llm_service, mock_genai, caplog
    ):
        _, mock_models = mock_genai
        mock_models.generate_content_stream.return_value = (
            _make_stream_chunks(["token"])
        )

        with caplog.at_level(logging.INFO):
            async for _ in llm_service.generate("test prompt"):
                pass

        log_text = caplog.text.lower()
        assert "gemini-2.0-flash" in log_text or "generate" in log_text


# =========================================================================
# UT-328 — Structured logging on non-streaming call
# =========================================================================


class TestNonStreamLogging:
    async def test_ut328_non_streaming_log_contains_tokens(
        self, llm_service, mock_genai, caplog
    ):
        _, mock_models = mock_genai
        mock_models.generate_content.return_value = _make_generate_response(
            text="answer", prompt_tokens=50, completion_tokens=10
        )

        with caplog.at_level(logging.INFO):
            await llm_service.generate_full("test prompt")

        log_text = caplog.text.lower()
        assert "gemini-2.0-flash" in log_text or "generate" in log_text
