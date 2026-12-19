from __future__ import annotations

import asyncio
import datetime
import hashlib
from collections.abc import Sequence

from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.application.dtos.document_ingestion import DocumentIngestion
from deep_research_agent.application.dtos.ingest_result import IngestResult
from deep_research_agent.application.services.ingestion.document_ingestor import (
    DocumentIngestor,
)
from deep_research_agent.application.services.ingestion.ingestion_skip_reason import (
    IngestionSkipReason,
)
from deep_research_agent.config.database import database_settings
from deep_research_agent.config.embeding import embedding_settings
from deep_research_agent.config.ingestor import ingestor_settings
from deep_research_agent.config.text_splitter import text_splitter_settings
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours
from deep_research_agent.domain.value_objects.url import Url
from deep_research_agent.infrastructure.embedding.fastembed_local import (
    LocalTextEmbedder,
)
from deep_research_agent.infrastructure.text_splitters.text_splitter_type import (
    TextSplitterType,
)
from deep_research_agent.infrastructure.text_splitters.text_splitters import (
    get_text_splitter,
)
from deep_research_agent.infrastructure.vector_store.pgvector_store import PgVectorStore

TEST_URLS = [
    "https://test.example/animals/cat",
    "https://test.example/tech/quantum",
    "https://test.example/short/tiny",
]

CAT_CONTENT = (
    "El gato doméstico es un animal de compañía muy popular. "
    "Los gatos duermen entre 12 y 16 horas al día. "
    "Son conocidos por su agilidad y sus reflejos rápidos. "
    "La mayoría de las razas domésticas descienden del gato montés africano. "
    "Los gatos tienen una excelente visión nocturna. "
    "Su alimentación debe ser rica en proteínas de origen animal. "
    "El ronroneo es una forma de comunicación y también de auto-calma. "
    "Los gatos son animales territoriales y marcan su espacio con feromonas. "
    "La socialización temprana es clave para un comportamiento equilibrado. "
    "Un gato sano muestra curiosidad y actividad regular."
)

QUANTUM_CONTENT = (
    "Los ordenadores cuánticos usan qubits para procesar datos. "
    "A diferencia de los bits clásicos, un qubit puede estar en superposición. "
    "La entrelazación cuántica permite correlaciones imposibles en sistemas clásicos. "
    "Los algoritmos cuánticos prometen ventajas en factorización y simulación. "
    "La corrección de errores cuánticos es uno de los mayores desafíos actuales. "
    "Los refrigeradores de dilución mantienen los qubits cerca del cero absoluto. "
    "El algoritmo de Shor y el de Grover son ejemplos clásicos de ventaja cuántica. "
    "La decoherencia es el enemigo principal de un computador cuántico. "
    "Empresas como IBM, Google e IonQ lideran la investigación en hardware. "
    "El futuro de la computación cuántica depende de la escalabilidad."
)

SHORT_CONTENT = "Gato."   # < document_min_content_length

async def _configure(conn: AsyncConnection[DictRow]) -> None:
    await register_vector_async(conn)

async def create_connection_pool() -> AsyncConnectionPool[AsyncConnection[DictRow]]:
    pool:AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
            conninfo=database_settings.postgres_dsn,
            min_size=1,
            max_size=5,
            configure=_configure,
            kwargs={
                'autocommit':True,
                'prepare_threshold': 0,
                'row_factory':dict_row
            },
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

def make_ingestion(
    title:str,
    source_url: str,
    source_type: SourceType,
    content: str,
    ttl_hours: int,
    metadata: dict | None = None,
) -> DocumentIngestion:
    """Construye un DocumentIngestion con hash y fetched_at consistentes."""
    return DocumentIngestion(
        title=title,
        source_url=Url(value=source_url),
        source_type=source_type,
        content=DocumentContent(value=content),
        content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
        fetched_at=datetime.datetime.now(datetime.UTC).isoformat(),
        metadata=metadata or {},
        ttl_hours=TTLHours(value=ttl_hours)
    )


def print_result(label: str, result: IngestResult) -> None:
    print(
        f"  [{label}] chunks_saved={result.chunks_saved} "
        f"skipped_reason={result.skipped_reason}"
    )


def print_hits(hits: Sequence[DocumentChunkMatch]) -> None:
    for hit in hits:
        metadata = hit.metadata or {}
        print(
            f"  -> [{hit.score:.4f}] ({hit.source_type}) "
            f"{metadata.get('title', 'sin titulo')} - {hit.source_url}"
        )
        print(f"\t{hit.content[:100]}")


