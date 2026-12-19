from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Base:
    value: str

    def __str__(self) -> str:
        return self.value
