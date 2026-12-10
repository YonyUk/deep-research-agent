from __future__ import annotations

from abc import ABC,abstractmethod
from typing import Sequence

class TextSplitter(ABC):

    @abstractmethod
    def split(self,text:str) -> Sequence[str]: ...