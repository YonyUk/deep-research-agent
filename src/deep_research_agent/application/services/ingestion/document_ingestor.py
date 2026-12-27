from __future__ import annotations

import logging

from deep_research_agent.config.ingestor import IngestorSettings

from ...dtos.document_chunk_record import DocumentChunkRecord
from ...dtos.document_ingestion import DocumentIngestion
from ...dtos.document_replacement import DocumentReplacement
from ...dtos.ingest_result import IngestResult
from ...ports.text_embeder import TextEmbedder
from ...ports.text_splitter import TextSplitter
from ...ports.vector_store import VectorStore
from .ingestion_skip_reason import IngestionSkipReason

logger = logging.getLogger(__name__)


class DocumentIngestor:
    def __init__(
        self,
        text_embedder: TextEmbedder,
        text_splitter: TextSplitter,
        store: VectorStore,
        *,
        settings: IngestorSettings,
    ) -> None:
        self._embedder = text_embedder
        self._splitter = text_splitter
        self._store = store
        self._settings = settings

    async def ingest(self, doc: DocumentIngestion) -> IngestResult:
        """
        Ingests a document: validates, divides, embeddes and persists its chunks.

        Fast-path: if the hash of the content matchs with the cached one,
        no process is performed. The store re-verifies the hash in an atomic way,
        so a race condition with another process returns DOCUMENT_CACHED instead of fail.

        Args:
            doc (DocumentIngestion):

        Returns:
            IngestResult:

        Raises:
            RuntimeError: if the embedder returns a number of vectors distinct to the chunks,
            or if the store reports an error.
        """
        logger.info(f"Starting ingestion for document {doc.source_url}")
        content = (doc.content.value or "").strip()
        if not content or len(content) < self._settings.document_min_content_length:
            logger.debug(
                f"ingest skipped for {doc.source_url}: content too short",
                extra={
                    "source_url": doc.source_url,
                    "length": len(content),
                    "reason": IngestionSkipReason.CONTENT_TOO_SHORT.value,
                },
            )
            return IngestResult(
                chunks_saved=0, skipped_reason=IngestionSkipReason.CONTENT_TOO_SHORT
            )

        content_hash = await self._store.get_content_hash(doc.source_url.value)
        if content_hash == doc.content_hash:
            logger.debug(
                f"ingest skipped for {doc.source_url}: document cached",
                extra={
                    "source_url": doc.source_url,
                    "reason": IngestionSkipReason.DOCUMENT_CACHED.value,
                },
            )
            return IngestResult(
                chunks_saved=0, skipped_reason=IngestionSkipReason.DOCUMENT_CACHED
            )

        chunks = self._splitter.split(content)
        if not chunks:
            logger.debug(
                f"ingest skipped for {doc.source_url}: splitter returned no chunks",
                extra={
                    "source_url": doc.source_url,
                    "reason": IngestionSkipReason.NO_CHUNKS.value,
                },
            )
            return IngestResult(
                chunks_saved=0, skipped_reason=IngestionSkipReason.NO_CHUNKS
            )

        embeddings = await self._embedder.embed(chunks)

        if len(embeddings) != len(chunks):
            raise RuntimeError(
                f"embedder returned {len(embeddings)} vectors for {len(chunks)} chunks "
                f"(source_url={doc.source_url!r})"
            )

        records = [
            DocumentChunkRecord(
                source_url=doc.source_url.value,
                source_type=doc.source_type,
                chunk_index=i,
                content=chunk_text,
                embedding=vector,
            )
            for i, (chunk_text, vector) in enumerate(
                zip(chunks, embeddings, strict=True)
            )
        ]

        doc_replacement = DocumentReplacement(
            source_url=doc.source_url,
            content_hash=doc.content_hash,
            source_type=doc.source_type,
            fetched_at=doc.fetched_at,
            metadata={**doc.metadata},
            records=records,
            ttl_hours=doc.ttl_hours,
        )

        result = await self._store.replace_document(doc_replacement)

        if result.error is not None:
            raise RuntimeError(
                f"replace_document failed for {doc.source_url!r}: {result.error}"
            )

        if not result.changed:
            logger.debug(
                f"ingest skipped for {doc.source_url}: document cached by concurrent writer",
                extra={
                    "source_url": doc.source_url,
                    "reason": IngestionSkipReason.DOCUMENT_CACHED.value,
                },
            )
            return IngestResult(
                chunks_saved=0, skipped_reason=IngestionSkipReason.DOCUMENT_CACHED
            )

        logger.info(
            f"ingest of {doc.source_url} ok",
            extra={"source_url": doc.source_url, "chunks": result.chunks_saved},
        )
        return IngestResult(chunks_saved=result.chunks_saved)
