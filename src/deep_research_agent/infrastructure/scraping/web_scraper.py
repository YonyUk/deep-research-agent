from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Sequence
from typing import TypeVar

from .scraping_apify_result import ScrapingApifyResult

TResult = TypeVar("TResult", bound=ScrapingApifyResult)


class WebScraper[TResult: ScrapingApifyResult](ABC):
    @abstractmethod
    async def scrape(self, query: str, max_results: int = 100) -> Sequence[TResult]: ...
