from .base import AppBaseSettings


class CacheSettings(AppBaseSettings):
    cache_reddit_document_ttl: int = 24
    cache_twitter_document_ttl: int = 24
    cache_youtube_document_ttl: int = 24
    cache_web_document_ttl: int = 24
    cache_google_news_document_ttl: int = 24


cache_settings = CacheSettings()
