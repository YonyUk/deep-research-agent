from __future__ import annotations

from abc import ABC,abstractmethod

from deep_research_agent.domain.entities.document import Document
from ..dtos.cached_document import CachedDocument

class DocumentCache(ABC):

    @abstractmethod
    async def get(self,url:str) -> CachedDocument | None:
        """
        Returns a document in the cache or None if no exists

        Args:
            url (str):
        
        Returns:
            CachedDocument | None:
        """
        ...

    @abstractmethod
    async def put(self,document:Document,ttl_seconds:int=86400) -> None:
        """
        Save a document in cache
        """
        ...