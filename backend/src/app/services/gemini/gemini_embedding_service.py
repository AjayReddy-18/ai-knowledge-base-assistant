"""Production embedding service backed by the Google Gemini API."""

from __future__ import annotations

import asyncio
import logging
import time

from google import genai

from app.services.interfaces.embedding_service import EmbeddingServiceInterface

logger = logging.getLogger(__name__)

_MODEL = "gemini-embedding-001"
_OUTPUT_DIMENSIONALITY = 768


class GeminiEmbeddingService(EmbeddingServiceInterface):
    def __init__(self, *, api_key: str, model: str = _MODEL) -> None:
        self._client = genai.Client(api_key=api_key)
        self._model = model

    async def embed(self, text: str) -> list[float]:
        if not text or not text.strip():
            raise ValueError("Text must not be empty for embedding.")

        start = time.monotonic()
        try:
            response = await self._client.aio.models.embed_content(
                model=self._model,
                contents=text,
                config={"output_dimensionality": _OUTPUT_DIMENSIONALITY},
            )
            vector = response.embeddings[0].values
            elapsed = time.monotonic() - start
            logger.info(
                "embed ok model=%s dims=%d latency=%.3fs",
                self._model,
                len(vector),
                elapsed,
            )
            return vector
        except Exception as exc:
            elapsed = time.monotonic() - start
            mapped = _map_api_error(exc)
            logger.error(
                "embed error model=%s error=%s latency=%.3fs",
                self._model,
                type(exc).__name__,
                elapsed,
            )
            raise mapped from exc

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        start = time.monotonic()
        try:
            response = await self._client.aio.models.embed_content(
                model=self._model,
                contents=texts,
                config={"output_dimensionality": _OUTPUT_DIMENSIONALITY},
            )
            vectors = [emb.values for emb in response.embeddings]
            elapsed = time.monotonic() - start
            logger.info(
                "embed_batch ok model=%s count=%d latency=%.3fs",
                self._model,
                len(vectors),
                elapsed,
            )
            return vectors
        except Exception as exc:
            elapsed = time.monotonic() - start
            mapped = _map_api_error(exc)
            logger.error(
                "embed_batch error model=%s count=%d error=%s latency=%.3fs",
                self._model,
                len(texts),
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
            "Embedding service rate limited. Please try again later."
        )
    if code == 403 or "403" in msg or "forbidden" in msg.lower():
        return RuntimeError(
            "Authentication failed. Check GEMINI_API_KEY."
        )
    if code in (500, 502, 503) or "500" in msg or "5xx" in msg.lower():
        return RuntimeError("Embedding service unavailable.")

    return exc
