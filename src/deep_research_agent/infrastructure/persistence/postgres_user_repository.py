from __future__ import annotations

from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg_pool import AsyncConnectionPool

from deep_research_agent.domain.repositories.user import UserRepository
from deep_research_agent.application.ports.encryption_service import EncryptionService
from deep_research_agent.domain.entities.user import User
from deep_research_agent.domain.value_objects.email import Email

class PostgresUserRepository(UserRepository):

    def __init__(
        self,
        pool:AsyncConnectionPool[AsyncConnection[DictRow]],
        encryption_service:EncryptionService
    ) -> None:
        self._encryption_service = encryption_service
        self._pool = pool

    def _row_to_user(self,row:DictRow) -> User:
        refresh_token = None
        encrypted_token = row['encrypted_refresh_token']
        
        if encrypted_token is not None:
            refresh_token = self._encryption_service.decrypt(encrypted_token)
        
        return User(
            id=row['id'],
            email=Email(row['email']),
            refresh_token=refresh_token
        )

    async def get_by_id(self, user_id: UUID) -> User | None:

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT id,email,encrypted_refresh_token
                    FROM users
                    WHERE id = %s
                    """,
                    (user_id,)
                )

                row = await cur.fetchone()
                if row is None:
                    return None
                
                return self._row_to_user(row)

    async def get_by_email(self, email: Email) -> User | None:

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT id,email,encrypted_refresh_token
                    FROM users
                    WHERE email = %s
                    """,
                    (email.value,)
                )

                row = await cur.fetchone()
                if row is None:
                    return None
               
                return self._row_to_user(row)

    async def save(self, user: User) -> None:

        encrypted_refresh_token = None
        if user.refresh_token:
            encrypted_refresh_token = self._encryption_service.encrypt(user.refresh_token)

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO users
                        (id,email,encrypted_refresh_token)
                    VALUES (%s,%s,%s)
                    ON CONFLICT (id) DO UPDATE SET
                        email = EXCLUDED.email,
                        encrypted_refresh_token = EXCLUDED.encrypted_refresh_token
                    WHERE users.email IS DISTINCT FROM EXCLUDED.email OR users.encrypted_refresh_token IS DISTINCT FROM EXCLUDED.encrypted_refresh_token
                    """,
                    (
                        user.id,
                        user.email.value,
                        encrypted_refresh_token
                    )
                )

    async def delete(self, user_id: UUID) -> None:

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    DELETE FROM users WHERE users.id = %s
                    """,
                    (user_id,)
                )