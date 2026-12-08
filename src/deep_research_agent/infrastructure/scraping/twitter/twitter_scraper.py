from __future__ import annotations

import datetime
from dataclasses import dataclass
from apify_client import ApifyClientAsync

from deep_research_agent.application.ports.url_content_retriever import URLContentRetriever
from deep_research_agent.config.apify import apify_settings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.source_type import SourceType

from ..scraping_apify_result import ScrapingApifyResult
from ..web_scraper import WebScraper

@dataclass(frozen=True)
class TwitterUserScrapingApifyResult:
    username:str
    name:str
    url:str
    twitter_url:str
    is_verified:bool
    is_blue_verified:bool
    description:str
    location:str
    followers:int
    status:str
    created_at:str

@dataclass(frozen=True)
class TwitterScrapingApifyResult(ScrapingApifyResult):
    twitter_url:str
    text:str
    retweets:int
    views:int
    created_at:str
    language:str
    in_reply_to_username:str
    author:TwitterUserScrapingApifyResult
    fetched_at:str=datetime.datetime.now(datetime.UTC).isoformat()

    async def to_document(self, retriever: URLContentRetriever | None = None) -> Document:
        return Document(
            title='',
            source_type=SourceType.TWITTER,
            content=self.text,
            source_url=self.url,
            fetched_at=self.fetched_at,
            metadata={
                "author-username":self.author.username,
                "author-description":self.author.description,
                "language":self.language,
                "views":self.views,
                "retweets":self.retweets,
                "in-reply-to":self.in_reply_to_username,
                "created-at":self.created_at
            }
        )

class TwitterScraper(WebScraper[TwitterScrapingApifyResult]):

    def __init__(self):
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.twitter_apify_actor_id