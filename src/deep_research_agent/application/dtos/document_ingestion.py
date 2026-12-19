from __future__ import annotations

import hashlib
from dataclasses import dataclass

from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours
from deep_research_agent.domain.value_objects.url import Url


@dataclass(frozen=True)
class DocumentIngestion(Document):
    content_hash: str = ""
    """Must be calculated using SHA256"""

    @classmethod
    def from_content(
        cls,
        title: str,
        source_type: str,
        source_url: str,
        content: str,
        fetched_at: str,
        metadata: dict,
        ttl_hours: TTLHours,
    ) -> DocumentIngestion:
        return cls(
            source_url=Url(value=source_url),
            title=title,
            source_type=SourceType[source_type],
            content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
            fetched_at=fetched_at,
            content=DocumentContent(value=content),
            metadata={**metadata},
            ttl_hours=ttl_hours,
        )
