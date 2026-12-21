from __future__ import annotations

from urllib.parse import urlparse,unquote,urljoin
import asyncio
from typing import Sequence

from courlan import lang_filter
from langdetect import detect
from langgraph.runtime import Runtime

from deep_research_agent.application.dtos.document_ingestion import DocumentIngestion
from deep_research_agent.application.dtos.ingest_result import IngestResult
from deep_research_agent.application.services.ingestion.document_ingestor import (
    DocumentIngestor,
)
from deep_research_agent.application.services.ingestion.ingestion_skip_reason import (
    IngestionSkipReason,
)
from deep_research_agent.config.cache import CacheSettings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours

from ..context import ResearchContext
from ..state import IngestionError, RelatedUrl, ResearchState, RetrievalError

def get_related_urls(source_url:str,depth,urls:list[str]) -> list[RelatedUrl]:
    # gets the language code
    lang_code:str = detect(source_url)
    # filters the urls by language code
    links = [url for url in urls if lang_filter(url=url,language=lang_code,strict=True)]
    # gets the final component
    clean_links_splitted = [[s for s in urlparse(link).path.split('/') if s] for link in links]
    clean_parts = [unquote(parts[-1]) for parts in clean_links_splitted if parts]

    result = []
    return result

def get_ttl(source_type: SourceType, settings: CacheSettings) -> TTLHours:
    result = {
        SourceType.NEWS: settings.cache_google_news_document_ttl,
        SourceType.REDDIT: settings.cache_reddit_document_ttl,
        SourceType.TWITTER: settings.cache_twitter_document_ttl,
        SourceType.WEB: settings.cache_web_document_ttl,
        SourceType.YOUTUBE: settings.cache_youtube_document_ttl,
    }
    return TTLHours(value=result[source_type])


async def _ingest_one(
    document: Document, ingestor: DocumentIngestor, context: ResearchContext
) -> IngestResult:
    cached = await context.document_cache.get(document.source_url.value)
    if cached is None:
        ingestion = DocumentIngestion.from_content(
            title=document.title,
            source_type=document.source_type.value,
            source_url=document.source_url.value,
            content=document.content.value,
            fetched_at=document.fetched_at,
            metadata=document.metadata,
            ttl_hours=document.ttl_hours
            or get_ttl(document.source_type, context.cache_settings),
        )
        return await ingestor.ingest(ingestion)
    return IngestResult(
        chunks_saved=0, skipped_reason=IngestionSkipReason.DOCUMENT_CACHED
    )


async def _ingest_data(
    data: Sequence[Document], context: ResearchContext
) -> list[IngestionError]:
    errors: list[IngestionError] = []
    ingestor = DocumentIngestor(
        text_embedder=context.text_embedder,
        text_splitter=context.text_splitter,
        store=context.vector_store,
        settings=context.ingestor_settings,
    )

    ingest_jobs = [_ingest_one(document, ingestor, context) for document in data]

    ingest_results = await asyncio.gather(*ingest_jobs, return_exceptions=True)
    for document, ingest_result in zip(data, ingest_results):
        if isinstance(ingest_result, BaseException):
            errors.append(
                IngestionError(
                    source_url=document.source_url.value, message=str(ingest_result)
                )
            )
        elif ingest_result.skipped_reason is not None:
            if ingest_result.skipped_reason == IngestionSkipReason.CONTENT_TOO_SHORT:
                errors.append(
                    IngestionError(
                        source_url=document.source_url.value,
                        message="Content too short",
                    )
                )
            elif ingest_result.skipped_reason == IngestionSkipReason.NO_CHUNKS:
                errors.append(
                    IngestionError(
                        source_url=document.source_url.value,
                        message="No chunks extracted",
                    )
                )
    return errors


async def run(state: ResearchState, runtime: Runtime[ResearchContext]) -> ResearchState:
    sub_questions = state.get("sub_questions")

    if not sub_questions:
        return {
            "retrieval_errors": [
                RetrievalError(
                    sub_question_id="no-sub-question",
                    message="No sub question received",
                )
            ]
        }

    retrieval_errors: list[RetrievalError] = []
    documents: list[Document] = []
    retrieval_tasks = [
        asyncio.wait_for(
            runtime.context.data_retriever.retrieve(sub_question["text"]),
            runtime.context.settings.research_agent_scraping_timeout,
        )
        for sub_question in sub_questions
    ]

    sub_questions_results = await asyncio.gather(
        *retrieval_tasks, return_exceptions=True
    )
    for sub_question, results in zip(sub_questions, sub_questions_results):
        if isinstance(results, BaseException):
            error_message = ""
            if isinstance(results, TimeoutError):
                error_message = "timeout limit exceded"
            else:
                error_message = str(results)
            retrieval_errors.append(
                RetrievalError(
                    sub_question_id=sub_question["id"], message=error_message
                )
            )
        else:
            documents.extend(results)

    ingestion_errors = await _ingest_data(documents, runtime.context)
    return {"retrieval_errors": retrieval_errors, "ingestion_errors": ingestion_errors}
