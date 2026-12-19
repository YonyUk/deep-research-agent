from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TTLHours:
    value: int

    def __post_init__(self):
        if self.value <= 0:
            raise ValueError("ttl_hours value must be greater than 0")

    def __str__(self) -> str:
        return str(self.value)
