from __future__ import annotations

from dataclasses import dataclass

from deep_research_agent.application.ports.url_content_retriever import (
    URLContentRetriever,
)
from deep_research_agent.domain.entities.document import Document


@dataclass(frozen=True)
class ScrapingApifyResult:
    url: str

    async def to_document(
        self, retriever: URLContentRetriever | None = None
    ) -> Document:
        if retriever:
            return await retriever.get_content(self.url)
        raise ValueError('"retriever" argument cannot be "None"')
