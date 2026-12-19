from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from deep_research_agent.domain.entities.document import DocumentChunk


@dataclass(frozen=True)
class DocumentChunkMatch(DocumentChunk):
    score: float
    metadata: Mapping[str, Any]

    @classmethod
    def create(
        cls,
        *,
        source_url,
        source_type,
        chunk_index,
        content,
        score,
        metadata: Mapping = MappingProxyType({}),
    ) -> DocumentChunkMatch:
        return cls(
            source_url=source_url,
            source_type=source_type,
            chunk_index=chunk_index,
            content=content,
            score=score,
            metadata=metadata or MappingProxyType({}),
        )
