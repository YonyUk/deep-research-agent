from __future__ import annotations

from abc import ABC, abstractmethod


class TextEmbedder(ABC):
    @abstractmethod
    async def embed(self, texts: list[str]) -> list[list[float]]: ...
