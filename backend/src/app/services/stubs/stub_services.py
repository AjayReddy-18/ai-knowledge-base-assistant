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
    def __init__(self) -> None:
        self._index: list[dict] = []

    async def store(self, embeddings: list) -> None:
        for emb in embeddings:
            self._index.append({
                "document_id": str(emb.document_id),
                "document_filename": f"doc-{emb.document_id}.pdf",
                "chunk_text": emb.chunk_text,
                "chunk_index": emb.chunk_index,
                "token_count": emb.token_count,
            })

    async def delete_by_document(self, document_id: UUID) -> None:
        self._index = [
            e for e in self._index if e["document_id"] != str(document_id)
        ]

    async def search(self, query_vector: list[float], top_k: int = 5) -> list[dict]:
        results = []
        for i, entry in enumerate(self._index[:top_k]):
            results.append({
                "document_id": entry["document_id"],
                "document_filename": entry["document_filename"],
                "chunk_text": entry["chunk_text"],
                "chunk_index": entry["chunk_index"],
                "relevance_score": round(0.95 - i * 0.05, 2),
                "token_count": entry["token_count"],
            })
        return results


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
