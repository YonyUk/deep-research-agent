from __future__ import annotations

import uuid

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.state import CompiledStateGraph, Literal, RunnableConfig
from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg_pool import AsyncConnectionPool

from deep_research_agent.application.dtos.llm_response import LLMResponseError
from deep_research_agent.application.dtos.llm_response_error_type import LLMResponseErrorType
from deep_research_agent.application.ports.data_retriever import DataRetriever
from deep_research_agent.infrastructure.graphs.research.builder import build_research_graph
from deep_research_agent.infrastructure.graphs.research.context import ResearchContext
from deep_research_agent.infrastructure.graphs.research.state import ResearchState, build_initial_state
from deep_research_agent.infrastructure.persistence import create_connection_pool

from ..utils.context import make_context
from ..utils.fake_llm import FakeLLM
from ..utils.data_retriever import get_data_retriever

def _enum_member(enum_cls, name: str, fallback_index: int = 0):
    member = getattr(enum_cls, name, None)
    if member is not None:
        return member
    return list(enum_cls)[fallback_index]



def _error_type() -> LLMResponseErrorType:
    return _enum_member(LLMResponseErrorType, "TIMEOUT", 0)

async def case_1_1(
    test_query:str,
    valid_subquestions:str,
    depth_level:Literal['shallow','medium','deep'],
    connection_pool:AsyncConnectionPool[AsyncConnection[DictRow]],
    graph:CompiledStateGraph[ResearchState,ResearchContext],
    data_retriever:DataRetriever
) -> None:
    print("\n--- Case 1.1: planner OK (valid JSON) ---")
    llm = FakeLLM(content=valid_subquestions)
    context = make_context(data_retriever=data_retriever,pool=connection_pool,llm=llm)
    config:RunnableConfig = {"configurable": {"thread_id": str(uuid.uuid4())}}
    initial = build_initial_state(query=test_query, depth_level=depth_level)

    result = await graph.ainvoke(
        initial, config=config, context=context, durability="sync"
    )

    subs = result.get("sub_questions") or []
    print(f"sub_questions: {subs}")
    print(f"iteration: {result.get('iteration')}")
    print(f"node_metrics: {result.get('node_metrics')}")
    print(f"total_tokens: {result.get('total_tokens')}")
    print(f"total_cost_usd: {result.get('total_cost_usd')}")
    print(f"llm_errors: {result.get('llm_errors')}")

    assert len(subs) == 3, f"Expected 3 sub-questions, got {len(subs)}"
    assert all(s["status"] == "pending" for s in subs)
    assert all(s["text"].strip() for s in subs)
    assert [s["id"] for s in subs] == ["q1", "q2", "q3"]
    assert result.get("iteration") == 1
    metrics = (result.get("node_metrics") or {}).get("Planner")
    assert metrics is not None, "Missing node_metrics['Planner']"
    assert metrics["tokens_in"] == 100 and metrics["tokens_out"] == 50
    assert result.get("total_tokens") == 150
    assert abs((result.get("total_cost_usd") or 0.0) - 0.001) < 1e-9
    assert not result.get("llm_errors"), f"unexpected llm_errors: {result.get('llm_errors')}"

    # Checkpoint persisted
    snapshot = await graph.aget_state(config)
    persisted_subs = snapshot.values.get("sub_questions") or []
    assert len(persisted_subs) == 3, "The checkpointer don't persisted the sub-questions"
    print("✅ Case 1.1 OK (state + metrics + checkpoint)")

