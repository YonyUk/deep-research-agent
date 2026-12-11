from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence

from .document_chunk_record import DocumentChunkRecord

@dataclass(frozen=True)
class DocumentReplacement:
    source_url:str
    content_hash:str
    source_type:str
    fetched_at:str
    metadata:dict
    records:Sequence[DocumentChunkRecord]