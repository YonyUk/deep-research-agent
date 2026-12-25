import uuid

from deep_research_agent.config.encryption import EncryptionSettings
from deep_research_agent.domain.entities.research_session import ResearchSession
from deep_research_agent.domain.entities.user import User
from deep_research_agent.domain.value_objects.email import Email
from deep_research_agent.domain.value_objects.research_session_status import ResearchSessionStatus
from deep_research_agent.infrastructure.agents.research_agent import LangGraphResearchAgent
from deep_research_agent.infrastructure.encryption.multi_fernet import MultiFernetEncryptionService
from deep_research_agent.infrastructure.graphs.research.builder import build_research_graph
from deep_research_agent.infrastructure.graphs.research.checkpointer import create_postgres_checkpointer
from deep_research_agent.infrastructure.persistence.postgres_research_session_repository import PostgresResearchSessionRepository
from deep_research_agent.infrastructure.persistence.postgres_user_repository import PostgresUserRepository

from ..utils.fake_llm import FakeLLM
from ..utils.data_retriever import get_data_retriever
from ..utils.pool import create_connection_pool
from ..utils.context import make_context

async def part2_agent_with_postgres(
    test_query:str,
    valid_subquestions:str,
    encryption_settings:EncryptionSettings
) -> None:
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
        llm = FakeLLM(content=valid_subquestions)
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

        await agent.invoke(test_query)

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

        await agent_fail.invoke(test_query)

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
