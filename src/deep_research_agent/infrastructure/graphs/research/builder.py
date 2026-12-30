from __future__ import annotations

from langgraph.checkpoint.base import BaseCheckpointSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.state import CompiledStateGraph

from .context import ResearchContext
from .nodes import (
    planner,
    retriever,
    sub_question_reformulator,
    syntheses_critic,
    syntheses_critic_router,
    synthesizer,
)
from .state import ResearchState


def build_research_graph(
    checkpointer: BaseCheckpointSaver,
) -> CompiledStateGraph[ResearchState, ResearchContext]:
    builder = StateGraph(ResearchState, context_schema=ResearchContext)

    builder.add_node(planner.NODE_NAME, planner.run)
    builder.add_node(retriever.NODE_NAME, retriever.run)
    builder.add_node(synthesizer.NODE_NAME, synthesizer.run)
    builder.add_node(syntheses_critic.NODE_NAME, syntheses_critic.run)
    builder.add_node(syntheses_critic_router.NODE_NAME, syntheses_critic_router.run)
    builder.add_node(sub_question_reformulator.NODE_NAME, sub_question_reformulator.run)

    builder.add_edge(START, planner.NODE_NAME)
    builder.add_edge(planner.NODE_NAME, retriever.NODE_NAME)
    builder.add_conditional_edges(
        retriever.NODE_NAME,
        retriever.route_after_retrieve_router,
        {
            "continue": synthesizer.NODE_NAME,
            "reformulate": sub_question_reformulator.NODE_NAME,
        },
    )
    builder.add_edge(sub_question_reformulator.NODE_NAME, retriever.NODE_NAME)
    builder.add_edge(synthesizer.NODE_NAME, syntheses_critic.NODE_NAME)
    builder.add_edge(syntheses_critic.NODE_NAME, syntheses_critic_router.NODE_NAME)
    builder.add_conditional_edges(
        syntheses_critic_router.NODE_NAME,
        syntheses_critic_router.route_after_syntheses_critic_router,
        {
            "ready": END,
            "rewrite": synthesizer.NODE_NAME,
            "reformulate": retriever.NODE_NAME,
            "ended": END,
        },
    )
    return builder.compile(checkpointer=checkpointer)
