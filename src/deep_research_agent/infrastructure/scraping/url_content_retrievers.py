from __future__ import annotations

from deep_research_agent.application.ports.url_content_retriever import URLContentRetriever
from deep_research_agent.domain.entities.document import Document

from .web_page_scraper import WebPageScraper

class BaseContentRetriever(URLContentRetriever):

    def __init__(self):
        self._scraper = WebPageScraper()

    async def get_content(self, url: str) -> Document:
        return (await self._scraper.scrape(url)).to_document()
