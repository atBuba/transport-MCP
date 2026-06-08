"""Seed data for route 29 (Спичфабрика «Сибирь» — Карандашная фабрика).

Like route 26, the rasptomsk.ru schedule image lists only the terminal
departures; intermediate stops are not published there. Coordinates are
taken from OSM Nominatim (Спичфабрика — микрорайон centre, Карандашная
фабрика — bus stop near the factory).
"""

from transport_mcp.db.seeds._types import RouteSeed, StopSeed

_SPICHFABRIKA = StopSeed("Спичфабрика «Сибирь»", 56.5287011, 85.0333250)
_KARANDASH = StopSeed("Карандашная фабрика", 56.5093981, 84.9351825)

ROUTE = RouteSeed(
    route_id="29",
    short_name="29",
    long_name="Спичфабрика «Сибирь» — Карандашная фабрика",
    carrier="rasptomsk.ru",
    source_url="https://rasptomsk.ru/upload/files/29-full-DS1-01-2025.jpg",
    stops_forward=[_SPICHFABRIKA, _KARANDASH],
    stops_reverse=[_KARANDASH, _SPICHFABRIKA],
)
