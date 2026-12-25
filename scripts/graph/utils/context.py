import uuid

from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg_pool import AsyncConnectionPool
from redis.asyncio import ConnectionPool

from deep_research_agent.config.database import database_settings
from deep_research_agent.config.embeding import embedding_settings
from deep_research_agent.config.llm import llm_settings
from deep_research_agent.config.redis import redis_settings
from deep_research_agent.config.text_splitter import text_splitter_settings
from deep_research_agent.config.research_agent import research_agent_settings
from deep_research_agent.config.cache import cache_settings
from deep_research_agent.config.ingestor import ingestor_settings
from deep_research_agent.application.ports.data_retriever import DataRetriever
from deep_research_agent.application.ports.llm_model import LLMModel
from deep_research_agent.domain.repositories.research_session import ResearchSessionRepository
from deep_research_agent.infrastructure.document_cache.redis import RedisDocumentCache
from deep_research_agent.infrastructure.embedding.fastembed_local import LocalTextEmbedder
from deep_research_agent.infrastructure.graphs.research.context import ResearchContext
from deep_research_agent.infrastructure.llms.llm_type import LLMType
from deep_research_agent.infrastructure.llms.llms import get_llm
from deep_research_agent.infrastructure.persistence.postgres_research_session_repository import PostgresResearchSessionRepository
from deep_research_agent.infrastructure.subquery_selector.fastembed_subquery_selector import FastEmbedSubQuerySelector
from deep_research_agent.infrastructure.text_splitters.text_splitter_type import TextSplitterType
from deep_research_agent.infrastructure.text_splitters.text_splitters import get_text_splitter
from deep_research_agent.infrastructure.vector_store.pgvector_store import PgVectorStore
from deep_research_agent.infrastructure.scraping.url_content_retrievers import YRTMixedURLContentRetriever


def make_context(
    *,
    data_retriever:DataRetriever,
    session_id: uuid.UUID | None = None,
    user_id: uuid.UUID | None = None,
    llm:LLMModel | None = None,
    repository:ResearchSessionRepository | None = None,
    pool:AsyncConnectionPool[AsyncConnection[DictRow]],
) -> ResearchContext:
    return ResearchContext(
        llm=llm or get_llm(llm_settings,LLMType.CUSTOM_KAGGLE_HOSTED),
        text_embedder=LocalTextEmbedder(embedding_model_name=embedding_settings.embedding_model),
        repository=repository or PostgresResearchSessionRepository(pool),
        vector_store=PgVectorStore(dim=database_settings.embedding_dim,pool=pool),
        document_cache=RedisDocumentCache(
            pool=ConnectionPool.from_url(
                redis_settings.redis_url,
                decode_responses=True
            ),
            settings=redis_settings
        ),
        session_id=session_id or uuid.uuid4(),
        user_id=user_id or uuid.uuid4(),
        text_splitter=get_text_splitter(
            splitter=TextSplitterType.LANGCHAIN_RECURSIVE_CHARACTER_TEXT_SPLITTER,
            settings=text_splitter_settings
        ),
        settings=research_agent_settings,
        data_retriever=data_retriever,
        cache_settings=cache_settings,
        ingestor_settings=ingestor_settings,
        subquery_selector=FastEmbedSubQuerySelector(LocalTextEmbedder(embedding_model_name=embedding_settings.embedding_model)),
        url_content_retriever=YRTMixedURLContentRetriever()
    )