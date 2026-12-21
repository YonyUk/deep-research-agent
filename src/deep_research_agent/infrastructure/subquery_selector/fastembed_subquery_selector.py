from __future__ import annotations

import numpy as np
from typing import Sequence

from deep_research_agent.application.ports.subquery_selector import SubQuerySelector
from deep_research_agent.application.ports.text_embeder import TextEmbedder

class FastEmbedSubQuerySelector(SubQuerySelector):

    def __init__(
        self,
        text_embedder:TextEmbedder
    ) -> None:
        self._embedder = text_embedder

    async def select(
        self, 
        query: str, 
        sub_queries: Sequence[str], 
        max_results: int, 
        threshold: float
    ) -> Sequence[str]:

        query_embedding = await self._embedder.embed([query])
        sub_queries_embeddings = await self._embedder.embed(list(sub_queries))

        q = np.asarray(query_embedding,dtype=np.float32).reshape(-1)
        sq = np.asarray(sub_queries_embeddings,dtype=np.float32)

        if sq.ndim == 1:
            sq = sq.reshape(1,-1)
        
        q_norm = np.linalg.norm(q)
        sq_norm = np.linalg.norm(sq,axis=1)

        dots = sq @ q
        denom = sq_norm * q_norm

        sims = np.zeros(sq.shape[0],dtype=np.float32)
        np.divide(dots,denom,out=sims,where=denom > 0)
        results = [
            (sub_queries[i],sim)
            for i,sim in enumerate(sims) if sim >= threshold
        ]
        results.sort(key=lambda p:p[1],reverse=True)
        results = results[:max_results]
        return [s for s,_ in results]