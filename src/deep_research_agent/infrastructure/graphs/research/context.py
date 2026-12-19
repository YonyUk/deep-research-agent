from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from deep_research_agent.application.ports.document_cache import DocumentCache
from deep_research_agent.application.ports.llm_model import LLMModel
from deep_research_agent.application.ports.text_embeder import TextEmbedder
from deep_research_agent.application.ports.vector_store import VectorStore
from deep_research_agent.domain.repositories.research_session import (
    ResearchSessionRepository,
)


@dataclass(frozen=True)
class ResearchContext:
    llm: LLMModel
    text_embedder: TextEmbedder
    repository: ResearchSessionRepository
    vector_store: VectorStore
    document_cache: DocumentCache
    session_id: UUID
    user_id: UUID
