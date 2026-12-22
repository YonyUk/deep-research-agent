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
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours

from ...exceptions import ScrapingError
from ..web_scraper import ScrapingApifyResult, WebScraper


@dataclass(frozen=True)
class GoogleNewsScrapingApifyResult(ScrapingApifyResult):
    title: str
    source: str  # name of the source eg., The New York Times
    url: str  # real url for this result
    published_at: str
    fetched_at: str = datetime.datetime.now(datetime.UTC).isoformat()

    async def to_document(
        self, retriever: URLContentRetriever | None = None
    ) -> Document:
        doc = await super().to_document(retriever)
        return Document(
            title=doc.title,
            source_type=doc.source_type,
            content=doc.content,
            source_url=doc.source_url,
            description=doc.description,
            fetched_at=doc.fetched_at,
            metadata={"source": self.source, **doc.metadata},
            ttl_hours=TTLHours(value=cache_settings.cache_google_news_document_ttl),
        )


class GoogleNewsScraper(WebScraper[GoogleNewsScrapingApifyResult]):
    def __init__(self):
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.google_news_apify_actor_id

    def _normalize(self, raw_data: dict) -> GoogleNewsScrapingApifyResult:
        return GoogleNewsScrapingApifyResult(
            title=raw_data.get("title", ""),
            source=raw_data.get("source", ""),
            url=raw_data.get(
                "link", raw_data.get("loadedUrl", raw_data.get("rssLink", ""))
            ),
            published_at=raw_data.get("publishedAt", ""),
        )

    async def scrape(
        self, query: str, max_results: int = 100
    ) -> Sequence[GoogleNewsScrapingApifyResult]:

        run_input = {
            "fetchArticleDetails": True,
            "fetchArticlePage": True,
            "language": "US:en",
            "maxItems": max_results,
            "openEndedDateRange": "1y",
            "query": query,
            "topics": [],
            "topicsHashed": [],
        }

        run = await self._client.actor(self._actor_id).call(run_input=run_input)

        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            return [self._normalize(result) async for result in raw_results]
        raise ScrapingError(f"Coludn't get results for query '{query}'")
