import asyncio

from deep_research_agent.infrastructure.scraping.web_page_scraper import WebPageScraper


async def main():
    url = 'https://www.prnewswire.com/mx/comunicados-de-prensa/quantinuum-anuncia-una-inversion-estrategica-en-monarch-quantum-para-fortalecer-la-cadena-de-suministro-estadounidense-de-computacion-cuantica-a-gran-escala-302967403.html'
    scraper = WebPageScraper()
    result = await scraper.scrape(url)
    print(f'Page {url} scraped')
    print(f'Fetched at: {result.fetched_at}')
    print(f'Title: {result.metadata.title}')
    print(f'Description: {result.metadata.description}')
    print(f'Keywords: {result.metadata.keywords}')
    print(f'Content:\n\n{result.markdown}\n\n')
    print(f'Related links')
    for link in result.links:
        print(f'\t{link}')

if __name__ == '__main__':
    asyncio.run(main())