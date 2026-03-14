from __future__ import annotations

import abc


class StorageServiceInterface(abc.ABC):
    @abc.abstractmethod
    async def store(self, filename: str, content: bytes) -> str: ...

    @abc.abstractmethod
    async def delete(self, path: str) -> None: ...
