from __future__ import annotations

from pgvector.psycopg import register_vector_async
from psycopg import AsyncConnection
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool, PoolTimeout

from deep_research_agent.config.database import database_settings

async def _configure(conn: AsyncConnection[DictRow]) -> None:
    await register_vector_async(conn)

async def create_connection_pool() -> AsyncConnectionPool[AsyncConnection[DictRow]]:
    pool:AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
            conninfo=database_settings.postgres_dsn,
            min_size=1,
            max_size=5,
            configure=_configure,
            kwargs={
                'autocommit':True,
                'prepare_threshold': 0,
                'row_factory':dict_row
            },
            open=False
        )

    try:
        await pool.open(wait=True,timeout=database_settings.postgres_connection_timeout)
        return pool
    except PoolTimeout as ex:
        await pool.close()
        raise RuntimeError(
            f"Postgres doesn't respond in {database_settings.postgres_connection_timeout} seconds"
        )
    except Exception as ex:
        await pool.close()
        raise RuntimeError(f"Failed to initialize Postgres pool: {ex}") from ex