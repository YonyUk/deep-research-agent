from __future__ import annotations

import datetime
from dataclasses import dataclass
from typing import Sequence
from apify_client import ApifyClientAsync

from deep_research_agent.config.apify import apify_settings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.source_type import SourceType

from .scraper import Scraper
from .scraping_apify_result import ScrapingApifyResult

@dataclass(frozen=True)
class WebMetaDataScrapingApifyResult:
    title:str | None
    description:str | None
    author:str | None
    keywords:str | None
    language:str | None

@dataclass(frozen=True)
class WebScrapingApifyResult(ScrapingApifyResult):
    url:str
    metadata:WebMetaDataScrapingApifyResult
    markdown:str
    fetched_at:str

    def to_document(self) -> Document:
        return Document(
            title=self.metadata.title or '',
            source_type=SourceType.WEB,
            source_url=self.url,
            snippet=self.metadata.description,
            description=self.metadata.description,
            content=self.markdown,
            fetched_at=self.fetched_at
        )

class WebScraper(Scraper[WebScrapingApifyResult]):

    def __init__(self) -> None:
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.web_fetcher_apify_actor_id


    def _normalize_metadata(self,raw_data:dict) -> WebMetaDataScrapingApifyResult:
        return WebMetaDataScrapingApifyResult(
            title=raw_data.get('title'),
            description=raw_data.get('description'),
            author=raw_data.get('author'),
            keywords=raw_data.get('keywords'),
            language=raw_data.get('languageCode')
        )

    def _normalize(self,raw_data:dict) -> WebScrapingApifyResult:
        return WebScrapingApifyResult(
            url=raw_data.get('url',''),
            metadata=self._normalize_metadata(raw_data.get('metadata',{})),
            markdown=raw_data.get('markdown',''),
            fetched_at=datetime.datetime.now(datetime.UTC).isoformat()
        )
    
    async def scrape(self, query: str, max_results: int = 100) -> Sequence[WebScrapingApifyResult]:

        if not query.startswith(('http://','https://')):
            raise ValueError('query must be a valid url')
        
        run_input = {
            'formats':['markdown'],
            'url':query
        }

        run = await self._client.actor(self._actor_id).call(run_input=run_input)
        if run:
            dataset_id = run.default_dataset_id
            return [self._normalize(result) async for result in self._client.dataset(dataset_id).iterate_items()]
        return []