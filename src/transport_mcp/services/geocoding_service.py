import httpx

from transport_mcp.exceptions import GeocodingError

YANDEX_GEOCODER_URL = "https://geocode-maps.yandex.ru/1.x/"


class GeocodingService:
    """Geocodes a free-form address using the Yandex Geocoder API."""

    def __init__(
        self,
        http: httpx.AsyncClient,
        api_key: str,
        default_locality: str = "Томск",
    ) -> None:
        self._http = http
        self._api_key = api_key
        self._default_locality = default_locality

    async def geocode(self, address: str) -> tuple[float, float]:
        """Geocode an address using OpenStreetMap Nominatim API."""
        nominatim_url = "https://nominatim.openstreetmap.org/search"
        
        query = address if self._default_locality.lower() in address.lower() else (
            f"{self._default_locality}, {address}"
        )
        
        params = {
            "q": query,
            "format": "json",
            "limit": 1,
            "addressdetails": 1
        }
        
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"}
        
        try:
            response = await self._http.get(nominatim_url, params=params, headers=headers)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise GeocodingError(f"OSM Nominatim request failed: {exc}") from exc

        if not data:
            raise GeocodingError(f"Address not found via OSM: {address!r}")

        try:
            result = data[0]
            return float(result["lat"]), float(result["lon"])
        except (KeyError, ValueError, IndexError) as exc:
            raise GeocodingError(f"Unexpected OSM Nominatim response: {exc}") from exc

    async def search_nearby_stops(self, lat: float, lon: float, radius_m: int) -> list[dict]:
        """Search for stops using OpenStreetMap Overpass API."""
        overpass_url = "https://overpass-api.de/api/interpreter"
        
        # Overpass QL query: find nodes with highway=bus_stop or railway=tram_stop
        # within a certain radius (around lat, lon)
        query = f"""
        [out:json];
        (
          node["highway"="bus_stop"](around:{radius_m},{lat},{lon});
          node["public_transport"="stop_position"](around:{radius_m},{lat},{lon});
          node["railway"="tram_stop"](around:{radius_m},{lat},{lon});
        );
        out body;
        """
        
        try:
            # Overpass returns HTTP 406 if Accept is missing or doesn't include
            # application/json; httpx's default is "*/*" which is rejected.
            headers = {
                "User-Agent": "Tomsk-Transport-MCP/1.0 (diploma research)",
                "Accept": "application/json",
            }
            response = await self._http.post(overpass_url, data={"data": query}, headers=headers)
            response.raise_for_status()
            data = response.json()
        except httpx.HTTPError as exc:
            raise GeocodingError(f"OpenStreetMap Overpass request failed: {exc}") from exc

        from transport_mcp.utils.geo import haversine_m
        
        # Dictionary to store the closest stop for each unique name
        unique_stops: dict[str, dict] = {}
        
        for element in data.get("elements", []):
            s_lat = element["lat"]
            s_lon = element["lon"]
            tags = element.get("tags", {})
            
            name = tags.get("name") or tags.get("official_name") or "Остановка"
            dist = haversine_m(lat, lon, s_lat, s_lon)
            
            # If we haven't seen this name yet, or this stop is closer than the previous one
            if name not in unique_stops or dist < unique_stops[name]["distance_m"]:
                unique_stops[name] = {
                    "id": element["id"],
                    "name": name,
                    "lat": s_lat,
                    "lon": s_lon,
                    "distance_m": dist
                }
            
        # Convert back to list and sort by distance
        results = list(unique_stops.values())
        results.sort(key=lambda x: x["distance_m"])
        return results
