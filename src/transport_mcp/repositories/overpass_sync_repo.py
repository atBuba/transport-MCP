from datetime import datetime, timedelta, timezone

from transport_mcp.db.connection import ConnectionFactory


class OverpassSyncRepository:
    """Tracks when each route was last synchronised with the Overpass API.

    ``is_fresh`` returns ``True`` regardless of status: even a recent failure
    must throttle further Overpass requests so the server does not hammer
    the public API during an outage.
    """

    def __init__(self, factory: ConnectionFactory) -> None:
        self._factory = factory

    async def is_fresh(self, route_id: str, ttl_hours: int) -> bool:
        async with self._factory.connect() as conn:
            cursor = await conn.execute(
                "SELECT last_synced_at FROM overpass_sync WHERE route_id = ?",
                (route_id,),
            )
            row = await cursor.fetchone()
            await cursor.close()
        if row is None:
            return False
        try:
            last = datetime.fromisoformat(row["last_synced_at"])
        except ValueError:
            return False
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) - last < timedelta(hours=ttl_hours)

    async def mark_ok(self, route_id: str, stops_count: int) -> None:
        await self._upsert(route_id, "ok", None, stops_count)

    async def mark_failed(self, route_id: str, error: str) -> None:
        await self._upsert(route_id, "failed", error, 0)

    async def mark_skipped(self, route_id: str, reason: str) -> None:
        await self._upsert(route_id, "skipped", reason, 0)

    async def _upsert(
        self,
        route_id: str,
        status: str,
        error: str | None,
        stops_count: int,
    ) -> None:
        now = datetime.now(timezone.utc).isoformat()
        async with self._factory.connect() as conn:
            await conn.execute(
                """
                INSERT INTO overpass_sync
                    (route_id, last_synced_at, status, error_message, stops_count)
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(route_id) DO UPDATE SET
                    last_synced_at = excluded.last_synced_at,
                    status         = excluded.status,
                    error_message  = excluded.error_message,
                    stops_count    = excluded.stops_count
                """,
                (route_id, now, status, error, stops_count),
            )
            await conn.commit()
