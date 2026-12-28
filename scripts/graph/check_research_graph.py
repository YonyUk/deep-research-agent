from __future__ import annotations

import logging
import asyncio
import uuid
import logging

from redis.asyncio import ConnectionPool

from deep_research_agent.config.redis import redis_settings
from deep_research_agent.config.encryption import encryption_settings
from deep_research_agent.config.llm import llm_settings

from deep_research_agent.domain.entities.research_session import ResearchSession
from deep_research_agent.domain.entities.user import User
from deep_research_agent.domain.value_objects.email import Email
from deep_research_agent.domain.value_objects.research_session_status import ResearchSessionStatus
from deep_research_agent.infrastructure.agents.research_agent import LangGraphResearchAgent
from deep_research_agent.infrastructure.data_retriever.web_data_retriever import WebDataRetriever
from deep_research_agent.infrastructure.encryption.multi_fernet import MultiFernetEncryptionService
from deep_research_agent.infrastructure.graphs.research.builder import build_research_graph
from deep_research_agent.infrastructure.graphs.research.checkpointer import create_postgres_checkpointer
from deep_research_agent.infrastructure.graphs.research.state import build_initial_state
from deep_research_agent.infrastructure.llms.llm_type import LLMType
from deep_research_agent.infrastructure.llms.llms import get_llm
from deep_research_agent.infrastructure.persistence import create_connection_pool
from deep_research_agent.infrastructure.graphs.research.context import get_context
from deep_research_agent.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from deep_research_agent.infrastructure.scraping.google_news.google_news_scraper import GoogleNewsScraper
from deep_research_agent.infrastructure.scraping.url_content_retrievers import YoutubeURLContentRetriever
from deep_research_agent.infrastructure.persistence.postgres_research_session_repository import PostgresResearchSessionRepository

# logging.basicConfig(level=logging.DEBUG)

logger = logging.getLogger(__name__)

async def main():

    pool = await create_connection_pool()
    redis_pool = ConnectionPool.from_url(
        redis_settings.redis_url, 
        decode_responses=True,
        socket_connect_timeout=2,
        socket_timeout=2,
        health_check_interval=30,
        retry_on_timeout=True
    )
    
    user_id = uuid.uuid4()
    session_id = uuid.uuid4()
    user_repository = PostgresUserRepository(
        pool=pool,
        encryption_service=MultiFernetEncryptionService(
            settings=encryption_settings
        )
    )
    repository = PostgresResearchSessionRepository(
        pool=pool
    )
    try:

        user = User(
            id=user_id,
            email=Email('example@gmail.com')
        )
        session = ResearchSession(
            session_id=session_id,
            user_id=user_id,
            status=ResearchSessionStatus.RUNNING
        )

        await user_repository.save(user)
        await repository.save(session)

        checkpointer = await create_postgres_checkpointer(pool)
        graph = build_research_graph(
            checkpointer=checkpointer
        )
        query = 'What are the most important advances in AI in 2026?'
        agent = LangGraphResearchAgent(
            graph=graph,
            context=get_context(
                user_id=user_id,
                session_id=session_id,
                repository=repository,
                postgres_connection_pool=pool,
                redis_connection_pool=redis_pool,
                data_retriever=WebDataRetriever(
                    web_scrapers=[
                        (1,GoogleNewsScraper())
                    ],
                    url_scraper=YoutubeURLContentRetriever()
                ),
                llm=get_llm(llm_type=LLMType.GOOGLE_GEN_AI,settings=llm_settings)
            ),
            depth_level='medium'
        )

        await agent.invoke(query)
    except Exception as ex:
        logger.exception(ex)
    finally:
        await user_repository.delete(user_id)

if __name__ == '__main__':
    asyncio.run(main())