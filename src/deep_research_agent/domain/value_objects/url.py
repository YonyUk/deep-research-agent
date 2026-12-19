from __future__ import annotations

from dataclasses import dataclass

from validators import ValidationError, url

from .base import Base


@dataclass(frozen=True)
class Url(Base):
    value: str

    def __post_init__(self):
        try:
            if not url(self.value):
                raise ValueError(f"Url {self.value} not valid")
        except ValidationError as ex:
            raise ValueError(f"Unexpected error validation: {ex}")
