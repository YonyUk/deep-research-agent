from __future__ import annotations

from abc import ABC,abstractmethod
from typing import Sequence

from deep_research_agent.domain.entities.document import Document

class ContentRetriever(ABC):

    @abstractmethod
    async def search(self,query:str,max_results:int=100) -> Sequence[Document]:
        raise NotImplementedError()