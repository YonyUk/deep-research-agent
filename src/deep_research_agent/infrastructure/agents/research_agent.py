from __future__ import annotations

import logging
from typing import Literal

from langchain_core.runnables.config import RunnableConfig
from langgraph.graph.state import CompiledStateGraph

from deep_research_agent.application.ports.agent import Agent
from deep_research_agent.domain.repositories.research_session import (
    ResearchSessionRepository,
)
from deep_research_agent.domain.value_objects.research_session_status import (
    ResearchSessionStatus,
)
from deep_research_agent.infrastructure.graphs.research.context import ResearchContext
from deep_research_agent.infrastructure.graphs.research.state import (
    ResearchState,
    build_initial_state,
)

logger = logging.getLogger(__name__)

class LangGraphResearchAgent(Agent):

    def __init__(
        self,
        graph:CompiledStateGraph[ResearchState,ResearchContext],
        context:ResearchContext,
        session_repository:ResearchSessionRepository,
        depth_level:Literal['shallow','medium','deep']
    ) -> None:
        self._graph = graph
        self._context = context
        self._session_repository = session_repository
        self._depth_level:Literal['shallow','medium','deep'] = depth_level

    async def invoke(self, query: str) -> None:
        config:RunnableConfig = {
            'configurable':{
                'thread_id':str(self._context.session_id)
            }
        }
        initial_state = build_initial_state(
            query=query,
            depth_level=self._depth_level
        )
        try:
            await self._graph.ainvoke(
                initial_state,
                config=config,
                context=self._context, # type: ignore
                durability='sync'
            )
            await self._session_repository.update_session_status(
                self._context.session_id,
                ResearchSessionStatus.DONE
            )
        except Exception as ex:
            logger.exception(
                'An unexpected exception has occurred',
                extra={'error_message':str(ex)}
            )
            await self._session_repository.update_session_status(
                self._context.session_id,
                ResearchSessionStatus.FAILED
            )