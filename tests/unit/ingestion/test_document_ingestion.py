from __future__ import annotations

import datetime
import hashlib
from collections.abc import Sequence
from unittest.mock import AsyncMock, MagicMock

import pytest

from deep_research_agent.application.dtos.document_chunk_match import DocumentChunkMatch
from deep_research_agent.application.dtos.document_ingestion import DocumentIngestion
from deep_research_agent.application.dtos.ingest_result import IngestResult
from deep_research_agent.application.ports.text_embeder import TextEmbedder
from deep_research_agent.application.ports.text_splitter import TextSplitter
from deep_research_agent.application.ports.vector_store import VectorStore
from deep_research_agent.application.services.ingestion.document_ingestor import (
    DocumentIngestor,
)
from deep_research_agent.config.ingestor import IngestorSettings
from deep_research_agent.domain.value_objects.document_content import DocumentContent
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.url import Url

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
        source_url=Url(value=source_url),
        source_type=source_type,
        content=DocumentContent(value=content),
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

class TestDocumentIngestion:

    @pytest.fixture(scope='function')
    @classmethod
    def vector_store(cls) -> tuple[VectorStore,AsyncMock,AsyncMock]:
        """
        Returns:
            Tuple: VectorStore, mocked_get_content_hash, mocked_replace_document
        """
        mock = MagicMock(spec=VectorStore)
        mocked_get_content_hash = AsyncMock()
        mocked_replace_document = AsyncMock()
        mocked_replace_document_result = MagicMock()
        mocked_replace_document_result.configure_mock(error=None)
        mocked_replace_document.return_value = mocked_replace_document_result
        mock.get_content_hash = mocked_get_content_hash
        mock.replace_document = mocked_replace_document
        return mock,mocked_get_content_hash,mocked_replace_document

    @pytest.fixture(scope='function')
    @classmethod
    def text_embedder(cls) -> tuple[TextEmbedder,AsyncMock]:
        """
        Returns:
            Tuple: TextEmbedder, mocked_embed
        """
        mock = MagicMock(spec=TextEmbedder)
        mocked_embed = AsyncMock()
        mock.embed = mocked_embed
        return mock,mocked_embed

    @pytest.fixture(scope='function')
    @classmethod
    def text_splitter(cls) -> tuple[TextSplitter,MagicMock]:
        """
        Returns:
            Tuple: TextSplitter, mocked_split
        """
        mock = MagicMock(spec=TextSplitter)
        mocked_split = MagicMock()
        mock.split = mocked_split
        return mock,mocked_split

    @pytest.fixture(scope='function')
    @classmethod
    def ingestor_settings(cls) -> IngestorSettings:
        return IngestorSettings(document_min_content_length=50)

    @pytest.mark.asyncio
    async def test_new_ingest(
        self,
        vector_store:tuple[VectorStore,AsyncMock,AsyncMock],
        text_embedder:tuple[TextEmbedder,AsyncMock],
        text_splitter:tuple[TextSplitter,MagicMock],
        ingestor_settings:IngestorSettings
    ):
        store,mocked_get_content_hash,mocked_replace_document = vector_store
        embedder,mocked_embed = text_embedder
        splitter,mocked_split = text_splitter

        ingestor = DocumentIngestor(
            text_splitter=splitter,
            text_embedder=embedder,
            store=store,
            settings=ingestor_settings
        )

        cat = make_ingestion(
            'Gatos domésticos',
            TEST_URLS[0],
            SourceType.WEB,
            CAT_CONTENT,
            {"title": "Gatos domésticos", "author": "equipo-mascotas", "lang": "es"}
        )
        _ = await ingestor.ingest(cat)

        mocked_get_content_hash.assert_awaited_once_with(TEST_URLS[0])
        mocked_replace_document.assert_awaited_once()
        mocked_split.assert_called_once_with(CAT_CONTENT)
        mocked_embed.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_cached_document(
        self,
        vector_store:tuple[VectorStore,AsyncMock,AsyncMock],
        text_embedder:tuple[TextEmbedder,AsyncMock],
        text_splitter:tuple[TextSplitter,MagicMock],
        ingestor_settings:IngestorSettings
    ):
        store,mocked_get_content_hash,mocked_replace_document = vector_store
        embedder,mocked_embed = text_embedder
        splitter,mocked_split = text_splitter

        ingestor = DocumentIngestor(
            text_splitter=splitter,
            text_embedder=embedder,
            store=store,
            settings=ingestor_settings
        )
        cat = make_ingestion(
            'Gatos domésticos',
            TEST_URLS[0],
            SourceType.WEB,
            CAT_CONTENT,
            {"title": "Gatos domésticos", "author": "equipo-mascotas", "lang": "es"}
        )
        mocked_get_content_hash.return_value = cat.content_hash

        _ = await ingestor.ingest(cat)

        mocked_get_content_hash.assert_awaited_once_with(TEST_URLS[0])
        mocked_replace_document.assert_not_awaited()
        mocked_split.assert_not_called()
        mocked_embed.assert_not_awaited()

    @pytest.mark.asyncio
    async def test_content_too_short(
        self,
        vector_store:tuple[VectorStore,AsyncMock,AsyncMock],
        text_embedder:tuple[TextEmbedder,AsyncMock],
        text_splitter:tuple[TextSplitter,MagicMock],
        ingestor_settings:IngestorSettings
    ):
        store,mocked_get_content_hash,mocked_replace_document = vector_store
        embedder,mocked_embed = text_embedder
        splitter,mocked_split = text_splitter

        ingestor = DocumentIngestor(
            text_splitter=splitter,
            text_embedder=embedder,
            store=store,
            settings=ingestor_settings
        )

        short = make_ingestion('no title',TEST_URLS[2], SourceType.TWITTER, SHORT_CONTENT)

        _ = await ingestor.ingest(short)

        mocked_get_content_hash.assert_not_awaited()
        mocked_replace_document.assert_not_awaited()
        mocked_split.assert_not_called()
        mocked_embed.assert_not_awaited()
        