from __future__ import annotations

import asyncio
import hashlib
import logging
from collections.abc import Sequence
from typing import Literal
from urllib.parse import unquote, urlparse

from courlan import lang_filter
from disarm import canonicalize, collapse_whitespace, strip_obfuscation
from langdetect import LangDetectException, detect
from langgraph.runtime import Runtime
from multimark import markdown_to_plaintext

from deep_research_agent.application.dtos.document_ingestion import DocumentIngestion
from deep_research_agent.application.dtos.ingest_result import IngestResult
from deep_research_agent.application.ports.document_cache import DocumentCache
from deep_research_agent.application.ports.subquery_selector import SubQuerySelector
from deep_research_agent.application.ports.vector_store import VectorStore
from deep_research_agent.application.services.ingestion.document_ingestor import (
    DocumentIngestor,
)
from deep_research_agent.application.services.ingestion.ingestion_skip_reason import (
    IngestionSkipReason,
)
from deep_research_agent.config.cache import CacheSettings
from deep_research_agent.config.research_agent import ResearchAgentSettings
from deep_research_agent.domain.entities.document import Document
from deep_research_agent.domain.exceptions import EmptyDocumentError
from deep_research_agent.domain.value_objects.source_type import SourceType
from deep_research_agent.domain.value_objects.ttl_hours import TTLHours

from ..context import ResearchContext
from ..state import (
    IngestionError,
    RelatedUrl,
    ResearchState,
    RetrievalError,
    SubQuestion,
)

NODE_NAME = "Retriever"

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    cleaned = strip_obfuscation(text)
    cleaned = collapse_whitespace(cleaned)
    cleaned = canonicalize(cleaned)
    # second pass
    cleaned = markdown_to_plaintext(cleaned)
    cleaned = strip_obfuscation(cleaned)
    cleaned = collapse_whitespace(cleaned)
    cleaned = canonicalize(cleaned)
    return cleaned


def map_language(urls: list[str], lang_code: str | None = None) -> dict[int, str]:
    return {
        index: url
        for index, url in enumerate(urls)
        if lang_filter(url=url, language=lang_code, strict=lang_code is not None)
    }


async def get_related_urls(
    original_subquestion: SubQuestion,
    source_url: str,
    urls: list[str],
    depth: int,
    selector: SubQuerySelector,
    settings: ResearchAgentSettings,
) -> list[RelatedUrl]:
    # gets the language code
    lang_code: str | None = None
    try:
        lang_code = await asyncio.to_thread(detect, source_url)
    except LangDetectException as ex:
        logger.debug(
            f"Couldn't detect language code for document {source_url}",
            extra={"error_message": str(ex)},
        )
    # filters the urls by language code
    links = await asyncio.to_thread(map_language, urls, lang_code)
    # gets the final component
    clean_links_splitted = {
        index: [s for s in urlparse(link).path.split("/") if s]
        for index, link in links.items()
    }
    clean_parts = {
        index: unquote(parts[-1]).replace("/", " ").replace("-", " ").replace("_", " ")
        for index, parts in clean_links_splitted.items()
        if parts
    }
    real_url_to_sub_query = {
        sub_search: links[index] for index, sub_search in clean_parts.items()
    }
    logger.info(f"Starting url extraction from {source_url}")
    selected_sub_queries = await selector.select(
        query=original_subquestion["text"],
        sub_queries=list(real_url_to_sub_query.keys()),
        max_results=settings.research_agent_max_subqueries,
        threshold=settings.research_agent_subqueries_threshold,
    )
    logger.info("Url extracting ok")
    return [
        RelatedUrl(
            processed=False,
            depth=depth + 1,
            url=real_url_to_sub_query[subquery],
            subquestion_id=original_subquestion["id"],
        )
        for subquery in selected_sub_queries
    ]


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
    document: Document,
    ingestor: DocumentIngestor,
    document_cache: DocumentCache,
    cache_settings: CacheSettings,
    vector_store: VectorStore,
) -> IngestResult:
    logger.info(
        f"Cleaning text from {document.source_url}, doc length: {len(document.content.value)}"
    )
    content = await asyncio.to_thread(clean_text, document.content.value)
    logger.info(f"Text cleaned for {document.source_url}")
    doc_cached = await document_cache.get(document.source_url.value)
    content_hash = await vector_store.get_content_hash(document.source_url.value)
    cached = (
        doc_cached
        and content_hash == hashlib.sha256(content.encode("utf-8")).hexdigest()
    )
    if not cached:
        ingestion = DocumentIngestion.from_content(
            title=document.title,
            source_type=document.source_type.value,
            source_url=document.source_url.value,
            content=content,
            fetched_at=document.fetched_at,
            metadata=document.metadata,
            ttl_hours=document.ttl_hours
            or get_ttl(document.source_type, cache_settings),
        )
        return await ingestor.ingest(ingestion)
    logger.info(f"Document {document.source_url} cached")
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

    ingest_jobs = [
        _ingest_one(
            document,
            ingestor,
            context.document_cache,
            context.cache_settings,
            context.vector_store,
        )
        for document in data
    ]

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


