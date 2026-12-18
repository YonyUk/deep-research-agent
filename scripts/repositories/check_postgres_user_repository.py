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
from deep_research_agent.domain.entities.user import User
from deep_research_agent.domain.value_objects.email import Email
from deep_research_agent.infrastructure.encryption.multi_fernet import (
    MultiFernetEncryptionService,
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
    
    repo = PostgresUserRepository(pool=pool, encryption_service=encryption_service)

    test_user_id = uuid.uuid4()
    test_email = f"test_{test_user_id.hex[:8]}@example.com"
    test_token = "1//0gYHer_MCFyTHq7mLdL4U_G-google-refresh-token"

    try:
        
        print("\n--- Case 1: Save a new user without token ---")
        user_v1 = User(id=test_user_id, email=Email(value=test_email), refresh_token=None)
        await repo.save(user_v1)
        print("User saved.")

        fetched_by_id = await repo.get_by_id(test_user_id)
        assert fetched_by_id is not None, "❌ User not found by id"
        assert fetched_by_id.id == test_user_id
        assert fetched_by_id.email.value == test_email
        assert fetched_by_id.refresh_token is None, "❌ The token should be None"
        
        fetched_by_email = await repo.get_by_email(Email(value=test_email))
        assert fetched_by_email is not None, "❌ User not found by email"
        assert fetched_by_email.id == test_user_id
        print("✅ User created and retrieved successfully (without token).")

        print("\n--- Case 2: Update user adding token ---")
        user_v2 = User(id=test_user_id, email=Email(value=test_email), refresh_token=test_token)
        await repo.save(user_v2)
        print("Token saved (encrypted to the DB).")

        fetched_with_token = await repo.get_by_id(test_user_id)
        assert fetched_with_token is not None
        assert fetched_with_token.refresh_token == test_token, "❌ The decrypted token doesn't matchs"
        print("✅ Token added and decrypted successfully")

        print("\n--- Case 3: Idempotency ---")
        await repo.save(user_v2)
        print("Saved duplicated successfully.")
        print("✅ Idempotency test passed.")

        print("\n--- Case 4: Update user deleting token ---")
        user_v3 = User(id=test_user_id, email=Email(value=test_email), refresh_token=None)
        await repo.save(user_v3)
        print("User saved without token (simulating disconnection).")

        fetched_without_token = await repo.get_by_id(test_user_id)
        assert fetched_without_token is not None
        assert fetched_without_token.refresh_token is None, "❌ The token wasn't deleted"
        print("✅ Token deleted successfully.")

        print("\n--- Case 5: Faileds searchs ---")
        random_id = uuid.uuid4()
        assert await repo.get_by_id(random_id) is None, "❌ Should return None for non-existent id"
        assert await repo.get_by_email(Email(value="no_existe@example.com")) is None, "❌ Should return None for non-existent email"
        print("✅ Test for non-existents users passed.")

        print("\n--- Case 6: Delete user ---")
        await repo.delete(test_user_id)
        print("User deleted.")
        
        assert await repo.get_by_id(test_user_id) is None, "❌ The user stills exists after delete"
        print("✅ User deleted successfully from DB.")

        print("\nALL CHECKS PASSED")

    except AssertionError as e:
        print(f"\n{e}")
        sys.exit(1)
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)
    finally:
        try:
            await repo.delete(test_user_id)
        except Exception:
            pass
        await pool.close()
        print("\nConnections pool closed.")

if __name__ == "__main__":
    asyncio.run(main())