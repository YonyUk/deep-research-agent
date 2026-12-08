import asyncio
from deep_research_agent.infrastructure.scraping.twitter.twitter_scraper import TwitterScraper

async def main():
    query = 'Artificial Intelligence'
    scraper = TwitterScraper()
    results = await scraper.scrape(query,5)
    print(f'Results: {len(results)}')
    for result in results:
        print(f'Created at: {result.created_at}')
        print(f'Retweets: {result.retweets}')
        print(f'Views {result.views}')
        print(f'Url: {result.url}')
        print(f'Text: {result.text}')
        author_info = [
            f'Author Url: {result.author.url}',
            f'Author Description: {result.author.description}',
            f'Author Username: {result.author.username}',
            f'Author Location: {result.author.location}',
            f'Author Followers: {result.author.followers}',
            f'Author is verified?: {result.author.is_verified}'
        ]
        print(f'Author Info:\n\t{'\n\t'.join(author_info)}')
        print(f'\n\nContent\n\n{result.text}\n\n')

if __name__ == '__main__':
    asyncio.run(main())