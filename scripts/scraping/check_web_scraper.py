import asyncio
from deep_research_agent.infrastructure.scraping.web_scraper import WebScraper

async def main():
    url = 'https://pypistats.com/packages/pylgen-core'
    scraper = WebScraper()
    result = (await scraper.scrape(url))[0]
    print(f'Page {url} scraped')
    print(f'Fetched at: {result.fetched_at}')
    print(f'Title: {result.metadata.title}')
    print(f'Description: {result.metadata.description}')
    print(f'Keywords: {result.metadata.keywords}')
    print(f'Content:\n\n{result.markdown}\n\n')

if __name__ == '__main__':
    asyncio.run(main())