"""Composition root for the ``transport-mcp-seed`` console script.

Applies the SQL schema and upserts every route declared in
``transport_mcp.db.seeds.ALL_ROUTES``. Running this multiple times is
safe — both schema application and route upserts are idempotent.
"""

import asyncio

from transport_mcp.config import get_settings
from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.db.migrations import apply_schema
from transport_mcp.db.seeds import ALL_ROUTES
from transport_mcp.db.seeds._upsert import apply_route


async def seed() -> None:
    settings = get_settings()
    factory = ConnectionFactory(settings.db_path)
    await apply_schema(factory)
    summary: list[str] = []
    async with factory.connect() as conn:
        for route in ALL_ROUTES:
            forward, reverse = await apply_route(conn, route)
            summary.append(
                f"  {route.route_id} ({route.short_name}): "
                f"{forward} forward + {reverse} reverse stops"
            )
        await conn.commit()
    print(f"Seeded {len(ALL_ROUTES)} routes at {settings.db_path}:")
    for line in summary:
        print(line)


def main() -> None:
    asyncio.run(seed())


if __name__ == "__main__":
    main()
