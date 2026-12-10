from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from deep_research_agent.domain.entities.document import DocumentChunk

@dataclass(frozen=True)
class DocumentChunkRecord(DocumentChunk):
    embedding:Sequence[float]
    
    @classmethod
    def create(cls, *, source_url, source_type, chunk_index, content, embedding,
               metadata: Mapping[str, Any] | None = None) -> DocumentChunkRecord:
        return cls(
            source_url=source_url,
            source_type=source_type,
            chunk_index=chunk_index,
            content=content,
            embedding=embedding,
            metadata=metadata or MappingProxyType({})
        )