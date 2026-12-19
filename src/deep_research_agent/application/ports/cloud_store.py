from __future__ import annotations

from abc import ABC, abstractmethod

from ..dtos.cloud_store_response import CloudStoreResponse


class CloudStore(ABC):
    @abstractmethod
    async def store(
        self, filename: str, content: bytes, mime_type: str
    ) -> CloudStoreResponse:
        """
        Stores a file in a cloud store environment

        Args:
            filename (str):
            content (bytes):
            mime_type (str):

        Returns:
            CloudStoreResponse:
        """
        ...
