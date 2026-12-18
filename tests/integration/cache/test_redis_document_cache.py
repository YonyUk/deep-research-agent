from __future__ import annotations

import pytest
import pytest_asyncio
import asyncio
import hashlib
import datetime
from redis.asyncio import ConnectionPool, Redis

from deep_research_agent.config.redis import redis_settings
from deep_research_agent.domain.value_objects.url import Url
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.infrastructure.document_cache.redis import RedisDocumentCache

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

    @pytest_asyncio.fixture
    async def pool(self):
        connection_pool = ConnectionPool.from_url(redis_settings.redis_url, decode_responses=True)
        try:
            yield connection_pool
        finally:
            await connection_pool.disconnect()

    @pytest_asyncio.fixture
    async def redis_client(self,test_url:str,pool:ConnectionPool):
        client = Redis(connection_pool=pool)
        try:
            yield client
        finally:
            await client.delete(test_url)
            await client.aclose()

    @pytest.mark.asyncio
    async def test_cache_miss(self,test_url:str,redis_client:Redis,pool:ConnectionPool):
        cache = RedisDocumentCache(pool=pool,settings=redis_settings)

        await redis_client.delete(test_url)

        result = await cache.get(test_url)
        assert result is None,"❌ Error: Expected None for a Cache Miss"

# async def main() -> None:

#     try:
#         print("\n--- Case 2: Put and Get (Cache Hit) ---")
#         doc = Document(
#             source_url=Url(value=test_url),
#             source_type=test_source_type,
#             content=DocumentContent(value=test_content),
#             title=test_title,
#             fetched_at=datetime.datetime.now(datetime.UTC).isoformat(),
#             metadata={}
#         )
        
#         await cache.put(doc)
#         print("Document saved in Redis.")
        
#         cached_doc = await cache.get(test_url)
#         print(f"Document retrieved: {cached_doc}")
        
#         assert cached_doc is not None, "❌ Error: Expected a document, got None"
#         assert cached_doc.content == test_content, "❌ Error: The content doesn't match"
#         assert cached_doc.source_type == test_source_type.value, "❌ Error: The source_type doesn't match"
        
#         expected_hash = hashlib.sha256(test_content.encode('utf-8')).hexdigest()
#         assert cached_doc.content_hash == expected_hash, "❌ Error: The content_hash doesn't match"
#         print("✅ Put and Get successfully verified.")

#         print("\n--- Case 3: Sliding Window (Sliding Expiration) ---")
        
#         original_ttl = redis_settings.redis_cache_ttl_seconds
#         redis_settings.redis_cache_ttl_seconds = 5 
        
#         await cache.put(doc)
        
#         ttl_1 = await redis_client.ttl(test_url)
#         print(f"Initial TTL after the PUT: {ttl_1}s")
        
#         print("Waiting 3 seconds ...")
#         await asyncio.sleep(3)
        
#         ttl_2 = await redis_client.ttl(test_url)
#         print(f"TTL after 3s (without touching cache): {ttl_2}s")
#         assert ttl_2 < ttl_1, "❌ Error: TTL isn't decrementing with time"
        
#         print("Performing a GET to activate the sliding window ...")
#         await cache.get(test_url)
        
#         ttl_3 = await redis_client.ttl(test_url)
#         print(f"TTL after the GET: {ttl_3}s")
#         assert ttl_3 == 5, f"❌ Error: The windows wasn't reseted. TTL waited: 5s, got: {ttl_3}s"
        
#         print("✅ Sliding Window successfully verified.")

#         redis_settings.redis_cache_ttl_seconds = original_ttl

#         print("\n--- Case 4: Real Expiration ---")
#         redis_settings.redis_cache_ttl_seconds = 1
#         await cache.put(doc)
        
#         print("Waiting 2 seconds until the expiration ...")
#         await asyncio.sleep(2)
        
#         expired_doc = await cache.get(test_url)
#         print(f"Result after the expiration: {expired_doc}")
#         assert expired_doc is None, "❌ Error: The document should have expired from Redis"
#         print("✅ Expiration by TTL successfully verified.")
        
#         redis_settings.redis_cache_ttl_seconds = original_ttl

#         print("\n--- Case 5: Fails Tollerancy (Corrupted data) ---")
#         await redis_client.set(test_url, "this_is_not_a_valid_json")
        
#         corrupted_result = await cache.get(test_url)
#         print(f"Result with corrupted JSON: {corrupted_result}")
        
#         assert corrupted_result is None, "❌ Error: It should return None if the parsing fails"
#         print("✅ Fails Tollerancy successfully verified.")

#         print("\n🎉 ALL CHECK PASSES")

#     finally:
#         print("\nCleaning data ...")
#         await redis_client.delete(test_url)
#         await redis_client.aclose()
#         await pool.disconnect()

# if __name__ == "__main__":
#     asyncio.run(main())