async def _expand_search(
    sub_questions: list[SubQuestion],
    sub_questions_results: list[Sequence[Document] | BaseException],
    context: ResearchContext,
) -> tuple[list[RetrievalError], list[IngestionError], list[RelatedUrl], list[str]]:
    retrieval_errors: list[RetrievalError] = []
    documents: list[Document] = []
    missed_branches: list[str] = []
    subsearch_jobs = []
    for sub_question, results in zip(sub_questions, sub_questions_results):
        if isinstance(results, BaseException):
            error_message = ""
            if isinstance(results, TimeoutError):
                error_message = "timeout limit exceded"
                logger.error("timeout limit exceded")
            elif isinstance(results, EmptyDocumentError):
                error_message = f"No content extracted from {results.url}"
                logger.error(f"No content extracted from {results.url}")
            else:
                error_message = str(results)
            retrieval_errors.append(
                RetrievalError(
                    sub_question_id=sub_question["id"], message=error_message
                )
            )
            sub_question["status"] = "failed"
            missed_branches.append(sub_question["id"])
        else:
            sub_question["status"] = "retrieved"
            if not results:
                missed_branches.append(sub_question["id"])
                retrieval_errors.append(
                    RetrievalError(
                        sub_question_id=sub_question["id"],
                        message="No documents retrieved for this sub-question",
                    )
                )
            for result in results:
                if result.source_type == SourceType.WEB:
                    subsearch_jobs.append(
                        get_related_urls(
                            sub_question,
                            result.source_url.value,
                            result.metadata["related_urls"],
                            0,
                            context.subquery_selector,
                            context.settings,
                        )
                    )
            documents.extend(results)
    ingestion_errors = await _ingest_data(documents, context)
    subsearchs_lists = await asyncio.gather(*subsearch_jobs, return_exceptions=True)
    related_urls: list[RelatedUrl] = []
    for subsearch_list in subsearchs_lists:
        if subsearch_list and not isinstance(subsearch_list, BaseException):
            related_urls.extend(subsearch_list)
    return retrieval_errors, ingestion_errors, related_urls, missed_branches


async def _expand_sub_question_sources_with_related_urls(
    sub_question: SubQuestion,
    related_urls: list[RelatedUrl],
    depth: int,
    context: ResearchContext,
) -> tuple[
    list[RetrievalError],
    list[IngestionError],
    list[RelatedUrl],
    Literal["retrieved", "failed"],
]:

    jobs = [
        context.url_content_retriever.get_content(url["url"]) for url in related_urls
    ]
    raw_documents = await asyncio.gather(*jobs, return_exceptions=True)
    documents = [doc for doc in raw_documents if not isinstance(doc, BaseException)]
    retrieval_errors = [
        RetrievalError(
            sub_question_id=sub_question["id"],
            message=f"Error getting content from {url['url']}",
        )
        for url, doc in zip(related_urls, raw_documents)
        if isinstance(doc, BaseException)
    ]
    ingestion_errors = await _ingest_data(documents, context)
    subsearch_jobs = [
        get_related_urls(
            sub_question,
            doc.source_url.value,
            doc.metadata["related_urls"],
            depth + 1,
            context.subquery_selector,
            context.settings,
        )
        for doc in documents
        if doc.source_type == SourceType.WEB
    ]
    subsearchs_lists = await asyncio.gather(*subsearch_jobs, return_exceptions=True)
    new_related_urls: list[RelatedUrl] = []
    for subsearch_list in subsearchs_lists:
        if subsearch_list and not isinstance(subsearch_list, BaseException):
            new_related_urls.extend(subsearch_list)
    return (
        retrieval_errors,
        ingestion_errors,
        new_related_urls,
        "failed"
        if not documents or len(ingestion_errors) == len(documents)
        else "retrieved",
    )


