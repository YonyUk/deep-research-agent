import asyncio

import pytest
from deep_research_agent.infrastructure.embedding.fastembed_local import LocalTextEmbedder
from deep_research_agent.config.embeding import embedding_settings

class TestFastEmbedLocal:

    @pytest.mark.asyncio
    async def test_embedding(self):
        texts = [
            "Hello world from python",
            "This is a test for fastembed",
            "With luck, this will be fine",
            "I hope so",
            "Let's do it"
        ]
        embeder = LocalTextEmbedder(embedding_model_name=embedding_settings.embedding_model)
        vector = await embeder.embed(texts)
        assert isinstance(vector,list)
        for row in vector:
            assert isinstance(row,list)
            for component in row:
                assert isinstance(component,float)