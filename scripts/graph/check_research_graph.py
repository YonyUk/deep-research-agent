from __future__ import annotations

import asyncio
import json
import sys
import uuid

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph.state import RunnableConfig

from deep_research_agent.application.dtos.llm_response import (
    LLMResponseError,
)
from deep_research_agent.application.dtos.llm_response_error_type import (
    LLMResponseErrorType,
)
from deep_research_agent.config.encryption import encryption_settings
from deep_research_agent.domain.entities.research_session import ResearchSession
from deep_research_agent.domain.entities.user import User

from deep_research_agent.domain.value_objects.email import Email
from deep_research_agent.domain.value_objects.research_session_status import (
    ResearchSessionStatus,
)
from deep_research_agent.infrastructure.agents.research_agent import (
    LangGraphResearchAgent,
)
from deep_research_agent.infrastructure.data_retriever.web_data_retriever import WebDataRetriever

from deep_research_agent.infrastructure.encryption.multi_fernet import (
    MultiFernetEncryptionService,
)
from deep_research_agent.infrastructure.graphs.research.builder import (
    build_research_graph,
)
from deep_research_agent.infrastructure.graphs.research.checkpointer import (
    create_postgres_checkpointer,
)
from deep_research_agent.infrastructure.graphs.research.state import build_initial_state
from deep_research_agent.infrastructure.persistence.postgres_research_session_repository import (
    PostgresResearchSessionRepository,
)
from deep_research_agent.infrastructure.persistence.postgres_user_repository import (
    PostgresUserRepository,
)
from deep_research_agent.infrastructure.scraping.google_news.google_news_scraper import GoogleNewsScraper
from deep_research_agent.infrastructure.scraping.google_search.google_search_scraper import GoogleSearchScraper
from deep_research_agent.infrastructure.scraping.reddit.reddit_scraper import RedditScraper
from deep_research_agent.infrastructure.scraping.twitter.twitter_scraper import TwitterScraper
from deep_research_agent.infrastructure.scraping.url_content_retrievers import BaseContentRetriever
from deep_research_agent.infrastructure.scraping.youtube.youtube_scraper import YoutubeScraper

from .utils.fake_llm import FakeLLM
from .utils.pool import create_connection_pool
from .utils.context import make_context
from .utils.data_retriever import get_data_retriever

VALID_SUBQUESTIONS = json.dumps({
    "q1": "¿Qué es la computación cuántica?",
    "q2": "¿Cuáles son sus aplicaciones actuales de la computacion cuantica?",
    "q3": "¿Qué riesgos implica para la criptografía la computacion cuantica?",
})

TEST_QUERY = "¿Impacto de la computación cuántica en la criptografía?"


def _enum_member(enum_cls, name: str, fallback_index: int = 0):
    member = getattr(enum_cls, name, None)
    if member is not None:
        return member
    return list(enum_cls)[fallback_index]

def _error_type() -> LLMResponseErrorType:
    return _enum_member(LLMResponseErrorType, "TIMEOUT", 0)

async def part1_graph_with_fake_llm() -> None:
    print("\n" + "=" * 70)
    print("PART 1: Direct Graph (InMemorySaver + FakeLLM)")
    print("=" * 70)

    connection_pool = await create_connection_pool()

    graph = build_research_graph(checkpointer=InMemorySaver())
    data_retriever = get_data_retriever()

    # --- Case 1: happy path ---
    print("\n--- Case 1.1: planner OK (valid JSON) ---")
    llm = FakeLLM(content=VALID_SUBQUESTIONS)
    context = make_context(data_retriever=data_retriever,pool=connection_pool,llm=llm)
    config:RunnableConfig = {"configurable": {"thread_id": str(uuid.uuid4())}}
    initial = build_initial_state(query=TEST_QUERY, depth_level="shallow")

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

    # Checkpoint persistido
    snapshot = await graph.aget_state(config)
    persisted_subs = snapshot.values.get("sub_questions") or []
    assert len(persisted_subs) == 3, "The checkpointer don't persisted the sub-questions"
    print("✅ Case 1.1 OK (state + metrics + checkpoint)")

    # --- Case 1.2: invalid JSON ---
    print("\n--- Case 1.2: planner invalid JSON ---")
    llm_bad = FakeLLM(content="this isn't json")
    context_bad = make_context(data_retriever=data_retriever,pool=connection_pool,llm=llm_bad)
    config_bad:RunnableConfig = {"configurable": {"thread_id": str(uuid.uuid4())}}
    initial_bad = build_initial_state(query=TEST_QUERY, depth_level="shallow")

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

    # --- Case 1.3: LLM error on answer (no exception) ---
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
    initial_err = build_initial_state(query=TEST_QUERY, depth_level="shallow")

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

    # --- Case 1.4: LLM exception (it must be propagate) ---
    print("\n--- Case 1.4: planner LLM exception (it must be propagated) ---")
    llm_raise = FakeLLM(raises=RuntimeError("llm down"))
    context_raise = make_context(data_retriever=data_retriever,llm=llm_raise,pool=connection_pool)
    config_raise:RunnableConfig = {"configurable": {"thread_id": str(uuid.uuid4())}}
    initial_raise = build_initial_state(query=TEST_QUERY, depth_level="shallow")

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

    print("\n✅ PART 1 completed")

