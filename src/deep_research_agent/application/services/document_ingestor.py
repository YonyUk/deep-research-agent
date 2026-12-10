from __future__ import annotations

from deep_research_agent.domain.entities.document import Document
from ..ports.text_splitter import TextSplitter
from ..ports.text_embeder import TextEmbedder
from ..ports.vector_store import VectorStore

class DocumentIngestor:

    def __init__(self,text_embedder:TextEmbedder,text_splitter:TextSplitter) -> None:
        pass