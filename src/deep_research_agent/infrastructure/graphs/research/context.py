from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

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
from deep_research_agent.config.ingestor import IngestorSettings
from deep_research_agent.config.research_agent import ResearchAgentSettings
from deep_research_agent.domain.repositories.research_session import (
    ResearchSessionRepository,
)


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
