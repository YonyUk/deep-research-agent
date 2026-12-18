import asyncio

from deep_research_agent.infrastructure.scraping.web_page_scraper import WebPageScraper


async def main():
    url = 'https://pypistats.com/packages/pylgen-core'
    scraper = WebPageScraper()
    result = await scraper.scrape(url)
    print(f'Page {url} scraped')
    print(f'Fetched at: {result.fetched_at}')
    print(f'Title: {result.metadata.title}')
    print(f'Description: {result.metadata.description}')
    print(f'Keywords: {result.metadata.keywords}')
    print(f'Content:\n\n{result.markdown}\n\n')

if __name__ == '__main__':
    asyncio.run(main())