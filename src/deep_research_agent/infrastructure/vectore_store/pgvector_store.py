from __future__ import annotations
from typing import Sequence

from pgvector import Vector
from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from deep_research_agent.application.dtos.document_chunk_record import DocumentChunkRecord
from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.application.ports.vector_store import VectorStore
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.config.embeding import embedding_settings

async def _configure(conn: AsyncConnection) -> None:
    await register_vector_async(conn)

class PgVectorStore(VectorStore):

    def __init__(self,dsn:str,dim:int) -> None:
        self._dim = dim
        self._pool = AsyncConnectionPool(
            conninfo=dsn,
            min_size=1,
            max_size=5,
            configure=_configure,
            kwargs={'row_factory':dict_row},
            open=False
        )
        self._opened = False

    async def _ensure_open(self) -> AsyncConnectionPool:
        if not self._opened:
            await self._pool.open()
            await self._pool.wait()
            self._opened = True
        return self._pool # type: ignore

    async def insert_bulk(self, records: Sequence[DocumentChunkRecord]) -> int:
        '''
        Inserts N records in one transaction
        
        returns: the number of records inserted
        '''

        if not records:
            return 0
        for r in records:
            if len(r.embedding) != self._dim:
                raise ValueError(f"Embedding dim mismatch: got {len(r.embedding)}, expected {self._dim}. Check model {embedding_settings.embedding_model!r} vs column vector({self._dim}).")

        pool = await self._ensure_open()

        async with pool.connection() as conn:
            async with conn.transaction():
                async with conn.cursor() as cur:
                    await cur.executemany(
                        """
                        INSERT INTO documents
                            (source_url,source_type,chunk_index,content,embedding,metadata)
                        VALUES ( %s, %s, %s, %s, %s, %s)
                        ON CONFLICT (source_url,chunk_index) DO UPDATE SET
                            content = EXCLUDED.content,
                            embedding = EXCLUDED.embedding,
                            source_type = EXCLUDED.source_type,
                            metadata = EXCLUDED.metadata
                        """,
                        [
                            (
                                r.source_url,
                                str(r.source_type),
                                r.chunk_index,
                                r.content,
                                Vector(list(r.embedding)),
                                Jsonb(dict(r.metadata))
                            )
                            for r in records
                        ]
                    )
        return len(records)

    async def delete_by_source_url(self, url: str) -> int:

        pool = await self._ensure_open()

        async with pool.connection() as conn:
            async with conn.transaction():
                async with conn.cursor() as cur:
                    await cur.execute(
                        """
                        DELETE FROM documents
                        WHERE
                            source_url = %s
                        """,
                        (
                            url,
                        )
                    )
                    return cur.rowcount or 0

    async def nearest(self, embedding: Sequence[float], max_results: int = 5, *, source_type: str | SourceType | None = None, source_urls: Sequence[str] | None = None) -> Sequence[DocumentChunkMatch]:

        pool = await self._ensure_open()

        async with pool.connection() as conn:
            async with conn.transaction():
                async with conn.cursor() as cur:
                    if source_type is not None:
                        if source_urls:
                            await cur.execute(
                                """
                                SELECT source_url,source_type,chunk_index,content,metadata,
                                    1 - (embedding <=> %s) AS score
                                FROM documents
                                WHERE source_type = %s AND source_url = ANY(%s)
                                ORDER BY embedding <=> %s
                                LIMIT %s
                                """,
                                (
                                    Vector(list(embedding)),
                                    source_type,
                                    source_urls,
                                    Vector(list(embedding)),
                                    max_results
                                )
                            )
                        else:
                            await cur.execute(
                                """
                                SELECT source_url,source_type,chunk_index,content,metadata,
                                    1 - (embedding <=> %s) AS score
                                FROM documents
                                WHERE source_type = %s
                                ORDER BY embedding <=> %s
                                LIMIT %s
                                """,
                                (
                                    Vector(list(embedding)),
                                    source_type,
                                    Vector(list(embedding)),
                                    max_results
                                )
                            )
                    elif source_urls:
                        await cur.execute(
                            """
                            SELECT source_url,source_type,chunk_index,content,metadata,
                                1 - (embedding <=> %s) AS score
                            FROM documents
                            WHERE source_url = ANY(%s)
                            ORDER BY embedding <=> %s
                            LIMIT %s
                            """,
                            (
                                Vector(list(embedding)),
                                source_urls,
                                Vector(list(embedding)),
                                max_results
                            )
                        )
                    else:
                        await cur.execute(
                            """
                            SELECT source_url,source_type,chunk_index,content,metadata,
                                1 - (embedding <=> %s) AS score
                            FROM documents
                            ORDER BY embedding <=> %s
                            LIMIT %s
                            """,
                            (
                                Vector(list(embedding)),
                                Vector(list(embedding)),
                                max_results
                            )
                        )
                    raw_results = await cur.fetchall()
                    return [
                        DocumentChunkMatch(
                            source_url=r['source_url'], # type: ignore
                            source_type=r['source_type'], # type: ignore
                            chunk_index=r['chunk_index'], # type: ignore
                            content=r['content'], # type: ignore
                            metadata=r['metadata'], # type: ignore
                            score=float(r['score']) # type: ignore
                        )
                        for r in raw_results
                    ]

    async def close(self) -> None:
        if self._opened:
            await self._pool.close()
            self._opened = False