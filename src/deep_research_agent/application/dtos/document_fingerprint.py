from __future__ import annotations

import hashlib
from dataclasses import dataclass

@dataclass(frozen=True)
class DocumentFingerprint:
    source_url:str
    content_hash:str

    @classmethod
    def from_content(cls,source_url:str,content:str) -> DocumentFingerprint:
        return cls(
            source_url=source_url,
            content_hash=hashlib.sha256(content.encode('utf-8')).hexdigest()
        )