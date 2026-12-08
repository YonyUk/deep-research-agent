from __future__ import annotations

from abc import ABC,abstractmethod
from typing import Sequence, TypeVar,Generic

from .url_scraping_apify_result import UrlScrapingApifyResult

TResult = TypeVar('TResult',bound=UrlScrapingApifyResult)

class URLScraper(ABC,Generic[TResult]):

    @abstractmethod
    async def scrape(self,url:str) -> TResult: ...