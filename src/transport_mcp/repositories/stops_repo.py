from collections.abc import Iterable

from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.domain import FetchedStop, Stop, StopWithDistance
from transport_mcp.utils.geo import haversine_m
from transport_mcp.utils.transport_constants import AVG_BUS_SPEED_MPS


class StopsRepository:
    def __init__(self, factory: ConnectionFactory) -> None:
        self._factory = factory

    async def list_by_route(self, route_id: str, direction: int = 0) -> list[Stop]:
        async with self._factory.connect() as conn:
            cursor = await conn.execute(
                """
                SELECT s.id, s.name, s.lat, s.lon,
                       s.wheelchair, s.shelter, s.bench
                FROM route_stops rs
                JOIN stops s ON s.id = rs.stop_id
                WHERE rs.route_id = ? AND rs.direction = ?
                ORDER BY rs.sequence
                """,
                (route_id, direction),
            )
            rows = await cursor.fetchall()
            await cursor.close()
        stops = [
            Stop(
                id=row["id"],
                name=row["name"],
                lat=row["lat"],
                lon=row["lon"],
                wheelchair=row["wheelchair"],
                shelter=row["shelter"],
                bench=row["bench"],
            )
            for row in rows
        ]
        _annotate_distances(stops)
        return stops

    async def count_for_route(self, route_id: str) -> int:
        async with self._factory.connect() as conn:
            cursor = await conn.execute(
                "SELECT COUNT(*) AS n FROM route_stops WHERE route_id = ?",
                (route_id,),
            )
            row = await cursor.fetchone()
            await cursor.close()
        return int(row["n"]) if row is not None else 0

    async def upsert_route_stops(
        self,
        route_id: str,
        direction: int,
        stops: Iterable[FetchedStop],
    ) -> int:
        """Replaces all stops of (route_id, direction) with the supplied list.

        The ``stops`` table is upserted by (name, lat, lon) so an existing
        stop record is reused; OSM tags are refreshed every time.
        Returns the number of stops linked to the route.
        """
        async with self._factory.connect() as conn:
            stop_ids = await _upsert_fetched_stops(conn, stops)
            await conn.execute(
                "DELETE FROM route_stops WHERE route_id = ? AND direction = ?",
                (route_id, direction),
            )
            seen: set[int] = set()
            sequence = 0
            for stop_id in stop_ids:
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
                sequence += 1
            await conn.commit()
        return sequence

    async def find_within_radius(
        self, lat: float, lon: float, radius_m: int
    ) -> list[StopWithDistance]:
        # Bounding-box prefilter.
        # 1 degree latitude ≈ 111_000 m.
        # 1 degree longitude ≈ 111_000 * cos(lat) m.
        from math import cos, radians

        lat_delta = radius_m / 111_000
        # Add a small buffer to delta to avoid edge cases
        lon_delta = radius_m / (111_000 * cos(radians(lat))) if cos(radians(lat)) > 0 else lat_delta

        lat_min, lat_max = lat - lat_delta, lat + lat_delta
        lon_min, lon_max = lon - lon_delta, lon + lon_delta

        async with self._factory.connect() as conn:
            cursor = await conn.execute(
                """
                SELECT id, name, lat, lon
                FROM stops
                WHERE lat BETWEEN ? AND ?
                  AND lon BETWEEN ? AND ?
                """,
                (lat_min, lat_max, lon_min, lon_max),
            )
            rows = await cursor.fetchall()
            await cursor.close()
        result: list[StopWithDistance] = []
        for r in rows:
            distance = haversine_m(lat, lon, r["lat"], r["lon"])
            if distance <= radius_m:
                result.append(
                    StopWithDistance(
                        id=r["id"],
                        name=r["name"],
                        lat=r["lat"],
                        lon=r["lon"],
                        distance_m=distance,
                    )
                )
        result.sort(key=lambda s: s.distance_m)
        return result


def _annotate_distances(stops: list[Stop]) -> None:
    """Fills ``distance_to_next_m`` and ``estimated_travel_time_s`` in-place."""
    for current, following in zip(stops, stops[1:]):
        distance = haversine_m(current.lat, current.lon, following.lat, following.lon)
        current.distance_to_next_m = distance
        current.estimated_travel_time_s = (
            distance / AVG_BUS_SPEED_MPS if AVG_BUS_SPEED_MPS > 0 else None
        )


async def _upsert_fetched_stops(conn, stops: Iterable[FetchedStop]) -> list[int]:
    ids: list[int] = []
    for stop in stops:
        await conn.execute(
            """
            INSERT INTO stops (name, lat, lon, wheelchair, shelter, bench)
            VALUES (?, ?, ?, ?, ?, ?)
            ON CONFLICT(name, lat, lon) DO UPDATE SET
                wheelchair = excluded.wheelchair,
                shelter    = excluded.shelter,
                bench      = excluded.bench
            """,
            (stop.name, stop.lat, stop.lon, stop.wheelchair, stop.shelter, stop.bench),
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
