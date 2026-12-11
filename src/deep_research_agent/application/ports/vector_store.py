from __future__ import annotations

from abc import ABC,abstractmethod
from typing import Sequence

from deep_research_agent.application.dtos.document_chunk_record import DocumentChunkRecord
from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.domain.value_objects.source_type import SourceType

from ..dtos.document_replacement import DocumentReplacement
from ..dtos.replacement_outcome import ReplacementOutcome

class VectorStore(ABC):

    @abstractmethod
    async def get_content_hash(self,source_url:str) -> str | None:
        """
        Args:
            source_url (str): the source_url of the document
        
        Returns (str | None): the hash of the cached content of the given 'source_url', or None if not exists 
        """
        ...

    @abstractmethod
    async def replace_document(
        self,
        document:DocumentReplacement
    ) -> ReplacementOutcome:
        """
        Inserts a document or replace it if its content has changed

        Args:
            document (DocumentReplacement):
        
        Returns:
            ReplacementOutcome:
        """
        ...

    @abstractmethod
    async def delete_by_source_url(self,url:str) -> int:
        """
        Deletes all records for the document of the given url

        Args:
            url (str):
        
        Returns:
            int: the number of chunks deleted
        """
        ...

    @abstractmethod
    async def nearest(
        self,
        embedding: Sequence[float],
        max_results:int = 5,
        *,
        source_type: str | SourceType | None = None,
        source_urls: Sequence[str] | None = None 
    ) -> Sequence[DocumentChunkMatch]:
        """
        Gets the document chunks nearest to the embedding

        Args:
            embedding (Sequence[float]): query embedding
            max_results (int): number of results to get
            source_type (str | SourceType | None): the procedence of the document chunk
            source_urls (Sequence[str]): the allowed urls
        
        Returns:
            Sequence[DocumentChunkMatch]: the nearest document chunks
        """
        ...

    @abstractmethod
    async def close(self) -> None: ...