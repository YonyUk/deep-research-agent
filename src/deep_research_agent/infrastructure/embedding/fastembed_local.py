from __future__ import annotations

import asyncio
from typing import List
from fastembed import TextEmbedding

from deep_research_agent.application.ports.document_embeder import DocumentEmbeder
from deep_research_agent.config.embeding import embedding_settings

class LocalDocumentEmbeder(DocumentEmbeder):

    def __init__(self):
        self._model = TextEmbedding(embedding_settings.embedding_model)

    async def embed(self, texts: List[str]) -> List[List[float]]:

        def _run() -> List[List[float]]:
            return [list(map(float,vec)) for vec in self._model.embed(texts)]

        return await asyncio.to_thread(_run)