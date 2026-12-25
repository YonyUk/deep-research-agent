from __future__ import annotations

from deep_research_agent.infrastructure.data_retriever.web_data_retriever import WebDataRetriever
from deep_research_agent.infrastructure.scraping.google_news.google_news_scraper import GoogleNewsScraper
from deep_research_agent.infrastructure.scraping.google_search.google_search_scraper import GoogleSearchScraper
from deep_research_agent.infrastructure.scraping.reddit.reddit_scraper import RedditScraper
from deep_research_agent.infrastructure.scraping.twitter.twitter_scraper import TwitterScraper
from deep_research_agent.infrastructure.scraping.url_content_retrievers import YoutubeURLContentRetriever
from deep_research_agent.infrastructure.scraping.youtube.youtube_scraper import YoutubeScraper

def get_data_retriever() -> WebDataRetriever:
    return WebDataRetriever(
        web_scrapers=[
            (5,YoutubeScraper()),
            (5,GoogleSearchScraper()),
            (5,GoogleNewsScraper()),
            (5,RedditScraper()),
            (5,TwitterScraper())
        ],
        url_scraper=YoutubeURLContentRetriever()
    )