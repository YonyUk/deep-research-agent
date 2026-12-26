from __future__ import annotations

from dataclasses import dataclass

from ..exceptions import EmptyDocumentError
from .base import Base


@dataclass(frozen=True)
class DocumentContent(Base):
    value: str

    def __post_init__(self):
        if not self.value.strip():
            raise EmptyDocumentError(message="Content cannot be empty", url=self.value)
