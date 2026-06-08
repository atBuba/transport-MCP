"""Idempotent upsert primitives shared by per-route seed modules."""

from collections.abc import Iterable

from transport_mcp.db.seeds._types import RouteSeed, StopSeed


async def upsert_route(conn, route: RouteSeed) -> None:
    await conn.execute(
        """
        INSERT INTO routes (id, short_name, long_name, carrier, source_url, is_active)
        VALUES (?, ?, ?, ?, ?, 1)
        ON CONFLICT(id) DO UPDATE SET
            short_name = excluded.short_name,
            long_name  = excluded.long_name,
            carrier    = excluded.carrier,
            source_url = excluded.source_url,
            is_active  = 1
        """,
        (
            route.route_id,
            route.short_name,
            route.long_name,
            route.carrier,
            route.source_url,
        ),
    )


async def upsert_stops(conn, stops: Iterable[StopSeed]) -> list[int]:
    ids: list[int] = []
    for stop in stops:
        await conn.execute(
            "INSERT OR IGNORE INTO stops (name, lat, lon) VALUES (?, ?, ?)",
            (stop.name, stop.lat, stop.lon),
        )
        cursor = await conn.execute(
            "SELECT id FROM stops WHERE name = ? AND lat = ? AND lon = ?",
            (stop.name, stop.lat, stop.lon),
        )
        row = await cursor.fetchone()
        await cursor.close()
        if row is None:
            raise RuntimeError(f"Failed to upsert stop: {stop.name}")
        ids.append(row["id"])
    return ids


async def link_route_stops(
    conn, route_id: str, direction: int, stop_ids: list[int]
) -> None:
    await conn.execute(
        "DELETE FROM route_stops WHERE route_id = ? AND direction = ?",
        (route_id, direction),
    )
    seen: set[int] = set()
    for sequence, stop_id in enumerate(stop_ids):
        # PRIMARY KEY (route_id, stop_id, direction) blocks duplicate stops
        # within a single direction; collapse repeats by skipping them here.
        if stop_id in seen:
            continue
        seen.add(stop_id)
        await conn.execute(
            """
            INSERT INTO route_stops (route_id, stop_id, sequence, direction)
            VALUES (?, ?, ?, ?)
            """,
            (route_id, stop_id, sequence, direction),
        )


async def apply_route(conn, route: RouteSeed) -> tuple[int, int]:
    """Upsert a single route and return (forward_count, reverse_count)."""
    await upsert_route(conn, route)
    forward_ids = await upsert_stops(conn, route.stops_forward)
    reverse_ids = await upsert_stops(conn, route.stops_reverse)
    await link_route_stops(conn, route.route_id, 0, forward_ids)
    await link_route_stops(conn, route.route_id, 1, reverse_ids)
    return len(route.stops_forward), len(route.stops_reverse)
