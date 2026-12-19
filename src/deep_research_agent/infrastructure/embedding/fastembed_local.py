from __future__ import annotations

import asyncio

from fastembed import TextEmbedding

from deep_research_agent.application.ports.text_embeder import TextEmbedder


class LocalTextEmbedder(TextEmbedder):
    def __init__(self, embedding_model_name: str):
        self._model = TextEmbedding(embedding_model_name)

    async def embed(self, texts: list[str]) -> list[list[float]]:

        def _run() -> list[list[float]]:
            return [list(map(float, vec)) for vec in self._model.embed(texts)]

        return await asyncio.to_thread(_run)
