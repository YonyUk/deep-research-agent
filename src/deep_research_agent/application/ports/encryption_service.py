from __future__ import annotations

from abc import ABC, abstractmethod


class EncryptionService(ABC):

    @abstractmethod
    def encrypt(self,text:str) -> str:
        """
        Encrypts the given text

        Args:
            text (str):
        
        Returns:
            str:
        """

    @abstractmethod
    def decrypt(self,text:str) -> str:
        """
        Decrypts the given text

        Args:
            text (str):
        
        Returns:
            str:
        """
        ...