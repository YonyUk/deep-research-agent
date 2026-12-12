from __future__ import annotations

import asyncio
import datetime
import hashlib
from typing import Sequence

from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.application.dtos.document_ingestion import DocumentIngestion
from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.application.dtos.ingest_result import IngestResult
from deep_research_agent.application.services.document_ingestor import DocumentIngestor
from deep_research_agent.application.services.ingestion_skip_reason import IngestionSkipReason
from deep_research_agent.config.database import database_settings
from deep_research_agent.config.embeding import embedding_settings
from deep_research_agent.config.ingestor import ingestor_settings
from deep_research_agent.config.text_splitter import text_splitter_settings
from deep_research_agent.infrastructure.embedding.fastembed_local import LocalTextEmbedder
from deep_research_agent.infrastructure.text_splitters.TextSplitterType import TextSplitterType
from deep_research_agent.infrastructure.text_splitters.text_splitters import get_text_splitter
from deep_research_agent.infrastructure.vectore_store.pgvector_store import PgVectorStore

TEST_URLS = [
    "https://test.example/animals/cat",
    "https://test.example/tech/quantum",
    "https://test.example/short/tiny",
]

# Contenido largo (varios chunks), con suficiente texto para que el
# splitter produzca >1 chunk si está configurado con chunk_size razonable.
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


def make_ingestion(
    title:str,
    source_url: str,
    source_type: SourceType,
    content: str,
    metadata: dict | None = None,
) -> DocumentIngestion:
    """Construye un DocumentIngestion con hash y fetched_at consistentes."""
    return DocumentIngestion(
        title=title,
        source_url=source_url,
        source_type=source_type,
        content=content,
        content_hash=hashlib.sha256(content.encode("utf-8")).hexdigest(),
        fetched_at=datetime.datetime.now(datetime.UTC).isoformat(),
        metadata=metadata or {},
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
    # ------------------------------------------------------------------
    # 1. Composition root (lo que ya tenías)
    # ------------------------------------------------------------------
    embedder = LocalTextEmbedder(embedding_model_name=embedding_settings.embedding_model)
    splitter = get_text_splitter(
        TextSplitterType.LANGCHAIN_RECURSIVE_CHARACTER_TEXT_SPLITTER,
        text_splitter_settings,
    )
    store = PgVectorStore(dsn=database_settings.postgres_dsn, dim=database_settings.embedding_dim)
    ingestor = DocumentIngestor(
        text_embedder=embedder,
        text_splitter=splitter,
        store=store,
        settings=ingestor_settings,
    )

    try:
        print("Cleaning test data ...")
        await cleanup(store)

        # --------------------------------------------------------------
        # Caso 1: documento válido → ingesta exitosa
        # --------------------------------------------------------------
        cat = make_ingestion(
            'Gatos domésticos',
            TEST_URLS[0],
            SourceType.WEB,
            CAT_CONTENT,
            {"title": "Gatos domésticos", "author": "equipo-mascotas", "lang": "es"},
        )
        result = await ingestor.ingest(cat)
        print_result("caso 1: ingesta nueva", result)
        assert result.skipped_reason is None, f"expected ingesta, got {result.skipped_reason}"
        assert result.chunks_saved > 0, "expected at least 1 chunk"
        cat_chunks = result.chunks_saved

        # --------------------------------------------------------------
        # Caso 2: reingesta con MISMO hash → DOCUMENT_CACHED
        # --------------------------------------------------------------
        result = await ingestor.ingest(cat)
        print_result("caso 2: mismo hash", result)
        assert result.skipped_reason == IngestionSkipReason.DOCUMENT_CACHED
        assert result.chunks_saved == 0

        # --------------------------------------------------------------
        # Caso 3: reingesta con contenido DISTINTO → replace exitoso
        # El nuevo contenido produce menos chunks (si el splitter está
        # configurado así). El replace debe dejar exactamente los nuevos.
        # --------------------------------------------------------------
        cat_v2_content = (
            "El gato doméstico es un felino de compañía. "
            "Duerme muchas horas y es muy ágil."
        )
        cat_v2 = make_ingestion(
            'Gatos domésticos v2',
            TEST_URLS[0],
            SourceType.YOUTUBE,
            cat_v2_content,
            {"title": "Gatos domésticos v2", "author": "equipo-mascotas", "lang": "es"},
        )
        result = await ingestor.ingest(cat_v2)
        print_result("caso 3: contenido cambiado", result)
        assert result.skipped_reason is None
        assert result.chunks_saved > 0
        cat_chunks_v2 = result.chunks_saved

        # --------------------------------------------------------------
        # Caso 4: contenido demasiado corto → CONTENT_TOO_SHORT
        # --------------------------------------------------------------
        short = make_ingestion('no title',TEST_URLS[2], SourceType.TWITTER, SHORT_CONTENT)
        result = await ingestor.ingest(short)
        print_result("caso 4: contenido corto", result)
        assert result.skipped_reason == IngestionSkipReason.CONTENT_TOO_SHORT
        assert result.chunks_saved == 0

        # --------------------------------------------------------------
        # Caso 5: segundo documento (otro source_type) para probar filtros
        # --------------------------------------------------------------
        quantum = make_ingestion(
            "Computación cuántica",
            TEST_URLS[1],
            SourceType.NEWS,
            QUANTUM_CONTENT,
            {"title": "Computación cuántica", "author": "equipo-tech", "lang": "es"},
        )
        result = await ingestor.ingest(quantum)
        print_result("caso 5: segundo documento", result)
        assert result.skipped_reason is None
        quantum_chunks = result.chunks_saved

        # --------------------------------------------------------------
        # Verificación de estado en la DB
        # --------------------------------------------------------------
        print("\nVerificando estado en la DB ...")
        # Tras el caso 3, el doc cat debe tener EXACTAMENTE cat_chunks_v2
        # chunks, no los cat_chunks originales (no debe haber huérfanos).
        query_embedding = (await embedder.embed(["mascota felina ágil"]))[0]

        all_hits = await store.nearest(query_embedding, max_results=50)
        cat_hits = [h for h in all_hits if h.source_url == TEST_URLS[0]]
        print(f"  chunks en DB para {TEST_URLS[0]}: {len(cat_hits)} (esperado {cat_chunks_v2})")
        assert len(cat_hits) == cat_chunks_v2, (
            f"orphan detection: expected {cat_chunks_v2}, got {len(cat_hits)}"
        )

        # El título debe ser el de v2, no el de v1 (el replace actualizó metadata)
        assert all(h.metadata.get("title") == "Gatos domésticos v2" for h in cat_hits), (
            "metadata not replaced"
        )

        # Filtro por source_type
        tech_hits = await store.nearest(query_embedding, max_results=50, source_type=SourceType.NEWS)
        print(f"  hits con source_type='GOOGLE_NEWS': {len(tech_hits)}")
        assert all(h.source_type == SourceType.NEWS for h in tech_hits)
        assert len(tech_hits) == quantum_chunks

        # Query con similitud
        print(f"\nGlobal query: 'mascota felina ágil'")
        print_hits(await store.nearest(query_embedding, max_results=3))

        print("\n✅ Todos los casos pasaron")
    finally:
        # --------------------------------------------------------------
        # Cleanup + close SIEMPRE, incluso si un assert falla
        # --------------------------------------------------------------
        print("\nCleaning up ...")
        await cleanup(store)
        await store.close()
        print("Database clean and connection closed")


if __name__ == "__main__":
    asyncio.run(main())