from __future__ import annotations

import abc


class EmbeddingServiceInterface(abc.ABC):
    @abc.abstractmethod
    async def embed(self, text: str) -> list[float]: ...

    @abc.abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[list[float]]: ...
