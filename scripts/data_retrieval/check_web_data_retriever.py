from __future__ import annotations

import asyncio

from deep_research_agent.infrastructure.scraping.url_content_retrievers import BaseContentRetriever
from deep_research_agent.infrastructure.data_retriever.web_data_retriever import WebDataRetriever
from deep_research_agent.infrastructure.scraping.google_news.google_news_scraper import GoogleNewsScraper
from deep_research_agent.infrastructure.scraping.google_search.google_search_scraper import GoogleSearchScraper
from deep_research_agent.infrastructure.scraping.reddit.reddit_scraper import RedditScraper
from deep_research_agent.infrastructure.scraping.twitter.twitter_scraper import TwitterScraper
from deep_research_agent.infrastructure.scraping.youtube.youtube_scraper import YoutubeScraper

async def main():

    data_retriever = WebDataRetriever(
        web_scrapers=[
            (5,YoutubeScraper()),
            (20,GoogleSearchScraper()),
            (10,GoogleNewsScraper()),
            (10,RedditScraper()),
            (15,TwitterScraper())
        ],
        url_scraper=BaseContentRetriever()
    )

    query = 'Artificial Intelligence'
    results = await data_retriever.retrieve(query)
    print(f'{len(results)} search results')
    for i,result in enumerate(results):
        print(f'\n\n\n\nResult #{i+1}')
        print(f'Title: {result.title}')
        print(f'Type: {result.source_type}')
        print(f'URL: {result.source_url}')
        print(f'Description: {result.description}')
        print(f'Fetched at: {result.fetched_at}')
        print('Metadata')
        for key,value in result.metadata.items():
            print(f'\n\n\t{key}: {value}')
        print(f'\n\nContent:\n\n{result.content}')

if __name__ == '__main__':
    asyncio.run(main())