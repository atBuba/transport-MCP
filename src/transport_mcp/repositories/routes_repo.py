from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.domain import Route, RouteSummary


class RoutesRepository:
    def __init__(self, factory: ConnectionFactory) -> None:
        self._factory = factory

    async def list_active(self) -> list[RouteSummary]:
        async with self._factory.connect() as conn:
            cursor = await conn.execute(
                """
                SELECT id, short_name, long_name, carrier
                FROM routes
                WHERE is_active = 1
                ORDER BY id
                """
            )
            rows = await cursor.fetchall()
            await cursor.close()
        return [
            RouteSummary(
                id=row["id"],
                short_name=row["short_name"],
                long_name=row["long_name"],
                carrier=row["carrier"],
            )
            for row in rows
        ]

    async def get(self, route_id: str) -> Route | None:
        async with self._factory.connect() as conn:
            cursor = await conn.execute(
                """
                SELECT id, short_name, long_name, carrier, source_url, is_active
                FROM routes
                WHERE id = ?
                """,
                (route_id,),
            )
            row = await cursor.fetchone()
            await cursor.close()
        if row is None:
            return None
        return Route(
            id=row["id"],
            short_name=row["short_name"],
            long_name=row["long_name"],
            carrier=row["carrier"],
            source_url=row["source_url"],
            is_active=bool(row["is_active"]),
        )
