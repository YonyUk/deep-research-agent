from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypeVar

from .url_scraping_apify_result import UrlScrapingApifyResult

TResult = TypeVar("TResult", bound=UrlScrapingApifyResult)


class URLScraper[TResult: UrlScrapingApifyResult](ABC):
    @abstractmethod
    async def scrape(self, url: str) -> TResult: ...
