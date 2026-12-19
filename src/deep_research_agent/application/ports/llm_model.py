from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Self

from ..dtos.llm_request import LLMRequest
from ..dtos.llm_response import LLMResponse


class LLMModel(ABC):
    @abstractmethod
    async def invoke(self, request: LLMRequest) -> LLMResponse: ...

    @abstractmethod
    async def close(self) -> None: ...

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *exc) -> None:
        await self.close()
