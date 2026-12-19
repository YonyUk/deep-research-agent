from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from deep_research_agent.domain.entities.document import DocumentChunk


@dataclass(frozen=True)
class DocumentChunkRecord(DocumentChunk):
    embedding: Sequence[float]

    @classmethod
    def create(
        cls, *, source_url, source_type, chunk_index, content, embedding
    ) -> DocumentChunkRecord:
        return cls(
            source_url=source_url,
            source_type=source_type,
            chunk_index=chunk_index,
            content=content,
            embedding=embedding,
        )