async def case_1_2(
    test_query:str,
    depth_level:Literal['shallow','medium','deep'],
    connection_pool:AsyncConnectionPool[AsyncConnection[DictRow]],
    graph:CompiledStateGraph[ResearchState,ResearchContext],
    data_retriever:DataRetriever
) -> None:
    
    print("\n--- Case 1.2: planner invalid JSON ---")
    llm_bad = FakeLLM(content="this isn't json")
    context_bad = make_context(data_retriever=data_retriever,pool=connection_pool,llm=llm_bad)
    config_bad:RunnableConfig = {"configurable": {"thread_id": str(uuid.uuid4())}}
    initial_bad = build_initial_state(query=test_query, depth_level=depth_level)

    result_bad = await graph.ainvoke(
        initial_bad, config=config_bad, context=context_bad, durability="sync"
    )
    errs = result_bad.get("llm_errors") or []
    print(f"llm_errors: {errs}")
    assert len(errs) == 1, f"Expected 1 llm_error, got {len(errs)}"
    err = errs[0]
    assert err.get("node") == "Planner"
    assert err.get("error_type") == "INVALID_JSON"
    assert "retryable" in err, (
        "Missing key 'retryable' in llm_errors"
    )
    assert result_bad.get("sub_questions") == [], "Shouldn't exists sub-questions"
    print("✅ Case 1.2 OK (invalid JSON catched in llm_errors)")

async def case_1_3(
    test_query:str,
    depth_level:Literal['shallow','medium','deep'],
    connection_pool:AsyncConnectionPool[AsyncConnection[DictRow]],
    graph:CompiledStateGraph[ResearchState,ResearchContext],
    data_retriever:DataRetriever
) -> None:
    print("\n--- Case 1.3: planner LLM error (LLMResponse.error) ---")
    llm_err = FakeLLM(
        error=LLMResponseError(
            type=_error_type(),
            message="fake timeout",
            retryable=True,
        )
    )
    context_err = make_context(data_retriever=data_retriever,llm=llm_err,pool=connection_pool)
    config_err:RunnableConfig = {"configurable": {"thread_id": str(uuid.uuid4())}}
    initial_err = build_initial_state(query=test_query, depth_level=depth_level)

    result_err = await graph.ainvoke(
        initial_err, config=config_err, context=context_err, durability="sync"
    )
    errs = result_err.get("llm_errors") or []
    print(f"llm_errors: {errs}")
    assert len(errs) == 1
    err = errs[0]
    assert err.get("node") == "Planner"
    assert err.get("error") == "fake timeout"
    assert "retryable" in err, (
        "Missing key 'retryable' in llm_errors"
    )
    assert err["retryable"] is True
    assert "error_type" in err
    print("✅ Case 1.3 OK (LLM error mapped to llm_errors)")

async def case_1_4(
    test_query:str,
    depth_level:Literal['shallow','medium','deep'],
    connection_pool:AsyncConnectionPool[AsyncConnection[DictRow]],
    graph:CompiledStateGraph[ResearchState,ResearchContext],
    data_retriever:DataRetriever
) -> None:
    print("\n--- Case 1.4: planner LLM exception (it must be propagated) ---")
    llm_raise = FakeLLM(raises=RuntimeError("llm down"))
    context_raise = make_context(data_retriever=data_retriever,llm=llm_raise,pool=connection_pool)
    config_raise:RunnableConfig = {"configurable": {"thread_id": str(uuid.uuid4())}}
    initial_raise = build_initial_state(query=test_query, depth_level=depth_level)

    raised = False
    try:
        await graph.ainvoke(
            initial_raise, config=config_raise, context=context_raise, durability="sync"
        )
    except RuntimeError as exc:
        raised = True
        print(f"Exception propagated: {exc}")
    assert raised, "The LLM exception should be propagated to the invoker"
    print("✅ Case 1.4 OK (the exception is propagated)")

async def part1_graph_with_fake_llm(
    test_query:str,
    valid_subquestions:str,
    depth_level:Literal['shallow','medium','deep']
) -> None:
    print("\n" + "=" * 70)
    print("PART 1: Direct Graph (InMemorySaver + FakeLLM)")
    print("=" * 70)

    connection_pool = await create_connection_pool()
    graph = build_research_graph(checkpointer=InMemorySaver())
    data_retriever = get_data_retriever()

    await case_1_1(
        test_query,
        valid_subquestions,
        depth_level,
        connection_pool,
        graph,
        data_retriever
    )

    await case_1_2(
        test_query,
        depth_level,
        connection_pool,
        graph,
        data_retriever
    )

    await case_1_3(
        test_query,
        depth_level,
        connection_pool,
        graph,
        data_retriever
    )

    await case_1_4(
        test_query,
        depth_level,
        connection_pool,
        graph,
        data_retriever
    )

    print("\n✅ PART 1 completed")