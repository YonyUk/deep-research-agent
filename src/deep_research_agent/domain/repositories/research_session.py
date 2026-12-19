from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from ..entities.research_session import ResearchSession
from ..value_objects.research_session_status import ResearchSessionStatus


class ResearchSessionRepository(ABC):
    @abstractmethod
    async def save(self, session: ResearchSession) -> None:
        """
        Save a session

        Args:
            session (ResearchSession):
        """
        ...

    @abstractmethod
    async def get_session(self, session_id: UUID) -> ResearchSession | None:
        """
        Gets a session by its id

        Args:
            session_id (UUID):

        Returns:
            ResearchSession | None:
        """
        ...

    @abstractmethod
    async def update_session_status(
        self, session_id: UUID, status: ResearchSessionStatus
    ) -> None:
        """
        Updates the status of the session

        Args:
            session_id (UUID):
            status (ResearchSessionStatus):
        """

    @abstractmethod
    async def delete_session(self, session_id: UUID) -> None:
        """
        Deletes a session

        Args:
            session_id (UUID):
        """
