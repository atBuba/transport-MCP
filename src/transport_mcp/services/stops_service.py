import asyncio
import logging

from transport_mcp.domain import Stop, StopWithDistance
from transport_mcp.exceptions import OverpassError, RouteNotFoundError
from transport_mcp.repositories.overpass_sync_repo import OverpassSyncRepository
from transport_mcp.repositories.routes_repo import RoutesRepository
from transport_mcp.repositories.stops_repo import StopsRepository
from transport_mcp.services.overpass_client import OverpassRouteFetcher
from transport_mcp.services.route_osm_ref import (
    osm_ref_for_route,
    osm_relation_override_for_route,
)

logger = logging.getLogger(__name__)


class StopsService:
    """Lists stops for a route, transparently enriching from Overpass on demand."""

    def __init__(
        self,
        stops_repo: StopsRepository,
        routes_repo: RoutesRepository,
        overpass_fetcher: OverpassRouteFetcher | None = None,
        overpass_sync_repo: OverpassSyncRepository | None = None,
        sync_ttl_hours: int = 168,
        min_stops_threshold: int = 3,
    ) -> None:
        self._stops_repo = stops_repo
        self._routes_repo = routes_repo
        self._overpass_fetcher = overpass_fetcher
        self._overpass_sync_repo = overpass_sync_repo
        self._sync_ttl_hours = sync_ttl_hours
        self._min_stops_threshold = min_stops_threshold
        self._locks: dict[str, asyncio.Lock] = {}

    async def list_for_route(self, route_id: str) -> list[Stop]:
        route = await self._routes_repo.get(route_id)
        if route is None:
            raise RouteNotFoundError(f"Route {route_id!r} not found")

        stops = await self._stops_repo.list_by_route(route_id)
        if len(stops) >= self._min_stops_threshold:
            return stops

        if self._overpass_fetcher is None or self._overpass_sync_repo is None:
            return stops

        relation_override = osm_relation_override_for_route(route)
        ref = None if relation_override is not None else osm_ref_for_route(route)
        if relation_override is None and ref is None:
            return stops

        if await self._overpass_sync_repo.is_fresh(route_id, self._sync_ttl_hours):
            return stops

        async with self._lock_for(route_id):
            stops = await self._stops_repo.list_by_route(route_id)
            if len(stops) >= self._min_stops_threshold:
                return stops
            if await self._overpass_sync_repo.is_fresh(route_id, self._sync_ttl_hours):
                return stops

            try:
                if relation_override is not None:
                    relations = await self._overpass_fetcher.fetch_by_relation_id(
                        relation_override
                    )
                else:
                    relations = await self._overpass_fetcher.fetch_route_stops(ref)
            except OverpassError as exc:
                logger.warning("Overpass fetch failed for %s: %s", route_id, exc)
                await self._overpass_sync_repo.mark_failed(route_id, str(exc))
                return stops

            if not relations:
                await self._overpass_sync_repo.mark_skipped(
                    route_id, "no matching relations"
                )
                return stops

            total = 0
            for relation in relations:
                total += await self._stops_repo.upsert_route_stops(
                    route_id, relation.direction, relation.stops
                )
            await self._overpass_sync_repo.mark_ok(route_id, total)
            logger.info(
                "Overpass enrichment for %s: %d stops across %d relation(s)",
                route_id, total, len(relations),
            )
            return await self._stops_repo.list_by_route(route_id)

    async def find_within_radius(
        self, lat: float, lon: float, radius_m: int
    ) -> list[StopWithDistance]:
        return await self._stops_repo.find_within_radius(lat, lon, radius_m)

    def _lock_for(self, route_id: str) -> asyncio.Lock:
        lock = self._locks.get(route_id)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[route_id] = lock
        return lock
