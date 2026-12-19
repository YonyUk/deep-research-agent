from .base import AppBaseSettings


class RedisSettings(AppBaseSettings):
    redis_cache_ttl_seconds: int = 86400
    redis_url: str = "redis://redis:6379/0"


redis_settings = RedisSettings()
