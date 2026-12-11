from __future__ import annotations

import logging
from deep_research_agent.config.ingestor import IngestorSettings,ingestor_settings

from .ingestion_skip_reason import IngestionSkipReason

from ..ports.text_splitter import TextSplitter
from ..ports.text_embeder import TextEmbedder
from ..ports.vector_store import VectorStore
from ..dtos.document_chunk_record import DocumentChunkRecord
from ..dtos.ingest_result import IngestResult
from ..dtos.document_ingestion import DocumentIngestion
from ..dtos.document_replacement import DocumentReplacement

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

    async def ingest(self,doc:DocumentIngestion) -> IngestResult:

        content = (doc.content or "").strip()
        if not content or len(content) < self._settings.document_min_content_length:
            logger.debug(
                f"ingest skipped: {IngestionSkipReason.CONTENT_TOO_SHORT}",
                extra={"source_url": doc.source_url, "length": len(content)},
            )
            return IngestResult(chunks_saved=0,skipped_reason=IngestionSkipReason.CONTENT_TOO_SHORT)
        
        
        content_hash = await self._store.get_content_hash(doc.source_url)
        if content_hash == doc.content_hash:
            logger.debug(
                f'ingest skipped: {IngestionSkipReason.DOCUMENT_CACHED}',
                extra={'source_url':doc.source_url}
            )
            return IngestResult(
                chunks_saved=0,skipped_reason=IngestionSkipReason.DOCUMENT_CACHED
            )
        
        chunks = self._splitter.split(content)
        if not chunks:
            logger.debug(
                'ingest skipped: splitter returned no chunks',
                extra={'source_url':doc.source_url}
            )
            return IngestResult(chunks_saved=0,skipped_reason=IngestionSkipReason.NO_CHUNKS)

        embeddings = await self._embedder.embed(chunks)

        if len(embeddings) != len(chunks):
            logger.error(
                f"embedder returned {len(embeddings)} vectors for {len(chunks)} chunks "
                f"(source_url={doc.source_url!r})"
            )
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
                embedding=vector
            )
            for i,(chunk_text,vector) in enumerate(zip(chunks,embeddings,strict=True))
        ]

        doc_replacement = DocumentReplacement(
            source_url=doc.source_url,
            content_hash=doc.content_hash,
            source_type=doc.source_type,
            fetched_at=doc.fetched_at,
            metadata={**doc.metadata},
            records=records
        )

        result = await self._store.replace_document(doc_replacement)
        if not result.changed and result.error is not None:
            logger.error(
                'The ingestion was not successfully',
                extra={'source_url':doc.source_url,'error':result.error}
            )
            raise RuntimeError(f'The ingestion was not successfully by the following reason: "{result.error}"')
        logger.info(
            'ingest ok',
            extra={'source_url':doc.source_url,'chunks':result.chunks_saved}
        )
        return IngestResult(chunks_saved=result.chunks_saved)