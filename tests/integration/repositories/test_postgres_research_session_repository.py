from __future__ import annotations

import logging
import pytest
import pytest_asyncio
import uuid

from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout
from cryptography.fernet import Fernet

from deep_research_agent.application.ports.encryption_service import EncryptionService
from deep_research_agent.domain.entities.research_session import ResearchSession
from deep_research_agent.domain.repositories.research_session import ResearchSessionRepository
from deep_research_agent.domain.repositories.user import UserRepository
from deep_research_agent.domain.value_objects.email import Email
from deep_research_agent.config.database import database_settings
from deep_research_agent.config.encryption import EncryptionSettings
from deep_research_agent.domain.entities.user import User
from deep_research_agent.domain.value_objects.research_session_status import ResearchSessionStatus
from deep_research_agent.infrastructure.encryption.multi_fernet import MultiFernetEncryptionService
from deep_research_agent.infrastructure.persistence.postgres_research_session_repository import PostgresResearchSessionRepository
from deep_research_agent.infrastructure.persistence.postgres_user_repository import PostgresUserRepository

logger = logging.getLogger(__name__)

class TestPostgresResearchSessionRepository:

    @pytest.fixture(scope='class')
    @classmethod
    def test_encryption_key(cls) -> str:
        return Fernet.generate_key().decode()

    @pytest_asyncio.fixture(scope='class',loop_scope='class')
    @classmethod
    async def pool(cls):
        pool:AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
                conninfo=database_settings.postgres_dsn,
                min_size=1,
                max_size=5,
                kwargs={'row_factory':dict_row},
                open=False
            )

        try:
            await pool.open(wait=True,timeout=database_settings.postgres_connection_timeout)
        except PoolTimeout as ex:
            raise RuntimeError(
                f"Postgres doesn't respond in {database_settings.postgres_connection_timeout} seconds"
            )
        except Exception as ex:
            raise RuntimeError(f"Failed to initialize Postgres pool: {ex}") from ex

        try:
            yield pool
        finally:
            await pool.close()

    @pytest.fixture(scope='class')
    @classmethod
    def encryption_service(cls,test_encryption_key:str) -> EncryptionService:
        encryption_settings = EncryptionSettings(secret_keys=[test_encryption_key])
        return MultiFernetEncryptionService(settings=encryption_settings)

    @pytest_asyncio.fixture(scope='class',loop_scope='class',autouse=True)
    @classmethod
    async def user_repo(
        cls,
        pool:AsyncConnectionPool[AsyncConnection[DictRow]],
        encryption_service:EncryptionService,
        test_user_id:uuid.UUID,
        test_email:str
    ):
        repo = PostgresUserRepository(pool=pool,encryption_service=encryption_service)
        user = User(id=test_user_id,email=Email(value=test_email))
        await repo.save(user)
        try:
            yield repo
        finally:
            try:
                await repo.delete(test_user_id)
            except Exception:
                logger.exception(
                    'Failed to cleanup test user %s',test_user_id
                )

    @pytest.fixture(scope='class')
    @classmethod
    def session_repo(
        cls,
        pool:AsyncConnectionPool[AsyncConnection[DictRow]]
    ) -> ResearchSessionRepository:
        return PostgresResearchSessionRepository(pool=pool)

    @pytest.fixture(scope='class')
    @classmethod
    def test_user_id(cls) -> uuid.UUID:
        return uuid.uuid4()

    @pytest.fixture(scope='class')
    @classmethod
    def test_session_id(cls) -> uuid.UUID:
        return uuid.uuid4()

    @pytest.fixture(scope='class')
    @classmethod
    def test_email(cls,test_user_id:uuid.UUID) -> str:
        return f"test_{test_user_id.hex[:8]}@example.com"
    
    @pytest.mark.asyncio
    async def test_save_new_session(
        self,
        test_session_id:uuid.UUID,
        test_user_id:uuid.UUID,
        session_repo:ResearchSessionRepository
    ):
        session = ResearchSession(
            session_id=test_session_id,
            user_id=test_user_id,
            status=ResearchSessionStatus.RUNNING
        )
        await session_repo.save(session)

        retrieved_session = await session_repo.get_session(test_session_id)
        assert retrieved_session is not None, "❌ The session wasn't saved in the DB"
        assert retrieved_session.session_id == test_session_id, "❌ The session was saved with a different session_id"
        assert retrieved_session.user_id == test_user_id, "❌ The session was saved with a different user_id"
        assert retrieved_session.status == ResearchSessionStatus.RUNNING, "❌ The session was saved with a different status"

    @pytest.mark.asyncio
    async def test_update_session_status(
        self,
        test_session_id:uuid.UUID,
        session_repo:ResearchSessionRepository
    ):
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

    @pytest.mark.asyncio
    async def test_update_on_conflict(
        self,
        test_session_id:uuid.UUID,
        test_user_id:uuid.UUID,
        session_repo:ResearchSessionRepository
    ):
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
        
    @pytest.mark.asyncio
    async def test_failed_searchs(
        self,
        session_repo:ResearchSessionRepository
    ):
        random_id = uuid.uuid4()
        assert await session_repo.get_session(random_id) is None, "❌ Should return None for non-existent id"

    @pytest.mark.asyncio
    async def test_delete_session(
        self,
        test_session_id:uuid.UUID,
        session_repo:ResearchSessionRepository
    ):
        await session_repo.delete_session(test_session_id)
        assert await session_repo.get_session(test_session_id) is None, "❌ The session stills exists after delete"