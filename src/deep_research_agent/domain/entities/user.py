from __future__ import annotations

from uuid import UUID
from dataclasses import dataclass
from ..value_objects.email import Email

@dataclass(frozen=True)
class User:
    id:UUID
    email:Email
    refresh_token:str | None = None