from __future__ import annotations

import datetime
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

from apify_client import ApifyClientAsync

from deep_research_agent.application.ports.url_content_retriever import (
    URLContentRetriever,
)
from deep_research_agent.config.apify import apify_settings
from deep_research_agent.config.cache import cache_settings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours
from deep_research_agent.domain.value_objects.url import Url

from ...exceptions import ScrapingError
from ..scraping_apify_result import ScrapingApifyResult
from ..web_scraper import WebScraper


@dataclass(frozen=True)
class AtomicRedditScrapingApifyResult:
    kind: Literal["post", "comment"]
    body: str
    author: str
    score: int
    subreddit: str
    created_utc: str
    score_per_hour: float
    is_deleted_or_removed: bool
    author_full_name: str
    body_html: str


@dataclass(frozen=True)
class RedditPostScrapingApifyResult(AtomicRedditScrapingApifyResult):
    post_id: str
    title: str
    upvote_ratio: float
    num_comments: int
    comments_per_hour: float
    comment_to_score_ratio: float
    engagement_total: int
    has_media: bool


@dataclass(frozen=True)
class RedditCommentScrapingApifyResult(AtomicRedditScrapingApifyResult):
    post_id: str
    comment_id: str


@dataclass(frozen=True)
class RedditScrapingApifyResult(ScrapingApifyResult):
    post: RedditPostScrapingApifyResult
    comments: Sequence[RedditCommentScrapingApifyResult]
    fetched_at: str = datetime.datetime.now(datetime.UTC).isoformat()

    async def to_document(
        self, retriever: URLContentRetriever | None = None
    ) -> Document:
        return Document(
            title=self.post.title,
            source_type=SourceType.REDDIT,
            source_url=Url(value=self.url),
            content=DocumentContent(value=self.post.body),
            fetched_at=self.fetched_at,
            metadata={
                "author": self.post.author,
                "score": self.post.score,
                "comments": len(self.comments),
                "created-at": self.post.created_utc,
            },
            ttl_hours=TTLHours(value=cache_settings.cache_reddit_document_ttl),
        )


class RedditScraper(WebScraper[RedditScrapingApifyResult]):
    def __init__(self) -> None:
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.reddit_apify_actor_id

    async def scrape(
        self, query: str, max_results: int = 100
    ) -> Sequence[RedditScrapingApifyResult]:

        run_input = {
            "queries": [query],
            "proxyConfiguration": {"useApifyProxy": True},
            "maxPosts": max_results,
            "sort": "new",
            "scrapeComments": True,
            "scrapeUpvotes": True,
            "maxComments": 100,
        }

        run = await self._client.actor(self._actor_id).call(run_input=run_input)
        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            posts: dict[str, RedditPostScrapingApifyResult] = {}
            comments: dict[str, list[RedditCommentScrapingApifyResult]] = {}
            async for raw_result in raw_results:
                if raw_result["kind"] == "post":
                    post_result = _normalize_post(raw_result)
                    posts[post_result.post_id] = post_result
                else:
                    comment_result = _normalize_comment(raw_result)
                    if not comment_result.post_id in comments:
                        comments[comment_result.post_id] = []
                    comments[comment_result.post_id].append(comment_result)

            return [
                RedditScrapingApifyResult(
                    post=posts[post_id],
                    comments=comments.get(post_id, []),
                    url=f"https://reddit.com/r/{posts[post_id].subreddit}/comments/{post_id}",
                )
                for post_id in posts
            ]
        raise ScrapingError(f"Couldn't get results for query '{query}'")


