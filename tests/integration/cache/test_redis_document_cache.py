from __future__ import annotations

import asyncio
import datetime
import hashlib

import pytest
import pytest_asyncio
from redis.asyncio import ConnectionPool, Redis

from deep_research_agent.config.redis import redis_settings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.url import Url
from deep_research_agent.infrastructure.document_cache.redis import RedisDocumentCache


@pytest.mark.asyncio(loop_scope='class')
class TestRedisDocumentCache:

    @pytest.fixture(scope='class')
    @classmethod
    def test_url(cls) -> str:
        return "https://test.example/redis-cache-check"

    @pytest.fixture(scope='class')
    @classmethod
    def test_content(cls) -> str:
        return "This is a document to verify Redis cache."

    @pytest.fixture(scope='class')
    @classmethod
    def test_source_type(cls) -> SourceType:
        return SourceType.WEB

    @pytest.fixture(scope='class')
    @classmethod
    def test_title(cls) -> str:
        return 'Test title'

    @pytest.fixture(scope='class')
    @classmethod
    def doc(
        cls,
        test_url:str,
        test_source_type:SourceType,
        test_content:str,
        test_title:str
    ) -> Document:
        return Document(
            source_url=Url(value=test_url),
            source_type=test_source_type,
            content=DocumentContent(value=test_content),
            title=test_title,
            fetched_at=datetime.datetime.now(datetime.UTC).isoformat(),
            metadata={}
        )

    @pytest_asyncio.fixture(scope='class',loop_scope='class')
    @classmethod
    async def pool(cls):
        connection_pool = ConnectionPool.from_url(redis_settings.redis_url, decode_responses=True)
        try:
            yield connection_pool
        finally:
            await connection_pool.disconnect()

    @pytest_asyncio.fixture(scope='class',loop_scope='class')
    @classmethod
    async def redis_client(cls,test_url:str,pool:ConnectionPool):
        client = Redis(connection_pool=pool)
        try:
            yield client
        finally:
            await client.delete(test_url)
            await client.aclose()

    async def test_cache_miss(self,test_url:str,redis_client:Redis,pool:ConnectionPool):
        cache = RedisDocumentCache(pool=pool,settings=redis_settings)

        await redis_client.delete(test_url)

        result = await cache.get(test_url)
        assert result is None,"❌ Error: Expected None for a Cache Miss"

    async def test_cache_hit(
        self,
        doc:Document,
        pool:ConnectionPool
    ):
        cache = RedisDocumentCache(pool=pool,settings=redis_settings)
        
        await cache.put(doc)
        cached_doc = await cache.get(doc.source_url.value)

        assert cached_doc is not None, "❌ Error: Expected a document, got None"
        assert cached_doc.content == doc.content.value, "❌ Error: The content doesn't match"
        assert cached_doc.source_type == doc.source_type.value, "❌ Error: The source_type doesn't match"
        
        expected_hash = hashlib.sha256(doc.content.value.encode('utf-8')).hexdigest()
        assert cached_doc.content_hash == expected_hash, "❌ Error: The content_hash doesn't match"

    async def test_sliding_window(
        self,
        doc:Document,
        pool:ConnectionPool,
        redis_client:Redis
    ):
        cache = RedisDocumentCache(pool=pool,settings=redis_settings)

        # save the original ttl value
        original_ttl = redis_settings.redis_cache_ttl_seconds
        redis_settings.redis_cache_ttl_seconds = 5 

        await cache.put(doc)

        # gets the ttl 
        ttl_1 = await redis_client.ttl(doc.source_url.value)
        # waits 3 seconds
        await asyncio.sleep(3)
        # gets the ttl again
        ttl_2 = await redis_client.ttl(doc.source_url.value)

        assert ttl_2 < ttl_1, "❌ Error: TTL isn't decrementing with time"
        # activate the sliding window
        await cache.get(doc.source_url.value)
        # gets the ttl
        ttl_3 = await redis_client.ttl(doc.source_url.value)

        assert ttl_3 == 5, f"❌ Error: The windows wasn't reseted. TTL waited: 5s, got: {ttl_3}s"
        # restore the original ttl
        redis_settings.redis_cache_ttl_seconds = original_ttl

    async def test_real_expiration(
        self,
        doc:Document,
        pool:ConnectionPool
    ):
        cache = RedisDocumentCache(pool=pool,settings=redis_settings)
        
        # save the original ttl value
        original_ttl = redis_settings.redis_cache_ttl_seconds
        redis_settings.redis_cache_ttl_seconds = 1

        await cache.put(doc)
        # waits 2 seconds
        await asyncio.sleep(2)

        expired_doc = await cache.get(doc.source_url.value)
        assert expired_doc is None, "❌ Error: The document should have expired from Redis"
        # restore the original ttl
        redis_settings.redis_cache_ttl_seconds = original_ttl

    async def test_fail_tollerancy(
        self,
        test_url:str,
        redis_client:Redis,
        pool:ConnectionPool
    ):
        cache = RedisDocumentCache(pool=pool,settings=redis_settings)

        await redis_client.set(test_url,"this_is_not_a_valid_json")
        corrupted_result = await cache.get(test_url)
        assert corrupted_result is None, "❌ Error: It should return None if the parsing fails"