from __future__ import annotations

from dataclasses import dataclass

@dataclass(frozen=True)
class User:
    id:str
    refresh_token:str