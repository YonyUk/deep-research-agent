from __future__ import annotations

from dataclasses import dataclass
from abc import ABC,abstractmethod

from deep_research_agent.domain.entities.document import Document

@dataclass(frozen=True)
class UrlScrapingApifyResult(ABC):
    url:str

    @abstractmethod
    def to_document(self) -> Document: ...