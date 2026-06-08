from datetime import datetime, timedelta, timezone

from transport_mcp.db.connection import ConnectionFactory


class CacheMetaRepository:
    def __init__(self, factory: ConnectionFactory) -> None:
        self._factory = factory

    async def is_fresh(self, route_id: str, ttl_hours: int) -> bool:
        async with self._factory.connect() as conn:
            cursor = await conn.execute(
                "SELECT last_fetched_at, status FROM cache_meta WHERE route_id = ?",
                (route_id,),
            )
            row = await cursor.fetchone()
            await cursor.close()
        if row is None or row["status"] != "ok":
            return False
        try:
            last = datetime.fromisoformat(row["last_fetched_at"])
        except ValueError:
            return False
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - last < timedelta(hours=ttl_hours)

    async def mark_ok(self, route_id: str) -> None:
        await self._upsert(route_id, "ok", None)

    async def mark_failed(self, route_id: str, error: str) -> None:
        await self._upsert(route_id, "failed", error)

    async def _upsert(self, route_id: str, status: str, error: str | None) -> None:
        now = datetime.now(timezone.utc).isoformat()
        async with self._factory.connect() as conn:
            await conn.execute(
                """
                INSERT INTO cache_meta (route_id, last_fetched_at, status, error_message)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(route_id) DO UPDATE SET
                    last_fetched_at = excluded.last_fetched_at,
                    status          = excluded.status,
                    error_message   = excluded.error_message
                """,
                (route_id, now, status, error),
            )
            await conn.commit()
