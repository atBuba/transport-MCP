"""Persistence for the markdown schedule produced by the LLM parser."""

from datetime import datetime, timezone

from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.domain import ScheduleDocument


class ScheduleDocumentsRepository:
    def __init__(self, factory: ConnectionFactory) -> None:
        self._factory = factory

    async def get(self, route_id: str) -> ScheduleDocument | None:
        async with self._factory.connect() as conn:
            cursor = await conn.execute(
                """
                SELECT route_id, content_md, fetched_at
                FROM schedule_documents WHERE route_id = ?
                """,
                (route_id,),
            )
            row = await cursor.fetchone()
            await cursor.close()
        if row is None:
            return None
        return ScheduleDocument(
            route_id=row["route_id"],
            content_md=row["content_md"],
            fetched_at=row["fetched_at"],
        )

    async def set(self, route_id: str, content_md: str) -> ScheduleDocument:
        fetched_at = datetime.now(timezone.utc).isoformat()
        async with self._factory.connect() as conn:
            await conn.execute(
                """
                INSERT INTO schedule_documents (route_id, content_md, fetched_at)
                VALUES (?, ?, ?)
                ON CONFLICT(route_id) DO UPDATE SET
                    content_md = excluded.content_md,
                    fetched_at = excluded.fetched_at
                """,
                (route_id, content_md, fetched_at),
            )
            await conn.commit()
        return ScheduleDocument(
            route_id=route_id, content_md=content_md, fetched_at=fetched_at
        )
