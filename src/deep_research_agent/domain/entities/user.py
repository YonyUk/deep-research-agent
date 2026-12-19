from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from ..value_objects.email import Email


@dataclass(frozen=True)
class User:
    id: UUID
    email: Email
    refresh_token: str | None = None
