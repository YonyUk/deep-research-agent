from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg_pool import AsyncConnectionPool
from redis.asyncio import ConnectionPool

from deep_research_agent.application.ports.data_retriever import DataRetriever
from deep_research_agent.application.ports.document_cache import DocumentCache
from deep_research_agent.application.ports.llm_model import LLMModel
from deep_research_agent.application.ports.subquery_selector import SubQuerySelector
from deep_research_agent.application.ports.text_embeder import TextEmbedder
from deep_research_agent.application.ports.text_splitter import TextSplitter
from deep_research_agent.application.ports.url_content_retriever import (
    URLContentRetriever,
)
from deep_research_agent.application.ports.vector_store import VectorStore
from deep_research_agent.config.cache import CacheSettings
from deep_research_agent.config.cache import cache_settings as c_settings
from deep_research_agent.config.database import database_settings
from deep_research_agent.config.embeding import embedding_settings
from deep_research_agent.config.ingestor import IngestorSettings
from deep_research_agent.config.ingestor import ingestor_settings as i_settings
from deep_research_agent.config.llm import llm_settings
from deep_research_agent.config.redis import redis_settings
from deep_research_agent.config.research_agent import (
    ResearchAgentSettings,
    research_agent_settings,
)
from deep_research_agent.config.text_splitter import text_splitter_settings
from deep_research_agent.domain.repositories.research_session import (
    ResearchSessionRepository,
)
from deep_research_agent.infrastructure.data_retriever.web_data_retriever import (
    WebDataRetriever,
)
from deep_research_agent.infrastructure.document_cache.redis import RedisDocumentCache
from deep_research_agent.infrastructure.embedding.fastembed_local import (
    LocalTextEmbedder,
)
from deep_research_agent.infrastructure.llms.llm_type import LLMType
from deep_research_agent.infrastructure.llms.llms import get_llm
from deep_research_agent.infrastructure.scraping.google_news.google_news_scraper import (
    GoogleNewsScraper,
)
from deep_research_agent.infrastructure.scraping.google_search.google_search_scraper import (
    GoogleSearchScraper,
)
from deep_research_agent.infrastructure.scraping.reddit.reddit_scraper import (
    RedditScraper,
)
from deep_research_agent.infrastructure.scraping.twitter.twitter_scraper import (
    TwitterScraper,
)
from deep_research_agent.infrastructure.scraping.url_content_retrievers import (
    YoutubeURLContentRetriever,
    YRTMixedURLContentRetriever,
)
from deep_research_agent.infrastructure.scraping.youtube.youtube_scraper import (
    YoutubeScraper,
)
from deep_research_agent.infrastructure.subquery_selector.fastembed_subquery_selector import (
    FastEmbedSubQuerySelector,
)
from deep_research_agent.infrastructure.text_splitters.text_splitter_type import (
    TextSplitterType,
)
from deep_research_agent.infrastructure.text_splitters.text_splitters import (
    get_text_splitter,
)
from deep_research_agent.infrastructure.vector_store.pgvector_store import PgVectorStore


@dataclass(frozen=True)
class ResearchContext:
    llm: LLMModel
    text_embedder: TextEmbedder
    text_splitter: TextSplitter
    repository: ResearchSessionRepository
    vector_store: VectorStore
    document_cache: DocumentCache
    session_id: UUID
    user_id: UUID
    data_retriever: DataRetriever
    settings: ResearchAgentSettings
    cache_settings: CacheSettings
    ingestor_settings: IngestorSettings
    subquery_selector: SubQuerySelector
    url_content_retriever: URLContentRetriever


def get_context(
    *,
    user_id: UUID,
    session_id: UUID,
    postgres_connection_pool: AsyncConnectionPool[AsyncConnection[DictRow]],
    redis_connection_pool: ConnectionPool,
    repository: ResearchSessionRepository,
    llm: LLMModel | None = None,
    text_embedder: TextEmbedder | None = None,
    text_splitter: TextSplitter | None = None,
    vector_store: VectorStore | None = None,
    document_cache: DocumentCache | None = None,
    data_retriever: DataRetriever | None = None,
    url_content_retriever: URLContentRetriever | None = None,
    subquery_selector: SubQuerySelector | None = None,
    settings: ResearchAgentSettings | None = None,
    cache_settings: CacheSettings | None = None,
    ingestor_settings: IngestorSettings | None = None,
) -> ResearchContext:
    concrete_text_embedder = text_embedder or LocalTextEmbedder(
        embedding_model_name=embedding_settings.embedding_model
    )
    return ResearchContext(
        user_id=user_id,
        session_id=session_id,
        repository=repository,
        llm=llm
        or get_llm(settings=llm_settings, llm_type=LLMType.CUSTOM_KAGGLE_HOSTED),
        text_embedder=concrete_text_embedder,
        text_splitter=text_splitter
        or get_text_splitter(
            splitter=TextSplitterType.LANGCHAIN_RECURSIVE_CHARACTER_TEXT_SPLITTER,
            settings=text_splitter_settings,
        ),
        vector_store=vector_store
        or PgVectorStore(
            pool=postgres_connection_pool, dim=database_settings.embedding_dim
        ),
        document_cache=document_cache
        or RedisDocumentCache(pool=redis_connection_pool, settings=redis_settings),
        data_retriever=data_retriever
        or WebDataRetriever(
            web_scrapers=[
                (20, GoogleNewsScraper()),
                (20, GoogleSearchScraper()),
                (10, RedditScraper()),
                (5, TwitterScraper()),
                (5, YoutubeScraper()),
            ],
            url_scraper=YoutubeURLContentRetriever(),
        ),
        url_content_retriever=url_content_retriever or YRTMixedURLContentRetriever(),
        subquery_selector=subquery_selector
        or FastEmbedSubQuerySelector(text_embedder=concrete_text_embedder),
        settings=settings or research_agent_settings,
        cache_settings=cache_settings or c_settings,
        ingestor_settings=ingestor_settings or i_settings,
    )
