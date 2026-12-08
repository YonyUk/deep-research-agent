import asyncio
from deep_research_agent.infrastructure.scraping.google_news.google_news_scraper import GoogleNewsScraper

async def main():
    query = 'Artificial Intelligence'
    scraper = GoogleNewsScraper()

    results = await scraper.scrape(query,50)
    print(results)

if __name__ == '__main__':
    asyncio.run(main())