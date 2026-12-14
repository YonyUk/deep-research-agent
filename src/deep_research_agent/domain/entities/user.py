from __future__ import annotations

from uuid import UUID
from dataclasses import dataclass

@dataclass(frozen=True)
class User:
    id:UUID
    email:str
    refresh_token:str | None = None