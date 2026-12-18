from __future__ import annotations

import asyncio
import sys
import uuid

from cryptography.fernet import Fernet
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from deep_research_agent.config.database import database_settings
from deep_research_agent.config.encryption import EncryptionSettings
from deep_research_agent.domain.entities.research_session import ResearchSession
from deep_research_agent.domain.entities.user import User
from deep_research_agent.domain.value_objects.email import Email
from deep_research_agent.domain.value_objects.research_session_status import (
    ResearchSessionStatus,
)
from deep_research_agent.infrastructure.encryption.multi_fernet import (
    MultiFernetEncryptionService,
)
from deep_research_agent.infrastructure.persistence.postgres_research_session_repository import (
    PostgresResearchSessionRepository,
)
from deep_research_agent.infrastructure.persistence.postgres_user_repository import (
    PostgresUserRepository,
)

TEST_ENCRYPTION_KEY = Fernet.generate_key().decode()

async def create_connection_pool() -> AsyncConnectionPool[AsyncConnection[DictRow]]:
    pool:AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
            conninfo=database_settings.postgres_dsn,
            min_size=1,
            max_size=5,
            kwargs={'row_factory':dict_row},
            open=False
        )

    try:
        await pool.open(wait=True,timeout=database_settings.postgres_connection_timeout)
        return pool
    except PoolTimeout:
        await pool.close()
        raise RuntimeError(
            f"Postgres doesn't respond in {database_settings.postgres_connection_timeout} seconds"
        )
    except Exception as ex:
        await pool.close()
        raise RuntimeError(f"Failed to initialize Postgres pool: {ex}") from ex

async def main() -> None:
    print("Initializing checks for PostgresUserRepository ...")

    pool = await create_connection_pool()

    encryption_settings = EncryptionSettings(secret_keys=[TEST_ENCRYPTION_KEY])
    encryption_service = MultiFernetEncryptionService(settings=encryption_settings)
    user_repo = PostgresUserRepository(pool=pool, encryption_service=encryption_service)
    session_repo = PostgresResearchSessionRepository(pool=pool)

    test_user_id = uuid.uuid4()
    test_email = f"test_{test_user_id.hex[:8]}@example.com"
    test_session_id = uuid.uuid4()
    user = User(id=test_user_id,email=Email(value=test_email))
    await user_repo.save(user)

    try:
        
        print("\n--- Case 1: Save a new session with status RUNNING ---")
        session = ResearchSession(
            session_id=test_session_id,
            user_id=test_user_id,
            status=ResearchSessionStatus.RUNNING
        )
        await session_repo.save(session)
        print('Session saved')

        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None, "❌ The session wasn't saved in the DB"
        assert retrieved_session.session_id == test_session_id, "❌ The session was saved with a different session_id"
        assert retrieved_session.user_id == test_user_id, "❌ The session was saved with a different user_id"
        assert retrieved_session.status == ResearchSessionStatus.RUNNING, "❌ The session was saved with a different status"
        print("✅ Session created and successfully retrieved.")

        print("\n--- Case 2: Update session status ---")
        await session_repo.update_session_status(test_session_id,ResearchSessionStatus.DONE)
        
        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None
        assert retrieved_session.status == ResearchSessionStatus.DONE, "❌ The session status wasn't changed to the expected value"
        
        await session_repo.update_session_status(test_session_id,ResearchSessionStatus.PAUSED)
        
        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None
        assert retrieved_session.status == ResearchSessionStatus.PAUSED, "❌ The session status wasn't changed to the expected value"

        await session_repo.update_session_status(test_session_id,ResearchSessionStatus.FAILED)
        
        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None
        assert retrieved_session.status == ResearchSessionStatus.FAILED, "❌ The session status wasn't changed to the expected value"

        await session_repo.update_session_status(test_session_id,ResearchSessionStatus.RUNNING)
        
        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None
        assert retrieved_session.status == ResearchSessionStatus.RUNNING, "❌ The session status wasn't changed to the expected value"
        print("The session update is working.")

        print("\n--- Case 3: Update on Conflict ---")
        session = ResearchSession(
            session_id=test_session_id,
            user_id=test_user_id,
            status=ResearchSessionStatus.DONE
        )
        await session_repo.save(session)
        
        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None
        assert retrieved_session.status == ResearchSessionStatus.DONE, "❌ The session status wasn't changed to the expected value"

        session = ResearchSession(
            session_id=test_session_id,
            user_id=test_user_id,
            status=ResearchSessionStatus.PAUSED
        )
        await session_repo.save(session)
        
        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None
        assert retrieved_session.status == ResearchSessionStatus.PAUSED, "❌ The session status wasn't changed to the expected value"

        session = ResearchSession(
            session_id=test_session_id,
            user_id=test_user_id,
            status=ResearchSessionStatus.FAILED
        )
        await session_repo.save(session)
        
        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None
        assert retrieved_session.status == ResearchSessionStatus.FAILED, "❌ The session status wasn't changed to the expected value"

        session = ResearchSession(
            session_id=test_session_id,
            user_id=test_user_id,
            status=ResearchSessionStatus.RUNNING
        )
        await session_repo.save(session)
        
        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None
        assert retrieved_session.status == ResearchSessionStatus.RUNNING, "❌ The session status wasn't changed to the expected value"

        print("\n--- Case 5: Faileds searchs ---")
        random_id = uuid.uuid4()
        assert await session_repo.get_session(random_id) is None, "❌ Should return None for non-existent id"
        print("✅ Test for non-existents sessions passed.")

        print("\n--- Case 6: Delete session ---")
        await session_repo.delete_session(test_session_id)
        print("Session deleted.")
        
        assert await session_repo.get_session(test_session_id) is None, "❌ The session stills exists after delete"
        print("✅ Session deleted successfully from DB.")

        print("\nALL CHECKS PASSED")

    except AssertionError as e:
        print(f"\n{e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)
    finally:
        try:
            await user_repo.delete(test_user_id)
        except Exception:
            pass
        await pool.close()
        print("\nConnections pool closed.")

if __name__ == "__main__":
    asyncio.run(main())