from __future__ import annotations

import logging
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.config.ingestor import IngestorSettings,ingestor_settings

from .ingestion_skip_reason import IngestionSkipReason

from ..ports.text_splitter import TextSplitter
from ..ports.text_embeder import TextEmbedder
from ..ports.vector_store import VectorStore
from ..dtos.document_chunk_record import DocumentChunkRecord
from ..dtos.ingest_result import IngestResult

logger = logging.getLogger(__name__)

class DocumentIngestor:

    def __init__(
            self,
            text_embedder:TextEmbedder,
            text_splitter:TextSplitter,
            store:VectorStore,
            *,
            settings:IngestorSettings=ingestor_settings
        ) -> None:
        self._embedder = text_embedder
        self._splitter = text_splitter
        self._store = store
        self._settings = settings

    async def ingest(self,doc:Document) -> IngestResult:
        content = (doc.content or "").strip()
        if not content or len(content) < self._settings.document_min_content_length:
            logger.debug(
                f"ingest skipped: {IngestionSkipReason.CONTENT_TOO_SHORT}",
                extra={"source_url": doc.source_url, "length": len(content)},
            )
            return IngestResult(chunks_saved=0,skipped_reason=IngestionSkipReason.CONTENT_TOO_SHORT)

        chunks = self._splitter.split(content)
        if not chunks:
            logger.debug(
                'ingest skipped: splitter returned no chunks',
                extra={'source_url':doc.source_url}
            )
            return IngestResult(chunks_saved=0,skipped_reason=IngestionSkipReason.NO_CHUNKS)

        embeddings = await self._embedder.embed(chunks)

        if len(embeddings) != len(chunks):
            raise RuntimeError(
                f"embedder returned {len(embeddings)} vectors for {len(chunks)} chunks "
                f"(source_url={doc.source_url!r})"
            )

        records = [
            DocumentChunkRecord(
                source_url=doc.source_url,
                source_type=doc.source_type,
                chunk_index=i,
                content=chunk_text,
                embedding=vector,
                metadata={**doc.metadata}
            )
            for i,(chunk_text,vector) in enumerate(zip(chunks,embeddings))
        ]

        saved = await self._store.upsert_bulk(records)
        logger.info(
            'ingest ok',
            extra={'source_url':doc.source_url,'chunks':saved}
        )
        return IngestResult(chunks_saved=saved)