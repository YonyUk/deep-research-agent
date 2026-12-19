from __future__ import annotations

from abc import ABC, abstractmethod

from deep_research_agent.domain.entities.document import Document


class URLContentRetriever(ABC):
    @abstractmethod
    async def get_content(self, url: str) -> Document: ...
