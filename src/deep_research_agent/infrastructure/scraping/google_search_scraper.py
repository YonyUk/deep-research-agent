from __future__ import annotations

import datetime
from dataclasses import dataclass
from apify_client import ApifyClientAsync

from deep_research_agent.config.apify import apify_settings

from .web_scraper import WebScraper,ScrapingApifyResult

@dataclass(frozen=True)
class GoogleSearchScrapingApifyResult(ScrapingApifyResult):
    pass