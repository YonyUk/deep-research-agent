from __future__ import annotations

from abc import ABC,abstractmethod
from typing import Iterable

from .scraped_document import ScrapedDocument

class Scraper(ABC):

    @abstractmethod
    def scrape(self,query:str,max_results:int=100) -> Iterable[ScrapedDocument]:
        raise NotImplementedError()