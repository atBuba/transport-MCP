from fastmcp import FastMCP
from fastmcp.exceptions import ToolError

from transport_mcp.domain import StopWithDistance
from transport_mcp.exceptions import GeocodingError
from transport_mcp.services.geocoding_service import GeocodingService
from transport_mcp.services.stops_service import StopsService


def register(
    mcp: FastMCP,
    stops_service: StopsService,
    geocoding_service: GeocodingService,
) -> None:
    @mcp.tool
    async def find_nearby_stops(
        address: str, radius_m: int = 500
    ) -> list[StopWithDistance]:
        """Geocode the address and return public transport stops from Yandex Search API.

        Results are sorted by distance ascending. Each item includes id, name, lat, lon, distance_m.
        """
        try:
            lat, lon = await geocoding_service.geocode(address)
            raw_stops = await geocoding_service.search_nearby_stops(lat, lon, radius_m)
        except GeocodingError as exc:
            raise ToolError(str(exc)) from exc
            
        return [
            StopWithDistance(
                id=int(s["id"]),
                name=s["name"],
                lat=s["lat"],
                lon=s["lon"],
                distance_m=s["distance_m"]
            )
            for s in raw_stops
        ]
