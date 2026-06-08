"""Seed data for route 26 (Авангард — Кольцевая Алтайская).

Source: rasptomsk.ru publishes only the terminal-stop departure times
as an image; the intermediate stop list is not part of that primary
source. For the MVP we record only the two terminals — extending the
list would require a secondary source (OSM relations or 2GIS), which
the diploma explicitly excludes from scope.

Coordinates are taken from OSM Nominatim search results.
"""

from transport_mcp.db.seeds._types import RouteSeed, StopSeed

_AVANGARD = StopSeed("Авангард", 56.5206042, 85.0468483)
_KOLTSEVAYA = StopSeed("Кольцевая Алтайская", 56.4801645, 85.0127288)

ROUTE = RouteSeed(
    route_id="26",
    short_name="26",
    long_name="Авангард — Кольцевая Алтайская",
    carrier="rasptomsk.ru",
    source_url="https://rasptomsk.ru/upload/files/26-dop-02-2026.jpg",
    stops_forward=[_AVANGARD, _KOLTSEVAYA],
    stops_reverse=[_KOLTSEVAYA, _AVANGARD],
)
