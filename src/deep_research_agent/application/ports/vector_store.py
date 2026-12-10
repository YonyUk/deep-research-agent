from __future__ import annotations

from abc import ABC,abstractmethod
from typing import Sequence

from deep_research_agent.application.dtos.document_chunk_record import DocumentChunkRecord
from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.domain.value_objects.source_type import SourceType

class VectorStore(ABC):

    @abstractmethod
    async def insert_bulk(self,records:Sequence[DocumentChunkRecord]) -> int: ...

    @abstractmethod
    async def delete_by_source_url(self,url:str) -> int: ...

    @abstractmethod
    async def nearest(
        self,
        embedding: Sequence[float],
        max_results:int = 5,
        *,
        source_type: str | SourceType | None = None,
        source_urls: Sequence[str] | None = None 
    ) -> Sequence[DocumentChunkMatch]: ...

    @abstractmethod
    async def close(self) -> None: ...

    async def insert(self,record:DocumentChunkRecord) -> None:
        await self.insert_bulk([record])