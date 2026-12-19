from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass

from apify_client import ApifyClientAsync

from deep_research_agent.config.apify import apify_settings
from deep_research_agent.config.cache import cache_settings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours
from deep_research_agent.domain.value_objects.url import Url

from ...exceptions import ScrapingError
from ..scraping_apify_result import ScrapingApifyResult
from ..url_scraper import URLScraper
from ..url_scraping_apify_result import UrlScrapingApifyResult
from ..web_scraper import WebScraper


@dataclass(frozen=True)
class YoutubeScrapingApifyResult(ScrapingApifyResult):
    title: str
    views: int
    date: str
    likes: int
    channel_name: str
    channel_url: str
    subscribers: int
    description: str
    keywords: list[str]
    comments: int
    fetched_at: str = datetime.datetime.now(datetime.UTC).isoformat()


@dataclass(frozen=True)
class YoutubeVideoDetailsScrapingApifyResult:
    title: str
    keywords: list[str]
    description: str
    views: int
    author: str


@dataclass(frozen=True)
class YoutubeTrancriptScrapingApifyResult(UrlScrapingApifyResult):
    text: str
    language: str
    details: YoutubeVideoDetailsScrapingApifyResult
    fetched_at: str = datetime.datetime.now(datetime.UTC).isoformat()

    def to_document(self) -> Document:
        return Document(
            title=self.details.title,
            source_type=SourceType.YOUTUBE,
            content=DocumentContent(value=self.text),
            fetched_at=self.fetched_at,
            source_url=Url(value=self.url),
            description=self.details.description,
            metadata={
                "keywords": self.details.keywords,
                "views": self.details.views,
                "author": self.details.author,
            },
            ttl_hours=TTLHours(value=cache_settings.cache_youtube_document_ttl),
        )


class YoutubeScraper(WebScraper[YoutubeScrapingApifyResult]):
    def __init__(self) -> None:
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.youtube_search_apify_actor_id

    def _normalize(self, raw_data: dict) -> YoutubeScrapingApifyResult:
        return YoutubeScrapingApifyResult(
            url=raw_data.get("url", ""),
            title=raw_data.get("title", ""),
            views=raw_data.get("viewCount", 0),
            date=raw_data.get("date", ""),
            likes=raw_data.get("likes", 0),
            channel_name=raw_data.get("channelName", ""),
            channel_url=raw_data.get("channelUrl", ""),
            subscribers=raw_data.get("numberOfSubscribers", 0),
            description=raw_data.get("description", ""),
            keywords=raw_data.get("keywords", []),
            comments=raw_data.get("commentsCount", 0),
        )

    async def scrape(
        self, query: str, max_results: int = 100
    ) -> Sequence[YoutubeScrapingApifyResult]:

        run_input = {
            "maxResults": max_results,
            "proxyConfiguration": {"useApifyProxy": True},
            "searchQueries": [query],
            "sortingOrder": "relevance",
        }

        run = await self._client.actor(self._actor_id).call(run_input=run_input)
        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            return [self._normalize(result) async for result in raw_results]
        raise ScrapingError(f"Couldn't get results for query '{query}'")


class UrlYoutubeScraper(URLScraper[YoutubeTrancriptScrapingApifyResult]):
    def __init__(self) -> None:
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.youtube_transcript_apify_actor_id

    def _normalize_details(
        self, raw_data: dict
    ) -> YoutubeVideoDetailsScrapingApifyResult:
        return YoutubeVideoDetailsScrapingApifyResult(
            title=raw_data.get("title", ""),
            keywords=raw_data.get("keywords", []),
            description=raw_data.get("shortDescription", ""),
            views=raw_data.get("viewCount", 0),
            author=raw_data.get("author", ""),
        )

    def _normalize(self, raw_data: dict) -> YoutubeTrancriptScrapingApifyResult:
        return YoutubeTrancriptScrapingApifyResult(
            url=raw_data.get("videoUrl", ""),
            text=raw_data.get("transcript", ""),
            language=raw_data.get("language", raw_data.get("languageCode", "")),
            details=self._normalize_details(raw_data.get("videoDetails", {})),
        )

    async def scrape(self, url: str) -> YoutubeTrancriptScrapingApifyResult:

        run_input = {"outputFormat": "text", "urls": [{"url": url}]}

        run = await self._client.actor(self._actor_id).call(run_input=run_input)
        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            return [self._normalize(result) async for result in raw_results][0]  # noqa: RUF015
        raise ScrapingError(f"Couldn't get result for url '{url}'")
