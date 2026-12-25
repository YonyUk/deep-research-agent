from __future__ import annotations

from dataclasses import dataclass

from ..value_objects.document_content import DocumentContent
from ..value_objects.source_type import SourceType
from ..value_objects.ttl_hours import TTLHours
from ..value_objects.url import Url


@dataclass(frozen=True)
class Document:
    # title of the document
    title: str
    # source type of the document
    source_type: SourceType
    content: DocumentContent
    fetched_at: str
    # url of the source
    source_url: Url
    metadata: dict
    snippet: str | None = None
    description: str | None = None
    ttl_hours: TTLHours | None = None


@dataclass(frozen=True)
class DocumentChunk:
    source_url: str
    source_type: str
    chunk_index: int
    content: str
