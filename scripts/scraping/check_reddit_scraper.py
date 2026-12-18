import asyncio

from deep_research_agent.infrastructure.scraping.reddit.reddit_scraper import (
    RedditCommentScrapingApifyResult,
    RedditPostScrapingApifyResult,
    RedditScraper,
)


async def main():
    query = 'AI advances'
    scraper = RedditScraper()
    results = await scraper.scrape(query,max_results=5)
    print(f'Results: {len(results)}')
    for result in results:
        print(f'url: {(await result.to_document()).source_url}')
        print_post(result.post)
        for comment in result.comments:
            print_comment(comment)
        print('\n')

def print_post(post:RedditPostScrapingApifyResult) -> None:
    print(f'Post id: {post.post_id}')
    print(f'Title: {post.title}')
    print(f'Author {post.author}')
    print(f'Score: {post.score}')
    print(f'Upvotes ratio: {post.upvote_ratio}')
    print(f'Body:\n\n{post.body}\n\n')

def print_comment(comment:RedditCommentScrapingApifyResult) -> None:
    print(f'Comment id: {comment.comment_id}')
    print(f'Score {comment.score}')
    print(f'Author: {comment.author}')
    print(f'Body:\n\n{comment.body}\n\n')

if __name__ == '__main__':
    asyncio.run(main())