from __future__ import annotations

from abc import ABC,abstractmethod

from ..dtos.llm_response import LLMResponse
from ..dtos.llm_request import LLMRequest

class LLMModel(ABC):

    @abstractmethod
    async def invoke(self,request:LLMRequest) -> LLMResponse: ...

    @abstractmethod
    async def close(self) -> None: ...

    async def __aenter__(self) -> LLMModel:
        return self

    async def __aexit__(self,*exc) -> None:
        await self.close()