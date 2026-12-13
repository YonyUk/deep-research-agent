from __future__ import annotations

from abc import ABC,abstractmethod

from ..entities.user import User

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
    async def get_by_id(self,user_id:str) -> User | None:
        """
        Gets an user by its id, if no exists returns None

        Args:
            user_id (str):
        
        Returns:
            User | None:
        """
        ...

    @abstractmethod
    async def get_by_email(self,email:str) -> User | None:
        """
        Gets an user by its email, if no exists returns None

        Args:
            email (str):
        
        Returns:
            User | None:
        """
        ...