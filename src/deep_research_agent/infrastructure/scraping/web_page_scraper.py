from __future__ import annotations

import datetime
from dataclasses import dataclass

from apify_client import ApifyClientAsync

from deep_research_agent.config.apify import apify_settings
from deep_research_agent.config.cache import cache_settings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours
from deep_research_agent.domain.value_objects.url import Url

from ..exceptions import ScrapingError
from .url_scraper import URLScraper
from .url_scraping_apify_result import UrlScrapingApifyResult


@dataclass(frozen=True)
class URLMetaDataScrapingApifyResult:
    title: str | None
    description: str | None
    author: str | None
    keywords: str | None
    language: str | None


@dataclass(frozen=True)
class PageScrapingApifyResult(UrlScrapingApifyResult):
    url: str
    metadata: URLMetaDataScrapingApifyResult
    markdown: str
    links: list[str]
    fetched_at: str = datetime.datetime.now(datetime.UTC).isoformat()

    def to_document(self) -> Document:
        return Document(
            title=self.metadata.title or "",
            source_type=SourceType.WEB,
            source_url=Url(value=self.url),
            description=self.metadata.description,
            content=DocumentContent(value=self.markdown),
            fetched_at=self.fetched_at,
            metadata={
                "author": self.metadata.author,
                "keywords": self.metadata.keywords,
                "related_urls": self.links,
            },
            ttl_hours=TTLHours(value=cache_settings.cache_web_document_ttl),
        )


class WebPageScraper(URLScraper[PageScrapingApifyResult]):
    def __init__(self) -> None:
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.web_fetcher_apify_actor_id

    def _normalize_metadata(self, raw_data: dict) -> URLMetaDataScrapingApifyResult:
        return URLMetaDataScrapingApifyResult(
            title=raw_data.get("title"),
            description=raw_data.get("description"),
            author=raw_data.get("author"),
            keywords=raw_data.get("keywords"),
            language=raw_data.get("languageCode"),
        )

    def _normalize(self, raw_data: dict) -> PageScrapingApifyResult:
        return PageScrapingApifyResult(
            url=raw_data.get("url", ""),
            metadata=self._normalize_metadata(raw_data.get("metadata", {})),
            markdown=raw_data.get("markdown", ""),
            links=raw_data.get("links", []),
        )

    async def scrape(self, url: str) -> PageScrapingApifyResult:

        run_input = {"formats": ["markdown", "links"], "url": url}

        run = await self._client.actor(self._actor_id).call(run_input=run_input)
        if run:
            dataset_id = run.default_dataset_id
            results = [
                result
                async for result in self._client.dataset(dataset_id).iterate_items()
            ]
            if results:
                return self._normalize(results[0])

        raise ScrapingError(f"Couldn't get content from {url}")
