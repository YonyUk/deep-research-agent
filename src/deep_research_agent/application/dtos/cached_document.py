from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class CachedDocument:
    content: str
    source_type: str
    content_hash: str
