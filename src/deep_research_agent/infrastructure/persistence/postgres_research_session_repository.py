from __future__ import annotations

from uuid import UUID

from psycopg import AsyncConnection
from psycopg.rows import DictRow
from psycopg_pool import AsyncConnectionPool

from deep_research_agent.domain.repositories.research_session import ResearchSessionRepository
from deep_research_agent.domain.entities.research_session import ResearchSession
from deep_research_agent.domain.value_objects.research_session_status import ResearchSessionStatus

class PostgresResearchSessionRepository(ResearchSessionRepository):

    def __init__(self,pool:AsyncConnectionPool[AsyncConnection[DictRow]]) -> None:
        self._pool = pool

    async def save(self, session: ResearchSession) -> None:

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    INSERT INTO research_sessions
                        (session_id,user_id,session_status)
                    VALUES (%s,%s,%s)
                    ON CONFLICT (session_id,user_id) DO UPDATE SET
                        session_status = EXCLUDED.session_status
                    WHERE research_sessions.session_status IS DISTINCT FROM EXCLUDED.session_status
                    """,
                    (
                        session.session_id,
                        session.user_id,
                        session.status
                    )
                )

    async def get_session(self, session_id: UUID) -> ResearchSession | None:

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    SELECT session_id,user_id,session_status FROM research_sessions
                    WHERE session_id = %s
                    """,
                    (session_id,)
                )

                row = await cur.fetchone()
                if not row:
                    return None
                return ResearchSession(
                    session_id=row['session_id'],
                    user_id=row['user_id'],
                    status=ResearchSessionStatus[row['session_status']]
                )

    async def delete_session(self, session_id: UUID) -> None:
        
        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    DELETE FROM research_sessions
                    WHERE research_sessions.session_id = %s
                    """,
                    (session_id,)
                )

    async def update_session_status(self, session_id: UUID, status: ResearchSessionStatus) -> None:

        async with self._pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    """
                    UPDATE research_sessions SET
                        session_status = %s
                    WHERE research_sessions.session_id = %s
                    """,
                    (
                        status,
                        session_id
                    )
                )