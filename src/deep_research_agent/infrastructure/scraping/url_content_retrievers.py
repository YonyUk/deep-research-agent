from __future__ import annotations

from deep_research_agent.application.ports.url_content_retriever import (
    URLContentRetriever,
)
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.infrastructure.scraping.twitter.twitter_scraper import (
    UrlTwitterScraper,
)

from .reddit.reddit_scraper import UrlRedditScraper
from .web_page_scraper import WebPageScraper
from .youtube.youtube_scraper import UrlYoutubeScraper

class BaseURLContentRetriever(URLContentRetriever):
    """
    Base implementation for URLContentRetriever adapter

    The `get_content` method invoke to `self._scrape` first with a fallback to
    the basic web scraper if no document is returned
    """

    def __init__(self):
        self._web_page_scraper = WebPageScraper()

    async def _scrape(self,url:str) -> Document | None:
        return None
    
    async def get_content(self, url: str) -> Document:
        doc = await self._scrape(url)
        if doc is not None:
            return doc
        return (await self._web_page_scraper.scrape(url)).to_document()
         
class YoutubeURLContentRetriever(BaseURLContentRetriever):
    """
    Extension for BaseURLContentRetriever

    Contains an scraper for Youtube urls
    """

    def __init__(self) -> None:
        super().__init__()
        self._youtube_scraper = UrlYoutubeScraper()

    async def _scrape(self, url: str) -> Document | None:
        if url.startswith("https://www.youtube.com/"):
            return (await self._youtube_scraper.scrape(url)).to_document()
        return None

class RedditURLContentRetriever(BaseURLContentRetriever):
    """
    Extension for BaseURLContentRetriever

    Contains an scraper for Reddit urls
    """

    def __init__(self):
        super().__init__()
        self._reddit_scraper = UrlRedditScraper()
    
    async def _scrape(self, url: str) -> Document | None:
        if url.startswith("https://www.reddit.com/"):
            return await (await self._reddit_scraper.scrape(url)).to_document()
        return None

class TwitterURLContentRetriever(BaseURLContentRetriever):
    """
    Extension for BaseURLContentRetriever

    Contains an scraper for Twitter urls
    """

    def __init__(self):
        super().__init__()
        self._twitter_scraper = UrlTwitterScraper()

    async def _scrape(self, url: str) -> Document | None:
        if url.startswith(("https://x.com/", "https://twitter.com/")):
            return (await self._twitter_scraper.scrape(url)).to_document()
        return None

class YRTMixedURLContentRetriever(BaseURLContentRetriever):
    """
    Extension for BaseURLContentRetriever

    Contains an scraper for Youtube, Reddit and Twitter urls
    """

    def __init__(self):
        super().__init__()
        self._twitter_scraper = UrlTwitterScraper()
        self._reddit_scraper = UrlRedditScraper()
        self._youtube_scraper = UrlYoutubeScraper()

    async def _scrape(self, url: str) -> Document | None:
        if url.startswith("https://www.youtube.com/"):
            return (await self._youtube_scraper.scrape(url)).to_document()
        if url.startswith(("https://x.com/", "https://twitter.com/")):
            return (await self._twitter_scraper.scrape(url)).to_document()
        if url.startswith("https://www.reddit.com/"):
            return await (await self._reddit_scraper.scrape(url)).to_document()
        return None