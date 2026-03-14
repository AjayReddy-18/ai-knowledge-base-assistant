"""Production LLM service backed by the Google Gemini API."""

from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import AsyncIterator

from google import genai

from app.services.interfaces.llm_service import LLMServiceInterface

logger = logging.getLogger(__name__)

_MODEL = "gemini-2.0-flash"


class GeminiLLMService(LLMServiceInterface):
    def __init__(
        self,
        *,
        api_key: str,
        model: str = _MODEL,
        temperature: float = 0.3,
        max_output_tokens: int = 2048,
    ) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._config = {
            "temperature": temperature,
            "max_output_tokens": max_output_tokens,
        }

    def generate(self, prompt: str) -> AsyncIterator[str]:
        return self._stream(prompt)

    async def _stream(self, prompt: str) -> AsyncIterator[str]:
        start = time.monotonic()
        stream = await self._client.aio.models.generate_content_stream(
            model=self._model,
            contents=prompt,
            config=self._config,
        )
        async for chunk in stream:
            yield chunk.text
        elapsed = time.monotonic() - start
        logger.info(
            "generate stream ok model=%s latency=%.3fs",
            self._model,
            elapsed,
        )

    async def generate_full(self, prompt: str) -> dict:
        start = time.monotonic()
        try:
            response = await self._client.aio.models.generate_content(
                model=self._model,
                contents=prompt,
                config=self._config,
            )
            elapsed = time.monotonic() - start
            result = {
                "text": response.text,
                "model_id": self._model,
                "prompt_tokens": response.usage_metadata.prompt_token_count,
                "completion_tokens": response.usage_metadata.candidates_token_count,
            }
            logger.info(
                "generate_full ok model=%s prompt_tokens=%d completion_tokens=%d latency=%.3fs",
                self._model,
                result["prompt_tokens"],
                result["completion_tokens"],
                elapsed,
            )
            return result
        except Exception as exc:
            elapsed = time.monotonic() - start
            mapped = _map_api_error(exc)
            logger.error(
                "generate_full error model=%s error=%s latency=%.3fs",
                self._model,
                type(exc).__name__,
                elapsed,
            )
            raise mapped from exc


def _map_api_error(exc: Exception) -> Exception:
    """Translate google-genai exceptions into descriptive service errors."""
    if isinstance(exc, asyncio.TimeoutError):
        return exc

    code = getattr(exc, "code", None)
    msg = str(exc)

    if code == 429 or "429" in msg:
        return RuntimeError(
            "LLM service rate limited. Please try again later."
        )
    if code == 403 or "403" in msg or "forbidden" in msg.lower():
        return RuntimeError("Authentication failed. Check GEMINI_API_KEY.")
    if code in (500, 502, 503) or "500" in msg or "5xx" in msg.lower():
        return RuntimeError("LLM service unavailable.")

    return exc
