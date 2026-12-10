from __future__ import annotations

import asyncio
from typing import List
from fastembed import TextEmbedding

from deep_research_agent.application.ports.document_embeder import DocumentEmbeder

class LocalDocumentEmbeder(DocumentEmbeder):

    def __init__(self,embedding_model_name:str):
        self._model = TextEmbedding(embedding_model_name)

    async def embed(self, texts: List[str]) -> List[List[float]]:

        def _run() -> List[List[float]]:
            return [list(map(float,vec)) for vec in self._model.embed(texts)]

        return await asyncio.to_thread(_run)