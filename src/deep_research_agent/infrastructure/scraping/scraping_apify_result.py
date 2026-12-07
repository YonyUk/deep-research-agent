from __future__ import annotations

from abc import ABC,abstractmethod

from deep_research_agent.domain.entities.document import Document

class ScrapingApifyResult(ABC):

    @abstractmethod
    def to_document(self) -> Document: ...