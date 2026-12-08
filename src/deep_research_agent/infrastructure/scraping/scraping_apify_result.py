from __future__ import annotations

from dataclasses import dataclass

from deep_research_agent.domain.entities.document import Document
from deep_research_agent.application.ports.url_content_retriever import URLContentRetriever

@dataclass(frozen=True)
class ScrapingApifyResult:

    url:str

    async def to_document(self,retriever:URLContentRetriever) -> Document:
        return await retriever.get_content(self.url)