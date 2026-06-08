"""Seed data for route 112Д (Томск — Дзержинское).

Stop names follow the carrier's DOCX schedule (4 tables: будни ×2 +
выходные ×2). Some trips run via Серебряный бор / Тимирязевское — the
schedule footnote marks them; the seed lists every stop that may appear
in either direction. Coordinates are entered manually, reusing the 112С
values for shared central stops.
"""

from transport_mcp.db.seeds._types import RouteSeed, StopSeed

_INTERN = StopSeed("Интернационалистов", 56.5095, 85.0815)
_LENIN_SQ = StopSeed("пл. Ленина", 56.4881, 84.9485)
_LAGERNY = StopSeed("Лагерный сад", 56.4577, 84.9599)
_SEREBRYANY = StopSeed("Серебряный бор", 56.5005, 85.0815)
_TIMIRIAZEVSKOE = StopSeed("Тимирязевское", 56.4760, 84.8050)
_DZERZHINSKOE = StopSeed("Дзержинского", 56.4250, 84.7000)

_STOPS_FORWARD: list[StopSeed] = [
    _INTERN,
    _LENIN_SQ,
    _LAGERNY,
    _SEREBRYANY,
    _TIMIRIAZEVSKOE,
    _DZERZHINSKOE,
]

_STOPS_REVERSE: list[StopSeed] = [
    _DZERZHINSKOE,
    _LAGERNY,
    _LENIN_SQ,
    _INTERN,
]

ROUTE = RouteSeed(
    route_id="112D",
    short_name="112Д",
    long_name="Томск — Дзержинское",
    carrier="Перевозчик пассажир.online",
    source_url="https://xn--80aasi5akda.online/documents",
    stops_forward=_STOPS_FORWARD,
    stops_reverse=_STOPS_REVERSE,
)