async def cleanup(store: PgVectorStore) -> None:
    for url in TEST_URLS:
        await store.delete_by_source_url(url)


async def main() -> None:
    embedder = LocalTextEmbedder(embedding_model_name=embedding_settings.embedding_model)
    splitter = get_text_splitter(
        TextSplitterType.LANGCHAIN_RECURSIVE_CHARACTER_TEXT_SPLITTER,
        text_splitter_settings,
    )
    pool = await create_connection_pool()
    store = PgVectorStore(
        dim=database_settings.embedding_dim,
        pool=pool
    )
    ingestor = DocumentIngestor(
        text_embedder=embedder,
        text_splitter=splitter,
        store=store,
        settings=ingestor_settings,
    )

    try:
        print("Cleaning test data ...")
        await cleanup(store)

        cat = make_ingestion(
            'Gatos domésticos',
            TEST_URLS[0],
            SourceType.WEB,
            CAT_CONTENT,
            24,
            {"title": "Gatos domésticos", "author": "equipo-mascotas", "lang": "es"},
        )
        result = await ingestor.ingest(cat)
        print_result("case 1: new ingest", result)
        assert result.skipped_reason is None, f"expected ingest, got {result.skipped_reason}"
        assert result.chunks_saved > 0, "expected at least 1 chunk"

        result = await ingestor.ingest(cat)
        print_result("case 2: same hash", result)
        assert result.skipped_reason == IngestionSkipReason.DOCUMENT_CACHED
        assert result.chunks_saved == 0

        cat_v2_content = (
            "El gato doméstico es un felino de compañía. "
            "Duerme muchas horas y es muy ágil."
        )
        cat_v2 = make_ingestion(
            'Gatos domésticos v2',
            TEST_URLS[0],
            SourceType.YOUTUBE,
            cat_v2_content,
            24,
            {"title": "Gatos domésticos v2", "author": "equipo-mascotas", "lang": "es"},
        )
        result = await ingestor.ingest(cat_v2)
        print_result("case 3: content changed", result)
        assert result.skipped_reason is None
        assert result.chunks_saved > 0
        cat_chunks_v2 = result.chunks_saved

        short = make_ingestion('no title',TEST_URLS[2], SourceType.TWITTER, SHORT_CONTENT,24)
        result = await ingestor.ingest(short)
        print_result("case 4: content too short", result)
        assert result.skipped_reason == IngestionSkipReason.CONTENT_TOO_SHORT
        assert result.chunks_saved == 0

        quantum = make_ingestion(
            "Computación cuántica",
            TEST_URLS[1],
            SourceType.NEWS,
            QUANTUM_CONTENT,
            24,
            {"title": "Computación cuántica", "author": "equipo-tech", "lang": "es"},
        )
        result = await ingestor.ingest(quantum)
        print_result("case 5: second document", result)
        assert result.skipped_reason is None
        quantum_chunks = result.chunks_saved

        print("\nVerifying DB state ...")
        query_embedding = (await embedder.embed(["mascota felina ágil"]))[0]

        all_hits = await store.nearest(query_embedding, max_results=50)
        cat_hits = [h for h in all_hits if h.source_url == TEST_URLS[0]]
        print(f"  chunks in DB for {TEST_URLS[0]}: {len(cat_hits)} (expected {cat_chunks_v2})")
        assert len(cat_hits) == cat_chunks_v2, (
            f"orphan detection: expected {cat_chunks_v2}, got {len(cat_hits)}"
        )

        assert all(h.metadata.get("title") == "Gatos domésticos v2" for h in cat_hits), (
            "metadata not replaced"
        )

        tech_hits = await store.nearest(query_embedding, max_results=50, source_type=SourceType.NEWS)
        print(f"  hits with source_type='GOOGLE_NEWS': {len(tech_hits)}")
        assert all(h.source_type == SourceType.NEWS for h in tech_hits)
        assert len(tech_hits) == quantum_chunks

        print("\nGlobal query: 'mascota felina ágil'")
        print_hits(await store.nearest(query_embedding, max_results=3))

        print("\n✅ All test cases passed")
    finally:
        print("\nCleaning up ...")
        await cleanup(store)
        await pool.close()
        print("Database clean and connection closed")


if __name__ == "__main__":
    asyncio.run(main())