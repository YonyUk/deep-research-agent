from __future__ import annotations

from abc import ABC,abstractmethod
from uuid import UUID

class Agent(ABC):

    @abstractmethod
    async def invoke(self,session_id:UUID,query:str) -> None:
        """
        Starts a session

        Args:
            session_id (UUID):
            query (str):
        """