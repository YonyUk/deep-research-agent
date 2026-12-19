from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from deep_research_agent.domain.value_objects.ttl_hours import TTLHours
from deep_research_agent.domain.value_objects.url import Url

from .document_chunk_record import DocumentChunkRecord


@dataclass(frozen=True)
class DocumentReplacement:
    source_url: Url
    content_hash: str
    source_type: str
    fetched_at: str
    metadata: dict
    records: Sequence[DocumentChunkRecord]
    ttl_hours: TTLHours | None
