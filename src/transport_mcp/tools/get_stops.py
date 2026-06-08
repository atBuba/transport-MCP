from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from transport_mcp.domain import Stop
from transport_mcp.exceptions import RouteNotFoundError
from transport_mcp.services.stops_service import StopsService


def register(mcp: FastMCP, stops_service: StopsService) -> None:
    @mcp.tool
    async def get_stops(route_id: str) -> list[Stop]:
        """Returns the ordered list of stops for the given route id (e.g. "112S", "12").

        Each stop includes:
        - ``id``, ``name``, ``lat``, ``lon`` — basic identification and coordinates;
        - ``distance_to_next_m`` — geodesic distance to the next stop (``null`` for
          the final stop);
        - ``estimated_travel_time_s`` — coarse ETA to the next stop assuming an
          average Tomsk city bus speed (``null`` for the final stop);
        - ``wheelchair`` / ``shelter`` / ``bench`` — OSM accessibility tags if known,
          otherwise ``null``.

        For routes without curated stops in the database, the server lazily fetches
        the topology from the public Overpass API (OpenStreetMap) on the first call
        and persists the result; subsequent calls are served from the database.
        """
        try:
            return await stops_service.list_for_route(route_id)
        except RouteNotFoundError as exc:
            raise ToolError(str(exc)) from exc
