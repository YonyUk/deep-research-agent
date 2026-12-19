from __future__ import annotations

from abc import ABC,abstractmethod
from collections.abc import Sequence

from deep_research_agent.domain.entities.document import Document


class DataRetriever(ABC):

    @abstractmethod
    async def retrieve(self,query:str) -> Sequence[Document]:
        """
        Retrieve document data

        Args:
            query (str):
        
        Returns:
            Sequence[Document]:
        """
        ...