import asyncio
import datetime
import hashlib
from collections.abc import Sequence

from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.application.dtos.document_chunk_record import (
    DocumentChunkRecord,
)
from deep_research_agent.application.dtos.document_replacement import (
    DocumentReplacement,
)
from deep_research_agent.application.dtos.replacement_outcome import ReplacementOutcome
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

TEST_URLS = [
    "https://test.example/animals/cat",
    "https://test.example/animals/dog",
    "https://test.example/tech/quantum"
]

TEST_RECORDS_DATA = [
    (
        TEST_URLS[0], SourceType.WEB,
        "El gato doméstico es un animal de compañía muy popular.",
        {"title": "Gatos domésticos", "author": "equipo-mascotas", "lang": "es"},
    ),
    (
        TEST_URLS[1], SourceType.WEB,
        "Los perros son conocidos por ser leales y guardianes.",
        {"title": "Perros guardianes", "author": "equipo-mascotas", "lang": "es"},
    ),
    (
        TEST_URLS[2], SourceType.YOUTUBE,
        "Los ordenadores cuánticos usan qubits para procesar datos.",
        {"title": "Computación cuántica", "author": "equipo-tech", "lang": "es"},
    ),
]

TTL_BY_SOURCE_TYPE = {
    SourceType.NEWS:cache_settings.cache_google_news_document_ttl,
    SourceType.REDDIT:cache_settings.cache_reddit_document_ttl,
    SourceType.TWITTER:cache_settings.cache_twitter_document_ttl,
    SourceType.WEB:cache_settings.cache_web_document_ttl,
    SourceType.YOUTUBE:cache_settings.cache_youtube_document_ttl
}

async def cleanup(vector_store:PgVectorStore) -> None:
    for url in TEST_URLS:
        await vector_store.delete_by_source_url(url)

def print_hits(hits:Sequence[DocumentChunkMatch]) -> None:
    for hit in hits:
        metadata = hit.metadata or {}
        print(
            f"  -> [{hit.score:.4f}] ({hit.source_type}) "
            f"{metadata.get('title','sin titulo')} - {hit.source_url}"
        )
        print(f"\t{hit.content}")

async def _configure(conn: AsyncConnection[DictRow]) -> None:
    await register_vector_async(conn)

async def create_connection_pool() -> AsyncConnectionPool[AsyncConnection[DictRow]]:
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
        return pool
    except PoolTimeout:
        await pool.close()
        raise RuntimeError(
            f"Postgres doesn't respond in {database_settings.postgres_connection_timeout} seconds"
        )
    except Exception as ex:
        await pool.close()
        raise RuntimeError(f"Failed to initialize Postgres pool: {ex}") from ex

async def main():
    pool = await create_connection_pool()
    store = PgVectorStore(database_settings.embedding_dim,pool)
    
    print(f'Loading embedding model: {embedding_settings.embedding_model} ...')
    embedder = LocalTextEmbedder(embedding_settings.embedding_model)

    print('Cleaning data ...')
    await cleanup(store)
    
    print('Generating embeddings ...')
    embeddings = await embedder.embed([t[2] for t in TEST_RECORDS_DATA])
    print()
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
            ttl_hours=TTLHours(value=TTL_BY_SOURCE_TYPE[source_type])
        )
        for i,(url,source_type,text,metadata) in enumerate(TEST_RECORDS_DATA)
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
    print(f'{chunks_inserted} chunks inserted with metadata')
    
    query = 'que mascota felina es buena'
    print(f'Global query: "{query}"')
    
    query_embedding = (await embedder.embed([query]))[0]
    
    hits = await store.nearest(query_embedding,max_results=2)
    print_hits(hits)
    print()
    print(f'Query filtered (source_type="{SourceType.YOUTUBE}"): "{query}"')
    hits = await store.nearest(query_embedding,max_results=2,source_type=SourceType.YOUTUBE)
    print_hits(hits)

    jobs = [store.replace_document(doc) for doc in docs]
    results = await asyncio.gather(*jobs,return_exceptions=True)
    chunks_inserted_2 = 0
    for r in results:
        if isinstance(r,Exception):
            raise r
        assert isinstance(r,ReplacementOutcome)
        assert r.error is None, f'unexpected error: {r.error}'
        assert not r.changed, f'expected no-op, got change=True for document {r.source_url}'
        chunks_inserted_2 += r.chunks_saved
    print(f"Reinsertion: {chunks_inserted_2} chunks (upsert, without duplicated by UNIQUE)")

    await cleanup(store)
    await pool.close()
    print('Database clean and connection closed')

if __name__ == '__main__':
    asyncio.run(main())