class UrlRedditScraper:
    def __init__(self) -> None:
        self._client = ApifyClientAsync(apify_settings.apify_api_token)
        self._actor_id = apify_settings.reddit_apify_actor_id

    async def scrape(self, url: str) -> RedditScrapingApifyResult:
        run_input = {
            "urls": [url],
            "proxyConfiguration": {"useApifyProxy": True},
            "sort": "new",
            "scrapeComments": True,
            "scrapeUpvotes": True,
            "maxComments": 100,
        }

        run = await self._client.actor(apify_settings.reddit_apify_actor_id).call(
            run_input=run_input
        )
        if run:
            dataset_id = run.default_dataset_id
            raw_results = self._client.dataset(dataset_id).iterate_items()
            posts: dict[str, RedditPostScrapingApifyResult] = {}
            comments: dict[str, list[RedditCommentScrapingApifyResult]] = {}
            async for raw_result in raw_results:
                if raw_result["kind"] == "post":
                    post_result = _normalize_post(raw_result)
                    posts[post_result.post_id] = post_result
                else:
                    comment_result = _normalize_comment(raw_result)
                    if not comment_result.post_id in comments:
                        comments[comment_result.post_id] = []
                    comments[comment_result.post_id].append(comment_result)
            return next(
                RedditScrapingApifyResult(
                    post=posts[post_id],
                    comments=comments.get(post_id, []),
                    url=f"https://reddit.com/r/{posts[post_id].subreddit}/comments/{post_id}",
                )
                for post_id in posts
            )
        raise ScrapingError(f"Couldn't get results for url '{url}'")


def _normalize_comment(raw_data: dict) -> RedditCommentScrapingApifyResult:
    return RedditCommentScrapingApifyResult(
        kind="comment",
        body=raw_data.get("body", ""),
        author=raw_data.get("author", ""),
        score=raw_data.get("score", 0),
        subreddit=raw_data.get("subreddit", ""),
        created_utc=raw_data.get("createdUtc", raw_data.get("created_utc", "")),
        score_per_hour=raw_data.get(
            "scorePerHour", raw_data.get("score_per_hour", 0.0)
        ),
        is_deleted_or_removed=raw_data.get(
            "isDeletedOrRemoved", raw_data.get("is_deleted_or_removed", False)
        ),
        author_full_name=raw_data.get(
            "authorFullName", raw_data.get("author_full_name", "")
        ),
        body_html=raw_data.get("bodyHtml", raw_data.get("body_html", "")),
        post_id=raw_data.get("postId", ""),
        comment_id=raw_data.get("id", ""),
    )


def _normalize_post(raw_data: dict) -> RedditPostScrapingApifyResult:
    return RedditPostScrapingApifyResult(
        kind="post",
        body=raw_data.get("body", ""),
        author=raw_data.get("author", ""),
        score=raw_data.get("score", 0),
        subreddit=raw_data.get("subreddit", ""),
        created_utc=raw_data.get("createdUtc", raw_data.get("created_utc", "")),
        score_per_hour=raw_data.get(
            "scorePerHour", raw_data.get("score_per_hour", 0.0)
        ),
        is_deleted_or_removed=raw_data.get(
            "isDeletedOrRemoved", raw_data.get("is_deleted_or_removed", False)
        ),
        author_full_name=raw_data.get(
            "authorFullName", raw_data.get("author_full_name", "")
        ),
        body_html=raw_data.get("bodyHtml", raw_data.get("body_html", "")),
        post_id=raw_data.get("id", ""),
        title=raw_data.get("title", ""),
        upvote_ratio=raw_data.get("upvoteRatio", raw_data.get("upvote_ratio", 0.0)),
        num_comments=raw_data.get("numComments", raw_data.get("num_comments", 0)),
        comments_per_hour=raw_data.get(
            "commentsPerHour", raw_data.get("comments_per_hour", 0.0)
        ),
        comment_to_score_ratio=raw_data.get(
            "commentToScoreRatio", raw_data.get("comment_to_score_ratio", 0.0)
        ),
        engagement_total=raw_data.get(
            "engagementTotal", raw_data.get("engagement_total", 0)
        ),
        has_media=raw_data.get("hasMedia", raw_data.get("has_media", False)),
    )
