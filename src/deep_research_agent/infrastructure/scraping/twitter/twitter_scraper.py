from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass

from apify_client import ApifyClientAsync

from deep_research_agent.application.ports.url_content_retriever import (
    URLContentRetriever,
)
from deep_research_agent.config.apify import apify_settings
from deep_research_agent.config.cache import cache_settings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours
from deep_research_agent.domain.value_objects.url import Url
from deep_research_agent.infrastructure.scraping.url_scraper import URLScraper
from deep_research_agent.infrastructure.scraping.url_scraping_apify_result import UrlScrapingApifyResult

from ...exceptions import ScrapingError
from ..scraping_apify_result import ScrapingApifyResult
from ..web_scraper import WebScraper

@dataclass(frozen=True)
class URLTwitterScrapingApifyResult(UrlScrapingApifyResult):
    twitter_url: str
    text: str
    retweets: int
    views: int
    created_at: str
    language: str
    in_reply_to_username: str
    author: TwitterUserScrapingApifyResult
    fetched_at: str = datetime.datetime.now(datetime.UTC).isoformat()

    def to_document(self) -> Document:
        return Document(
            title="",
            source_type=SourceType.TWITTER,
            content=DocumentContent(value=self.text),
            source_url=Url(value=self.url),
            fetched_at=self.fetched_at,
            metadata={
                "author-username": self.author.username,
                "author-description": self.author.description,
                "language": self.language,
                "views": self.views,
                "retweets": self.retweets,
                "in-reply-to": self.in_reply_to_username,
                "created-at": self.created_at,
            },
            ttl_hours=TTLHours(value=cache_settings.cache_twitter_document_ttl),
        )

@dataclass(frozen=True)
class TwitterUserScrapingApifyResult:
    username: str
    name: str
    url: str
    twitter_url: str
    is_verified: bool
    is_blue_verified: bool
    description: str
    location: str
    followers: int
    status: str
    created_at: str


@dataclass(frozen=True)
class TwitterScrapingApifyResult(ScrapingApifyResult):
    twitter_url: str
    text: str
    retweets: int
    views: int
    created_at: str
    language: str
    in_reply_to_username: str
    author: TwitterUserScrapingApifyResult
    fetched_at: str = datetime.datetime.now(datetime.UTC).isoformat()

    async def to_document(
        self, retriever: URLContentRetriever | None = None
    ) -> Document:
        return Document(
            title="",
            source_type=SourceType.TWITTER,
            content=DocumentContent(value=self.text),
            source_url=Url(value=self.url),
            fetched_at=self.fetched_at,
            metadata={
                "author-username": self.author.username,
                "author-description": self.author.description,
                "language": self.language,
                "views": self.views,
                "retweets": self.retweets,
                "in-reply-to": self.in_reply_to_username,
                "created-at": self.created_at,
            },
            ttl_hours=TTLHours(value=cache_settings.cache_twitter_document_ttl),
        )


class TwitterScraper(WebScraper[TwitterScrapingApifyResult]):
    def __init__(self):
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.twitter_apify_actor_id

    def _normalize_author(self, raw_data: dict) -> TwitterUserScrapingApifyResult:
        return TwitterUserScrapingApifyResult(
            username=raw_data.get("userName", ""),
            name=raw_data.get("name", ""),
            url=raw_data.get("url", ""),
            twitter_url=raw_data.get("twitterUrl", ""),
            is_verified=raw_data.get("isVerified", False),
            is_blue_verified=raw_data.get("isBlueVerified", False),
            description=raw_data.get("description", ""),
            location=raw_data.get("location", ""),
            followers=raw_data.get("followers", 0),
            status=raw_data.get("status", ""),
            created_at=raw_data.get("createdAt", ""),
        )

    def _normalize(self, raw_data: dict) -> TwitterScrapingApifyResult:
        return TwitterScrapingApifyResult(
            url=raw_data.get("url", ""),
            twitter_url=raw_data.get("twitterUrl", ""),
            text=raw_data.get("text", ""),
            retweets=raw_data.get("retweetCount", 0),
            views=raw_data.get("viewCount", 0),
            created_at=raw_data.get("createdAt", ""),
            in_reply_to_username=raw_data.get("inReplyToUsername", ""),
            language=raw_data.get("lang", ""),
            author=self._normalize_author(raw_data.get("author", {})),
        )

    async def scrape(
        self, query: str, max_results: int = 100
    ) -> Sequence[TwitterScrapingApifyResult]:

        run_input = {
            "maxItems": max_results,
            "searchTerms": [query],
            "sort": "Latest",
        }

        run = await self._client.actor(self._actor_id).call(run_input=run_input)
        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            return [self._normalize(result) async for result in raw_results]
        raise ScrapingError(f"Couldn't get results for query '{query}'")

class UrlTwitterScraper(URLScraper[URLTwitterScrapingApifyResult]):

    def __init__(self) -> None:
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.twitter_apify_actor_id

    def _normalize_author(self, raw_data: dict) -> TwitterUserScrapingApifyResult:
        return TwitterUserScrapingApifyResult(
            username=raw_data.get("userName", ""),
            name=raw_data.get("name", ""),
            url=raw_data.get("url", ""),
            twitter_url=raw_data.get("twitterUrl", ""),
            is_verified=raw_data.get("isVerified", False),
            is_blue_verified=raw_data.get("isBlueVerified", False),
            description=raw_data.get("description", ""),
            location=raw_data.get("location", ""),
            followers=raw_data.get("followers", 0),
            status=raw_data.get("status", ""),
            created_at=raw_data.get("createdAt", ""),
        )

    def _normalize(self, raw_data: dict) -> URLTwitterScrapingApifyResult:
        return URLTwitterScrapingApifyResult(
            url=raw_data.get("url", ""),
            twitter_url=raw_data.get("twitterUrl", ""),
            text=raw_data.get("text", ""),
            retweets=raw_data.get("retweetCount", 0),
            views=raw_data.get("viewCount", 0),
            created_at=raw_data.get("createdAt", ""),
            in_reply_to_username=raw_data.get("inReplyToUsername", ""),
            language=raw_data.get("lang", ""),
            author=self._normalize_author(raw_data.get("author", {})),
        )

    async def scrape(self, url: str) -> URLTwitterScrapingApifyResult:

        run_input = {
            "maxItems":1,
            "sort":"Latest",
            "startUrls":[url]
        }

        run = await self._client.actor(self._actor_id).call(run_input=run_input)
        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            return [self._normalize(result) async for result in raw_results][0]
        raise ScrapingError(f"Couldn't get results for url '{url}'")        
