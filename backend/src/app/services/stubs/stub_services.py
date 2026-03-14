"""Stub implementations of external service interfaces.

Used when running the app without real external services (local dev, E2E tests).
Each stub returns deterministic canned responses so the ingestion pipeline
can complete successfully.
"""

from __future__ import annotations

from uuid import UUID

EMBEDDING_DIMENSION = 1536


class StubDocumentProcessingService:
    async def parse(self, file_content: bytes) -> dict:
        word_count = max(len(file_content) // 5, 20)
        text = " ".join(f"word{i}" for i in range(word_count))
        return {"text": text, "page_count": max(1, len(file_content) // 1000)}


class StubEmbeddingService:
    async def embed(self, text: str) -> list[float]:
        return [0.1] * EMBEDDING_DIMENSION

    async def embed_batch(self, texts: list[str]) -> list[list[float]]:
        return [[0.1] * EMBEDDING_DIMENSION for _ in texts]


class StubVectorSearchService:
    async def store(self, embeddings: list) -> None:
        pass

    async def delete_by_document(self, document_id: UUID) -> None:
        pass


class StubStorageService:
    async def store(self, filename: str, content: bytes) -> str:
        return f"stub://storage/{filename}"

    async def delete(self, path: str) -> None:
        pass


class StubLLMService:
    def generate(self, prompt: str):
        async def _stream():
            for token in ["Based", " on", " the", " provided", " context,", " here", " is", " the", " answer."]:
                yield token
        return _stream()

    async def generate_full(self, prompt: str) -> dict:
        return {
            "text": "Based on the provided context, here is the answer.",
            "model_id": "stub-llm",
            "prompt_tokens": 50,
            "completion_tokens": 10,
        }
