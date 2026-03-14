from __future__ import annotations

import abc


class DocumentProcessingServiceInterface(abc.ABC):
    @abc.abstractmethod
    async def parse(self, file_content: bytes) -> dict: ...
