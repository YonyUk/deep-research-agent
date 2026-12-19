from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence

from deep_research_agent.application.ports.data_retriever import DataRetriever
from deep_research_agent.application.ports.url_content_retriever import (
    URLContentRetriever,
)
from deep_research_agent.domain.entities.document import Document

from ..scraping.scraping_apify_result import ScrapingApifyResult
from ..scraping.web_scraper import WebScraper

logger = logging.getLogger(__name__)


class WebDataRetriever(DataRetriever):
    def __init__(
        self,
        web_scrapers: Sequence[tuple[int, WebScraper[ScrapingApifyResult]]],
        url_scraper: URLContentRetriever,
    ) -> None:
        """
        Args:
            web_scrapers (Sequence[tuple[int,WebScraper]]): sequence of tuples (max_results,scraper)
            url_scraper (URLContentRetriever): scraper used for urls directly
        """
        self._scrapers = web_scrapers
        self._url_scraper = url_scraper

    async def retrieve(self, query: str) -> Sequence[Document]:
        jobs = [
            scraper.scrape(query, max_results)
            for max_results, scraper in self._scrapers
        ]
        scrape_results = await asyncio.gather(
            *jobs,
            return_exceptions=True,
        )
        documents = []
        for scrape_result in scrape_results:
            if isinstance(scrape_result, BaseException):
                continue
            for result in scrape_result:
                try:
                    documents.append(await result.to_document(self._url_scraper))
                except Exception as ex:
                    logger.exception(
                        f"An unexpected error has ocurred while getting info of {result.url}",
                        extra={"error_message": str(ex)},
                    )
        return documents
