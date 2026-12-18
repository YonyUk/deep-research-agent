from __future__ import annotations

from abc import ABC, abstractmethod
from uuid import UUID

from ..entities.user import User
from ..value_objects.email import Email


class UserRepository(ABC):

    @abstractmethod
    async def save(self,user:User) -> None:
        """
        Save a new user

        Args:
            user (User):
        """
        ...
    
    @abstractmethod
    async def delete(self,user_id:UUID) -> None:
        """
        Delets a user by its id

        Args:
            user_id (str):
        """

    @abstractmethod
    async def get_by_id(self,user_id:UUID) -> User | None:
        """
        Gets an user by its id, if no exists returns None

        Args:
            user_id (str):
        
        Returns:
            User | None:
        """
        ...

    @abstractmethod
    async def get_by_email(self,email:Email) -> User | None:
        """
        Gets an user by its email, if no exists returns None

        Args:
            email (str):
        
        Returns:
            User | None:
        """
        ...