async def part2_agent_with_postgres() -> None:
    print("\n" + "=" * 70)
    print("PART 2: LangGraphResearchAgent + real Postgres")
    print("=" * 70)
    
    pool = await create_connection_pool()
    checkpointer = await create_postgres_checkpointer(pool)
    data_retriever = get_data_retriever()
    graph = build_research_graph(checkpointer=checkpointer)

    encryption = MultiFernetEncryptionService(
        settings=encryption_settings
    )
    user_repo = PostgresUserRepository(pool=pool, encryption_service=encryption)
    session_repo = PostgresResearchSessionRepository(pool=pool)

    user_id = uuid.uuid4()
    session_ok = uuid.uuid4()
    session_fail = uuid.uuid4()
    user = User(
        id=user_id,
        email=Email(value=f"check_graph_{user_id.hex[:8]}@example.com"),
        refresh_token=None,
    )
    running_status = ResearchSessionStatus.RUNNING
    done_status = ResearchSessionStatus.DONE
    failed_status = ResearchSessionStatus.FAILED

    try:
        print("\n--- Setting up test user + test sessions ---")
        await user_repo.save(user)
        await session_repo.save(
            ResearchSession(session_id=session_ok, user_id=user_id, status=running_status)
        )
        await session_repo.save(
            ResearchSession(session_id=session_fail, user_id=user_id, status=running_status)
        )
        print(f"user_id={user_id}")
        print(f"session_ok={session_ok}")
        print(f"session_fail={session_fail}")

        # --- Case 2.1: successfully invoking ---
        print("\n--- Case 2.1: LangGraphResearchAgent.invoke (happy path) ---")
        llm = FakeLLM(content=VALID_SUBQUESTIONS)
        context = make_context(
            data_retriever=data_retriever,
            llm=llm,
            session_id=session_ok,
            user_id=user_id,
            repository=session_repo,
            pool=pool
        )
        agent = LangGraphResearchAgent(
            graph=graph,
            context=context,
            session_repository=session_repo,
            depth_level="shallow",
        )

        await agent.invoke(TEST_QUERY)

        saved = await session_repo.get_session(session_ok)
        assert saved is not None, "The session doesn't exists in DB after invoke"
        print(f"session_status in DB: {saved.status}")
        assert saved.status == done_status, (
            f"Expected {done_status}, got {saved.status}"
        )

        snapshot = await graph.aget_state(
            {"configurable": {"thread_id": str(session_ok)}}
        )
        persisted_subs = snapshot.values.get("sub_questions") or []
        assert len(persisted_subs) == 3, "Checkpointer don't persisted sub_questions in Postgres"
        print("✅ Case 2.1 OK (status DONE + checkpoint in Postgres)")

        # --- Case 2.2: failed invoking (LLM exception) ---
        print("\n--- Case 2.2: LangGraphResearchAgent.invoke (fail) ---")
        llm_fail = FakeLLM(raises=RuntimeError("llm down"))
        context_fail = make_context(
            data_retriever=data_retriever,
            llm=llm_fail,
            session_id=session_fail,
            user_id=user_id,
            repository=session_repo,
            pool=pool
        )
        agent_fail = LangGraphResearchAgent(
            graph=graph,
            context=context_fail,
            session_repository=session_repo,
            depth_level="shallow",
        )

        await agent_fail.invoke(TEST_QUERY)

        saved_fail = await session_repo.get_session(session_fail)
        assert saved_fail is not None
        print(f"session_status in DB: {saved_fail.status}")
        assert saved_fail.status == failed_status, (
            f"Expected {failed_status}, got {saved_fail.status}"
        )
        print("✅ Case 2.2 OK (status FAILED after exception)")

        print("\n✅ PART 2 completed")

    finally:
        print("\n--- Cleanup ---")
        try:
            await session_repo.delete_session(session_ok)
            await session_repo.delete_session(session_fail)
            await user_repo.delete(user_id)
        except Exception as exc:
            print(f"⚠️  Error en cleanup de tablas: {exc}")

        for tid in (str(session_ok), str(session_fail)):
            adelete = getattr(checkpointer, "adelete_thread", None)
            if adelete is not None:
                try:
                    await adelete(tid)
                    print(f'adelete_thread({tid}) successfully')
                except Exception as exc:
                    print(f"⚠️  adelete_thread({tid}) falló: {exc}")

        await pool.close()
        print("Pool closed")


async def main() -> None:
    try:
        await part1_graph_with_fake_llm()
        await part2_agent_with_postgres()
    except AssertionError as exc:
        print(f"\n❌ FALLO: {exc}")
        sys.exit(1)
    except Exception as exc:
        print(f"\n❌ UNEXPECTED ERROR: {exc}")
        raise
    print("\nALL CHECKS PASSED")


if __name__ == "__main__":
    asyncio.run(main())