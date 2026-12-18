from __future__ import annotations

from deep_research_agent.application.ports.url_content_retriever import (
    URLContentRetriever,
)
from deep_research_agent.domain.entities.document import Document

from .reddit.reddit_scraper import UrlRedditScraper
from .web_page_scraper import WebPageScraper
from .youtube.youtube_scraper import UrlYoutubeScraper


class BaseContentRetriever(URLContentRetriever):

    def __init__(self):
        self._web_page_scraper = WebPageScraper()
        self._youtube_scraper = UrlYoutubeScraper()
        self._reddit_scraper = UrlRedditScraper()

    async def get_content(self, url: str) -> Document:
        if url.startswith('https://www.youtube.com/'):
            return (await self._youtube_scraper.scrape(url)).to_document()
        if url.startswith('https://www.reddit.com/'):
            return await (await self._reddit_scraper.scrape(url)).to_document()
        return (await self._web_page_scraper.scrape(url)).to_document()
