from __future__ import annotations

import hashlib
import json
import logging
from json import JSONDecodeError

from redis.asyncio import ConnectionPool, Redis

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
            data = await self._database.get(url)

            if not data:
                return None

            await self._database.expire(url, self._settings.redis_cache_ttl_seconds)
            payload = json.loads(data)

            return CachedDocument(
                content=payload["content"],
                source_type=payload["source_type"],
                content_hash=payload["content_hash"],
            )
        except JSONDecodeError as err:
            logger.error("Corrupted data", extra={"url": url, "error_message": err.msg})
            return None
        except Exception as ex:
            logger.exception(
                "Unexpected exception getting a document from Redis cache",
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
                extra={"url": document.source_url, "error_message": str(ex)},
            )
