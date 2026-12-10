from __future__ import annotations

from abc import ABC,abstractmethod
from typing import List

class DocumentEmbeder(ABC):

    @abstractmethod
    async def embed(self,texts:List[str]) -> List[List[float]]: ...