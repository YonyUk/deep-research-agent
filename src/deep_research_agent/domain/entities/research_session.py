from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from ..value_objects.research_session_status import ResearchSessionStatus


@dataclass(frozen=True)
class ResearchSession:
    session_id: UUID
    user_id: UUID
    status: ResearchSessionStatus
