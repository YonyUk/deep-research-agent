from __future__ import annotations

import asyncio
from psycopg import AsyncConnection
from psycopg.rows import DictRow,dict_row
from psycopg_pool import AsyncConnectionPool,PoolTimeout

from deep_research_agent.domain.repositories.user import UserRepository
from deep_research_agent.application.ports.encryption_service import EncryptionService
from deep_research_agent.domain.entities.user import User

class PostgresUserRepository(UserRepository):

    def __init__(self,dsn:str,encryption_service:EncryptionService,connection_timeout:int=10) -> None:
        self._connection_timeout = connection_timeout
        self._encryption_service = encryption_service
        self._pool:AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
            conninfo=dsn,
            min_size=1,
            max_size=5,
            kwargs={'row_factory':dict_row},
            open=False
        )
        self._opened = False
        self._init_lock = asyncio.Lock()

    async def _ensure_open(self) -> AsyncConnectionPool[AsyncConnection[DictRow]]:
        if self._opened:
            return self._pool

        async with self._init_lock:
            if not self._opened:
                try:
                    await self._pool.open(wait=True,timeout=self._connection_timeout)
                    self._opened = True
                except PoolTimeout as ex:
                    await self._pool.close()
                    raise RuntimeError(
                        f"Postgres doesn't respond in {self._connection_timeout} seconds"
                    )
                except Exception as ex:
                    await self._pool.close()
                    raise RuntimeError(f"Failed to initialize Postgres pool: {ex}") from ex
            return self._pool

    async def get_by_id(self, user_id: str) -> User | None:

        pool = await self._ensure_open()
        async with pool.connection() as conn:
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

                return User(
                    id=row['id'],
                    email=row['email'],
                    refresh_token=self._encryption_service.decrypt(row['encrypted_refresh_token'])
                )