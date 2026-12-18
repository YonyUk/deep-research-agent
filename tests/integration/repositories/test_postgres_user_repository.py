from __future__ import annotations

import logging
import pytest
import pytest_asyncio
import uuid

from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from deep_research_agent.application.ports.encryption_service import EncryptionService
from deep_research_agent.domain.repositories.user import UserRepository
from deep_research_agent.domain.value_objects.email import Email
from deep_research_agent.config.database import database_settings
from deep_research_agent.config.encryption import EncryptionSettings
from deep_research_agent.domain.entities.user import User
from deep_research_agent.infrastructure.encryption.multi_fernet import MultiFernetEncryptionService
from deep_research_agent.infrastructure.persistence.postgres_user_repository import PostgresUserRepository
from cryptography.fernet import Fernet

logger = logging.getLogger(__name__)

class TestPostgresUserRepository:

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
            await pool.close()
            raise RuntimeError(
                f"Postgres doesn't respond in {database_settings.postgres_connection_timeout} seconds"
            )
        except Exception as ex:
            await pool.close()
            raise RuntimeError(f"Failed to initialize Postgres pool: {ex}") from ex

        try:
            yield pool
        finally:
            await pool.close()

    @pytest.fixture(scope='class')
    @classmethod
    def encryption_service(cls,test_encryption_key) -> EncryptionService:
        encryption_settings = EncryptionSettings(secret_keys=[test_encryption_key])
        return MultiFernetEncryptionService(settings=encryption_settings)

    @pytest_asyncio.fixture(scope='class',loop_scope='class')
    @classmethod
    async def repo(
        cls,
        pool:AsyncConnectionPool[AsyncConnection[DictRow]],
        encryption_service:EncryptionService,
        test_user_id:uuid.UUID
    ):
        repo = PostgresUserRepository(pool=pool,encryption_service=encryption_service)
        try:
            yield repo 
        finally:
            try:
                await repo.delete(test_user_id)
            except Exception:
                logger.exception(
                    "Failed to clean up test user %s", test_user_id
                )

    @pytest.fixture(scope='class')
    @classmethod
    def test_user_id(cls) -> uuid.UUID:
        return uuid.uuid4()

    @pytest.fixture(scope='class')
    @classmethod
    def test_email(cls,test_user_id:uuid.UUID) -> str:
        return f"test_{test_user_id.hex[:8]}@example.com"

    @pytest.fixture(scope='class')
    @classmethod
    def test_token(cls) -> str:
        return "1//0gYHer_MCFyTHq7mLdL4U_G-google-refresh-token"

    @pytest.mark.asyncio
    async def test_save_new_user(
        self,
        test_user_id:uuid.UUID,
        test_email:str,
        repo:UserRepository
    ):
        user = User(id=test_user_id,email=Email(value=test_email),refresh_token=None)
        await repo.save(user)

        fetched_by_id = await repo.get_by_id(test_user_id)
        assert fetched_by_id is not None, "❌ User not found by id"
        assert fetched_by_id.id == test_user_id
        assert fetched_by_id.email.value == test_email
        assert fetched_by_id.refresh_token is None, "❌ The token should be None"

        fetched_by_email = await repo.get_by_email(Email(value=test_email))
        assert fetched_by_email is not None, "❌ User not found by email"
        assert fetched_by_email.id == test_user_id

    @pytest.mark.asyncio
    async def test_update_user_refresh_token(
        self,
        test_user_id:uuid.UUID,
        test_email:str,
        test_token:str,
        repo:UserRepository
    ):
        user = User(id=test_user_id,email=Email(value=test_email),refresh_token=test_token)
        await repo.save(user)

        fetched_with_token = await repo.get_by_id(test_user_id)
        assert fetched_with_token is not None
        assert fetched_with_token.refresh_token == test_token, "❌ The decrypted token doesn't matchs"


    @pytest.mark.asyncio
    async def test_update_user_deleting_token(
        self,
        test_user_id:uuid.UUID,
        test_email:str,
        repo:UserRepository
    ):
        
        user = User(id=test_user_id, email=Email(value=test_email), refresh_token=None)
        # should not occur any error
        await repo.save(user)

        fetched_without_token = await repo.get_by_id(test_user_id)
        assert fetched_without_token is not None
        assert fetched_without_token.refresh_token is None, "❌ The token wasn't deleted"

    @pytest.mark.asyncio
    async def test_failed_searchs(
        self,
        repo:UserRepository
    ):
        random_id = uuid.uuid4()
        assert await repo.get_by_id(random_id) is None, "❌ Should return None for non-existent id"
        assert await repo.get_by_email(Email(value="no_existe@example.com")) is None, "❌ Should return None for non-existent email"

    @pytest.mark.asyncio
    async def test_delete_user(
        self,
        test_user_id:uuid.UUID,
        repo:UserRepository
    ):
        await repo.delete(test_user_id)
        assert await repo.get_by_id(test_user_id) is None, "❌ The user stills exists after delete"