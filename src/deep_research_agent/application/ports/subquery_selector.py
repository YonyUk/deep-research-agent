from __future__ import annotations

from abc import ABC,abstractmethod
from typing import Sequence

class SubQuerySelector(ABC):

    @abstractmethod
    async def select(
        self,
        query:str,
        sub_queries:Sequence[str],
        max_results:int,
        threshold:float
    ) -> Sequence[str]:
        """
        Gets the top 'max_results' sub-queries that fits with the given query

        Args:
            query (str):
            sub_queries (Sequence[str]):
            max_results (int):
            threshold (float): minimun semantic fit necessary
        
        Returns:
            Sequence[str]:
        """
        ...