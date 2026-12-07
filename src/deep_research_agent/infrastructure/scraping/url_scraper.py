from __future__ import annotations

from abc import ABC,abstractmethod
from typing import Sequence, TypeVar,Generic

from .scraping_apify_result import ScrapingApifyResult

TResult = TypeVar('TResult',bound=ScrapingApifyResult)

class URLScraper(ABC,Generic[TResult]):

    @abstractmethod
    async def scrape(self,url:str) -> TResult: ...