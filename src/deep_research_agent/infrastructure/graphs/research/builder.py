from __future__ import annotations

from langgraph.graph import StateGraph,START,END
from langgraph.graph.state import CompiledStateGraph
from langgraph.checkpoint.base import BaseCheckpointSaver

from .state import ResearchState
from .context import ResearchContext
from .nodes import planner

def build_research_graph(
    checkpointer:BaseCheckpointSaver
) -> CompiledStateGraph[ResearchState,ResearchContext]:
    builder = StateGraph(ResearchState,context_schema=ResearchContext)

    builder.add_node(planner.NODE_NAME,planner.run)

    builder.add_edge(START,planner.NODE_NAME)
    builder.add_edge(planner.NODE_NAME,END)
    return builder.compile(checkpointer=checkpointer)