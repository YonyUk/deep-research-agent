from __future__ import annotations

import hashlib
import json
import logging
from json import JSONDecodeError

from redis.asyncio import ConnectionPool, Redis
from redis.exceptions import TimeoutError as RedisTimeoutError

from deep_research_agent.application.dtos.cached_document import CachedDocument
from deep_research_agent.application.ports.document_cache import DocumentCache
from deep_research_agent.config.redis import RedisSettings
from deep_research_agent.domain.entities.document import Document

logger = logging.getLogger(__name__)


class RedisDocumentCache(DocumentCache):
    def __init__(self, pool: ConnectionPool, settings: RedisSettings) -> None:
        self._database = Redis(connection_pool=pool)
        self._settings = settings

    async def get(self, url: str) -> CachedDocument | None:
        try:
            data = await self._database.getex(
                url, ex=self._settings.redis_cache_ttl_seconds
            )
            if data is None:
                return None
            payload = json.loads(data)

            return CachedDocument(
                content=payload["content"],
                source_type=payload["source_type"],
                content_hash=payload["content_hash"],
            )
        except JSONDecodeError as err:
            logger.error(
                "REDIS DOCUMENT CACHE: Corrupted data",
                extra={"url": url, "error_message": err.msg},
            )
            await self._database.delete(url)
            return None
        except RedisTimeoutError:
            logger.warning(
                "REDIS DOCUMENT CACHE: Redis timeout error; falling back to cache miss",
                extra={"url": url},
            )
            return None
        except Exception as ex:
            logger.exception(
                "REDIS DOCUMENT CACHE: Unexpected exception getting a document from Redis cache",
                extra={"url": url, "error_message": str(ex)},
            )
            return None

    async def put(self, document: Document) -> None:
        try:
            payload = json.dumps(
                {
                    "content": document.content.value,
                    "source_type": str(document.source_type),
                    "content_hash": hashlib.sha256(
                        document.content.value.encode("utf-8")
                    ).hexdigest(),
                }
            )
            await self._database.setex(
                name=document.source_url.value,
                time=self._settings.redis_cache_ttl_seconds,
                value=payload,
            )
        except Exception as ex:
            logger.exception(
                "Unexpected exception putting a document into Redis cache",
                extra={"url": document.source_url.value, "error_message": str(ex)},
            )
