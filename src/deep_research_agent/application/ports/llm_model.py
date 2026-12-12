from __future__ import annotations

from abc import ABC,abstractmethod

from ..dtos.llm_response import LLMResponse
from ..dtos.llm_request import LLMRequest

class LLMModel(ABC):

    @abstractmethod
    async def invoke(self,request:LLMRequest) -> LLMResponse: ...