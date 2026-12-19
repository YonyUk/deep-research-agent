from __future__ import annotations

from dataclasses import dataclass

from .base import Base


@dataclass(frozen=True)
class DocumentContent(Base):
    value: str

    def __post_init__(self):
        if not self.value.strip():
            raise ValueError("Content cannot be empty")
