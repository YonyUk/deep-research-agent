from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Any, Mapping, Sequence

from ..value_objects.source_type import SourceType

@dataclass(frozen=True)
class Document:
    # title of the document
    title:str
    # source type of the document
    source_type:SourceType
    content:str
    fetched_at:str
    # url of the source
    source_url:str
    metadata:dict
    snippet:str | None = None
    description:str | None = None

    def __pos_init__(self):
        if not self.content.strip():
            raise ValueError("Document content can't be empty")
        if not self.source_url.startswith(('https://','http://')):
            raise ValueError(f'Invalid source_url: {self.source_url}')

@dataclass(frozen=True)
class DocumentChunk:
    source_url:str
    source_type:str
    chunk_index:int
    content:str
    metadata:Mapping[str,Any]