async def _expand_sources_with_related_urls(
    sub_questions: list[SubQuestion],
    related_urls: list[RelatedUrl],
    context: ResearchContext,
) -> tuple[list[RetrievalError], list[IngestionError], list[RelatedUrl], list[str]]:
    retrieval_errors: list[RetrievalError] = []
    missed_branches: list[str] = []
    current_ingestion_errors: list[IngestionError] = []
    current_related_urls: list[RelatedUrl] = []
    for sq in sub_questions:
        sq["status"] = "retrieved"
        urls = [
            url
            for url in related_urls
            if url["subquestion_id"] == sq["id"]
            and not url["processed"]
            and url["depth"] < context.settings.research_agent_subqueries_depth
        ]
        if urls:
            depth = urls[0]["depth"]
            (
                errors,
                ingestion_errors,
                new_related_urls,
                status,
            ) = await _expand_sub_question_sources_with_related_urls(
                sq, urls, depth, context
            )
            retrieval_errors.extend(errors)
            current_ingestion_errors.extend(ingestion_errors)
            current_related_urls.extend(new_related_urls)
            sq["status"] = status
            if len(errors) == len(urls):
                missed_branches.append(sq["text"])
    return (
        retrieval_errors,
        current_ingestion_errors,
        current_related_urls,
        missed_branches,
    )


async def route_after_retrieve_router(
    state: ResearchState,
) -> Literal["continue", "reformulate"]:
    if state.get("reformulate", False):
        return "reformulate"
    return "continue"


async def run(state: ResearchState, runtime: Runtime[ResearchContext]) -> dict:
    logger.info(f"NODE {NODE_NAME} STARTED")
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

    pending_sub_questions = [sq for sq in sub_questions if sq["status"] == "pending"]

    if not pending_sub_questions:
        related_urls = state.get("related_urls", [])
        pending_sub_questions = [
            sq
            for sq in sub_questions
            if sq["id"] in state.get("sub_questions_to_reformulate", [])
        ]
        (
            retrieval_errors,
            ingestion_errors,
            related_urls,
            missed_branches,
        ) = await _expand_sources_with_related_urls(
            pending_sub_questions, related_urls, runtime.context
        )
        if not related_urls:
            return {"reformulate": True}
        return {
            "retrieval_errors": retrieval_errors,
            "ingestion_errors": ingestion_errors,
            "related_urls": related_urls,
            "missed_branches": missed_branches,
            "sub_questions": sub_questions,
        }

    retrieval_tasks = [
        asyncio.wait_for(
            runtime.context.data_retriever.retrieve(sub_question["text"]),
            runtime.context.settings.research_agent_scraping_timeout,
        )
        for sub_question in pending_sub_questions
    ]
    sub_questions_results = await asyncio.gather(
        *retrieval_tasks, return_exceptions=True
    )

    (
        retrieval_errors,
        ingestion_errors,
        related_urls,
        missed_branches,
    ) = await _expand_search(
        pending_sub_questions, sub_questions_results, runtime.context
    )

    return {
        "retrieval_errors": retrieval_errors,
        "ingestion_errors": ingestion_errors,
        "related_urls": related_urls,
        "missed_branches": missed_branches,
        "sub_questions": sub_questions,
    }
