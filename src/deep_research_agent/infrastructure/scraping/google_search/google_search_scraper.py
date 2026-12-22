from __future__ import annotations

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
class GoogleSearchScrapingApifyResult(ScrapingApifyResult):
    position: int
    title: str
    snippet: str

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
            metadata={
                "position": self.position,
                "snippet": self.snippet,
                **doc.metadata,
            },
            ttl_hours=TTLHours(value=cache_settings.cache_web_document_ttl),
        )


class GoogleSearchScraper(WebScraper[GoogleSearchScrapingApifyResult]):
    def __init__(self):
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.google_search_apify_actor_id

    def _normalize(self, raw_data: dict) -> GoogleSearchScrapingApifyResult:
        return GoogleSearchScrapingApifyResult(
            url=raw_data.get("url", ""),
            position=raw_data.get("position", 0),
            snippet=raw_data.get("snippet", ""),
            title=raw_data.get("title", ""),
        )

    async def scrape(
        self, query: str, max_results: int = 100
    ) -> Sequence[GoogleSearchScrapingApifyResult]:

        run_input = {
            "query": query,
            "maxItems": max_results,
            "timeRange": "year",
            "country": "us",
            "proxyCountry": "",
            "language": "en",
            "domain": "google.com",
        }

        run = await self._client.actor(self._actor_id).call(run_input=run_input)
        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            return [self._normalize(result) async for result in raw_results]
        raise ScrapingError(f"Couldn't get results for query '{query}'")
