import asyncio

from deep_research_agent.domain.entities.document import Document
from deep_research_agent.infrastructure.scraping.url_content_retrievers import (
    BaseContentRetriever,
)
from deep_research_agent.infrastructure.scraping.youtube.youtube_scraper import (
    YoutubeScraper,
)


async def main():
    query = 'Artificial Intelligence'
    scraper = YoutubeScraper()
    page_scraper = BaseContentRetriever()

    results = await scraper.scrape(query,5)
    documents = await asyncio.gather(*[result.to_document(page_scraper) for result in results],return_exceptions=True)
    
    for doc in documents:
        if isinstance(doc,Document):
            print(f'Title: {doc.title}')
            print(f'Description: {doc.description}')
            print(f'Url: {doc.source_url}')
            print(f'Fetched at: {doc.fetched_at}')
            print(f'\n\nContent:\n\n{doc.content}')

if __name__ == '__main__':
    asyncio.run(main())