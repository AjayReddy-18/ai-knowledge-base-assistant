from __future__ import annotations

import abc
from uuid import UUID


class VectorSearchServiceInterface(abc.ABC):
    @abc.abstractmethod
    async def store(self, embeddings: list) -> None: ...

    @abc.abstractmethod
    async def delete_by_document(self, document_id: UUID) -> None: ...

    @abc.abstractmethod
    async def search(
        self, query_vector: list[float], top_k: int = 5
    ) -> list[dict]: ...
