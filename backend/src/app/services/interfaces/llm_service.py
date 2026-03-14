from __future__ import annotations

import abc
from collections.abc import AsyncIterator


class LLMServiceInterface(abc.ABC):
    @abc.abstractmethod
    def generate(self, prompt: str) -> AsyncIterator[str]: ...

    @abc.abstractmethod
    async def generate_full(self, prompt: str) -> dict: ...
