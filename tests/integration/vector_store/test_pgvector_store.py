from __future__ import annotations

import asyncio
import datetime
import hashlib
import logging

import pytest
import pytest_asyncio
from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from deep_research_agent.application.dtos.document_chunk_record import (
    DocumentChunkRecord,
)
from deep_research_agent.application.dtos.document_replacement import (
    DocumentReplacement,
)
from deep_research_agent.application.dtos.replacement_outcome import ReplacementOutcome
from deep_research_agent.application.ports.text_embeder import TextEmbedder
from deep_research_agent.application.ports.vector_store import VectorStore
from deep_research_agent.config.cache import cache_settings
from deep_research_agent.config.database import database_settings
from deep_research_agent.config.embeding import embedding_settings
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours
from deep_research_agent.domain.value_objects.url import Url
from deep_research_agent.infrastructure.embedding.fastembed_local import (
    LocalTextEmbedder,
)
from deep_research_agent.infrastructure.vector_store.pgvector_store import PgVectorStore

logger = logging.getLogger(__name__)

async def _configure(conn: AsyncConnection[DictRow]) -> None:
    await register_vector_async(conn)

@pytest.mark.asyncio(loop_scope='class')
class TestPgVectorStore:

    @pytest.fixture(scope='class')
    @classmethod
    def ttl_by_source_type(cls) -> dict[SourceType,int]:
        return {
            SourceType.NEWS:cache_settings.cache_google_news_document_ttl,
            SourceType.REDDIT:cache_settings.cache_reddit_document_ttl,
            SourceType.TWITTER:cache_settings.cache_twitter_document_ttl,
            SourceType.WEB:cache_settings.cache_web_document_ttl,
            SourceType.YOUTUBE:cache_settings.cache_youtube_document_ttl
        }

    @pytest.fixture(scope='class')
    @classmethod
    def test_urls(cls) -> list[str]:
        return [
            "https://test.example/animals/cat",
            "https://test.example/animals/dog",
            "https://test.example/tech/quantum"
        ]

    @pytest.fixture(scope='class')
    @classmethod
    def test_records_data(cls,test_urls:list[str]) -> list[tuple[str,SourceType,str,dict]]:
        return [
            (
                test_urls[0], SourceType.WEB,
                "El gato doméstico es un animal de compañía muy popular.",
                {"title": "Gatos domésticos", "author": "equipo-mascotas", "lang": "es"},
            ),
            (
                test_urls[1], SourceType.WEB,
                "Los perros son conocidos por ser leales y guardianes.",
                {"title": "Perros guardianes", "author": "equipo-mascotas", "lang": "es"},
            ),
            (
                test_urls[2], SourceType.YOUTUBE,
                "Los ordenadores cuánticos usan qubits para procesar datos.",
                {"title": "Computación cuántica", "author": "equipo-tech", "lang": "es"},
            ),
        ]

    @pytest_asyncio.fixture(scope='class',loop_scope='class')
    @classmethod
    async def pool(cls):
        pool:AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
            conninfo=database_settings.postgres_dsn,
            min_size=1,
            max_size=5,
            configure=_configure,
            kwargs={'row_factory':dict_row},
            open=False
        )

        try:
            await pool.open(wait=True,timeout=database_settings.postgres_connection_timeout)
        except PoolTimeout:
            await pool.close()
            raise RuntimeError(
                f"Postgres doesn't respond in {database_settings.postgres_connection_timeout} seconds"
            )
        except Exception as ex:
            await pool.close()
            raise RuntimeError(f"Failed to initialize Postgres pool: {ex}") from ex

        try:
            yield pool
        finally:
            await pool.close()

    @pytest_asyncio.fixture(scope='class',loop_scope='class')
    @classmethod
    async def store(cls,test_urls:list[str],pool:AsyncConnectionPool[AsyncConnection[DictRow]]):
        store = PgVectorStore(database_settings.embedding_dim,pool)
        for url in test_urls:
            try:
                await store.delete_by_source_url(url)
            except Exception:
                logger.exception('Failed to delete %s',url)

        try:
            yield store
        finally:
            for url in test_urls:
                try:
                    await store.delete_by_source_url(url)
                except Exception:
                    logger.exception('Failed to delete %s',url)

    @pytest.fixture(scope='class')
    @classmethod
    def embedder(cls) -> TextEmbedder:
        return LocalTextEmbedder(embedding_settings.embedding_model)

    async def test_document_retrieval(
        self,
        embedder:TextEmbedder,
        test_records_data:list[tuple[str,SourceType,str,dict]],
        store:VectorStore,
        ttl_by_source_type:dict[SourceType,int]
    ):
        embeddings = await embedder.embed([t[2] for t in test_records_data])

        docs = [
            DocumentReplacement(
                source_url=Url(value=url),
                content_hash=hashlib.sha256(text.encode('utf-8')).hexdigest(),
                source_type=source_type,
                fetched_at=datetime.datetime.now(datetime.UTC).isoformat(),
                metadata={**metadata},
                records=[
                    DocumentChunkRecord(
                        source_url=Url(value=url),
                        source_type=source_type,
                        chunk_index=0,
                        embedding=embeddings[i],
                        content=text
                    )
                ],
                ttl_hours=TTLHours(value=ttl_by_source_type[source_type])
            )
            for i,(url,source_type,text,metadata) in enumerate(test_records_data)
        ]
    
        jobs = [store.replace_document(doc) for doc in docs]

        results = await asyncio.gather(*jobs,return_exceptions=True)
        chunks_inserted = 0
        for r in results:
            if isinstance(r,Exception):
                raise r
            assert isinstance(r,ReplacementOutcome)
            assert r.error is None, f'unexpected error: {r.error}'
            assert r.changed, f'expected insertion for document {r.source_url}'
            chunks_inserted += r.chunks_saved
        logger.debug(f'{chunks_inserted} chunks inserted with metadata')
        assert chunks_inserted != 0

        query = 'que mascota felina es buena'
        query_embedding = (await embedder.embed([query]))[0]
        hits = await store.nearest(query_embedding,max_results=2)
        logger.debug(f'Hits {hits}')
        assert len(hits) == 2

        hits = await store.nearest(query_embedding,max_results=2,source_type=SourceType.YOUTUBE)
        assert len(hits) == 1
        
        jobs = [store.replace_document(doc) for doc in docs]
        results = await asyncio.gather(*jobs,return_exceptions=True)
        chunks_inserted = 0

        for r in results:
            if isinstance(r,Exception):
                raise r
            assert isinstance(r,ReplacementOutcome)
            assert r.error is None, f'unexpected error: {r.error}'
            assert not r.changed, f'expected no-op, got change=True for document {r.source_url}'
            chunks_inserted += r.chunks_saved
        logger.debug(f'{chunks_inserted} chunks inserted with metadata')
        assert chunks_inserted == 0