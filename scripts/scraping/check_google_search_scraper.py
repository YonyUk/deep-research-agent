import asyncio

from deep_research_agent.domain.entities.document import Document
from deep_research_agent.infrastructure.scraping.google_search.google_search_scraper import (
    GoogleSearchScraper,
)
from deep_research_agent.infrastructure.scraping.url_content_retrievers import (
    BaseContentRetriever,
)


async def main():
    query = 'Artificial Intelligence'
    scraper = GoogleSearchScraper()
    page_scraper = BaseContentRetriever()
    results = (await scraper.scrape(query,100))
    documents = await asyncio.gather(*[result.to_document(page_scraper) for result in results],return_exceptions=True)
    print('\n\n\n\n\n')
    for doc in documents:
        if isinstance(doc,Document):
            print(f'Title: {doc.title}')
            print(f'Fetched At: {doc.fetched_at}')
            print(f'Snippet: {doc.snippet}')
            print(f'Type: {doc.source_type}')
            print(f'Url: {doc.source_url}')
            print(f'Description: {doc.description}\n\n')

if __name__ == '__main__':
    asyncio.run(main())