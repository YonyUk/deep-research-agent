from __future__ import annotations

import asyncio
from typing import Sequence

from pgvector import Vector
from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.application.dtos.document_replacement import DocumentReplacement
from deep_research_agent.application.dtos.replacement_outcome import ReplacementOutcome
from deep_research_agent.application.dtos.replacement_error import ReplacementError
from deep_research_agent.application.ports.vector_store import VectorStore
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.config.embeding import embedding_settings

async def _configure(conn: AsyncConnection[DictRow]) -> None:
    await register_vector_async(conn)

class PgVectorStore(VectorStore):

    def __init__(self,dsn:str,dim:int,connection_timeout:int=10) -> None:
        self._dim = dim
        self._connection_timeout = connection_timeout
        self._pool:AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
            conninfo=dsn,
            min_size=1,
            max_size=5,
            configure=_configure,
            kwargs={'row_factory':dict_row},
            open=False
        )
        self._opened = False
        self._init_lock = asyncio.Lock()

    async def _ensure_open(self) -> AsyncConnectionPool[AsyncConnection[DictRow]]:
        if self._opened:
            return self._pool

        async with self._init_lock:
            if not self._opened:
                try:
                    await self._pool.open(wait=True,timeout=self._connection_timeout)
                    self._opened = True
                except PoolTimeout as ex:
                    await self._pool.close()
                    raise RuntimeError(
                        f"Postgres doesn't respond in {self._connection_timeout} seconds"
                    )
                except Exception as ex:
                    await self._pool.close()
                    raise RuntimeError(f"Failed to initialize Postgres pool: {ex}") from ex
            return self._pool

    async def get_content_hash(self, source_url: str) -> str | None:
        pool = await self._ensure_open()
        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT content_hash FROM documents WHERE source_url = %s
                    """,(source_url,)
                )
                row = await cur.fetchone()
                if row is None:
                    return None
                return row['content_hash']

    async def replace_document(
            self,
            document:DocumentReplacement
        ) -> ReplacementOutcome:
            pool = await self._ensure_open()

            async with pool.connection() as conn:
                async with conn.transaction():
                    async with conn.cursor() as cur:
                        await cur.execute(
                            """
                            INSERT INTO documents
                                (source_url,content_hash,source_type,fetched_at,metadata)
                            VALUES (%s,%s,%s,%s,%s)
                            ON CONFLICT (source_url) DO UPDATE SET
                                content_hash = EXCLUDED.content_hash,
                                fetched_at = EXCLUDED.fetched_at,
                                metadata = EXCLUDED.metadata
                            WHERE documents.content_hash IS DISTINCT FROM EXCLUDED.content_hash
                            RETURNING source_url
                            """,
                            (
                                document.source_url,
                                document.content_hash,
                                document.source_type,
                                document.fetched_at,
                                Jsonb(document.metadata)
                            )
                        )

                        if await cur.fetchone() is None:
                            return ReplacementOutcome(
                                source_url=document.source_url,
                                changed=False,
                                chunks_saved=0
                            )

                        await cur.execute(
                            """
                            DELETE FROM documents_chunks WHERE source_url = %s
                            """,
                            (document.source_url,)
                        )

                        if not document.records:
                            return ReplacementOutcome(
                                source_url=document.source_url,
                                changed=True,
                                chunks_saved=0
                            )

                        for r in document.records:
                            if len(r.embedding) != self._dim:
                                return ReplacementOutcome(
                                    source_url=document.source_url,
                                    changed=True,
                                    chunks_saved=0,
                                    error=ReplacementError.EMBEDDING_DIM_MISMATCH
                                )

                        await cur.executemany(
                            """
                            INSERT INTO documents_chunks
                                (source_url,source_type,chunk_index,content,embedding)
                            VALUES (%s,%s,%s,%s,%s)
                            """,
                            [
                                (
                                    document.source_url,
                                    document.source_type,
                                    i,
                                    record.content,
                                    Vector(list(record.embedding))
                                )
                                for i,record in enumerate(document.records)
                            ]
                        )
                        return ReplacementOutcome(
                            source_url=document.source_url,
                            changed=True,
                            chunks_saved=len(document.records)
                        )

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
                    await cur.execute(
                        """
                        DELETE FROM documents_chunks
                        WHERE
                            source_url = %s
                        """,
                        (url,)
                    )
                    return cur.rowcount or 0

    async def nearest(
        self,
        embedding: Sequence[float],
        max_results: int = 5,
        *,
        source_type: str | SourceType | None = None,
        source_urls: Sequence[str] | None = None
    ) -> Sequence[DocumentChunkMatch]:

        if isinstance(source_type,str) and not source_type in SourceType:
            raise ValueError(f'SourceType does not contain a member "{source_type}"')
    
        if len(embedding) != self._dim:
            raise ValueError(f"Embedding dim mismatch: got {len(embedding)}, expected {self._dim}. Check model {embedding_settings.embedding_model!r} vs column vector({self._dim}).")

        pool = await self._ensure_open()


        async with pool.connection() as conn:
            async with conn.cursor() as cur:
                if source_type is not None:
                    if source_urls:
                        await cur.execute(
                            """
                            SELECT c.source_url,c.source_type,c.chunk_index,c.content,d.metadata,
                                1 - (c.embedding <=> %s) AS score
                            FROM documents_chunks c
                            JOIN documents d ON d.source_url = c.source_url
                            WHERE c.source_type = %s AND c.source_url = ANY(%s)
                            ORDER BY c.embedding <=> %s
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
                            SELECT c.source_url,c.source_type,c.chunk_index,c.content,d.metadata,
                                1 - (c.embedding <=> %s) AS score
                            FROM documents_chunks c
                            JOIN documents d ON c.source_url = d.source_url
                            WHERE c.source_type = %s
                            ORDER BY c.embedding <=> %s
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
                        SELECT c.source_url,c.source_type,c.chunk_index,c.content,d.metadata,
                            1 - (c.embedding <=> %s) AS score
                        FROM documents_chunks c
                        JOIN documents d ON c.source_url = d.source_url
                        WHERE c.source_url = ANY(%s)
                        ORDER BY c.embedding <=> %s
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
                        SELECT c.source_url,c.source_type,c.chunk_index,c.content,d.metadata,
                            1 - (c.embedding <=> %s) AS score
                        FROM documents_chunks c
                        JOIN documents d ON c.source_url = d.source_url
                        ORDER BY c.embedding <=> %s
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