from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Sequence
from apify_client import ApifyClientAsync

from deep_research_agent.config.apify import apify_settings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.source_type import SourceType

from ..web_scraper import WebScraper,ScrapingApifyResult

from ...exceptions import ScrapingError

@dataclass(frozen=True)
class GoogleNewsScrapingApifyResult(ScrapingApifyResult):
    keyword:str # keyword that activated this article result
    title:str
    source:str # name of the source eg., The New York Times
    author:str
    url:str # real url for this result
    published_at:str
    published_relative:str # time since it was published
    description:str | None = None
    fetched_at:str=datetime.datetime.now(datetime.UTC).isoformat()

    # def to_document(self) -> Document:
    #     return Document(
    #         title=self.title,
    #         source_type=SourceType.NEWS,
    #         source_url=self.url,
    #         content=self.description or '',
    #         fetched_at=self.fetched_at,
    #         metadata={
    #             'published-relative':self.published_relative,
    #             'author':self.author,
    #             'source':self.source,
    #             'keyword':self.keyword
    #         }
    #     )

class GoogleNewsScraper(WebScraper[GoogleNewsScrapingApifyResult]):

    def __init__(self):
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.google_news_apify_actor_id

    def _normalize(self,raw_data:dict) -> GoogleNewsScrapingApifyResult:
        return GoogleNewsScrapingApifyResult(
            keyword=raw_data.get('keyword',''),
            title=raw_data.get('title',''),
            source=raw_data.get('source',''),
            author=raw_data.get('author',''),
            url=raw_data.get('publisherUrl',raw_data.get('url',raw_data.get('sourceUrl',''))),
            published_at=raw_data.get('publishedAt',''),
            published_relative=raw_data.get('publishedRelative',''),
            description=raw_data.get('description')
        )

    async def scrape(self, query: str, max_results: int = 100) -> Sequence[GoogleNewsScrapingApifyResult]:

        run_input = {
            "country": "any",
            "deduplicateAcrossKeywords": True,
            "exactPhrase": False,
            "expandedSearch": False,
            "inTitleOnly": False,
            "includeAuthor": True,
            "keywords": [
                query
            ],
            "language": "en",
            "maxRequestsPerKeyword": 10,
            "maxResults": max_results,
            "resolvePublisherUrls": False,
            "sortBy": "relevance",
            "timeFilter": "month"
        }

        run = await self._client.actor(self._actor_id).call(run_input=run_input)

        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            return [self._normalize(result) async for result in raw_results]
        raise ScrapingError(f"Coludn't get results for query '{query}'")