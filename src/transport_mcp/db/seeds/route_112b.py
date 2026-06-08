"""Seed data for route 112Б (Томск — Борики).

Stop names follow the carrier's DOCX schedule (3 tables: будни / суббота /
воскресенье). Coordinates are entered manually using OSM lookups for
named villages along the western road out of Tomsk and the existing
112С values for shared central-Tomsk stops, matching the diploma's
hand-curation MVP approach.
"""

from transport_mcp.db.seeds._types import RouteSeed, StopSeed

# Shared central-Tomsk coordinates (kept identical to route 112С seed so
# that ``find_nearby_stops`` deduplicates correctly when the same physical
# stop is hit by multiple routes).
_INTERN = StopSeed("Интернационалистов", 56.5095, 85.0815)
_LENIN_SQ = StopSeed("пл. Ленина", 56.4881, 84.9485)
_TSUM = StopSeed("ЦУМ", 56.4866, 84.9482)
_LAGERNY = StopSeed("Лагерный сад", 56.4577, 84.9599)
_SEREBRYANY = StopSeed("Серебряный бор", 56.5005, 85.0815)

# Western-road stops out of Tomsk towards Борики village.
_KINOMIR = StopSeed("Киномир", 56.4810, 84.9510)
_DACHNY = StopSeed("Дач. городок", 56.4720, 84.8870)
_TIMIRIAZEVO = StopSeed("Тимирязево", 56.4760, 84.8050)
_ZORKALTSEVO = StopSeed("Зоркальцево", 56.4870, 84.7140)
_BEREZKINO = StopSeed("Березкино", 56.4853, 84.6295)
_POROSINO = StopSeed("Поросино", 56.5505, 84.7604)
_BYKOVO = StopSeed("Быково", 56.5450, 84.7350)
_PETROVO = StopSeed("Петрово", 56.5650, 84.7800)
_BORIKI = StopSeed("Борики", 56.5563, 84.7823)

_STOPS_FORWARD: list[StopSeed] = [
    _INTERN,
    _TSUM,
    _LENIN_SQ,
    _KINOMIR,
    _LAGERNY,
    _SEREBRYANY,
    _DACHNY,
    _TIMIRIAZEVO,
    _ZORKALTSEVO,
    _BEREZKINO,
    _POROSINO,
    _BYKOVO,
    _POROSINO,
    _PETROVO,
    _BORIKI,
    _BEREZKINO,
]

_STOPS_REVERSE: list[StopSeed] = [
    _BEREZKINO,
    _POROSINO,
    _BORIKI,
    _PETROVO,
    _BYKOVO,
    _POROSINO,
    _ZORKALTSEVO,
    _TIMIRIAZEVO,
    _DACHNY,
    _SEREBRYANY,
    _LAGERNY,
    _KINOMIR,
    _LENIN_SQ,
    _INTERN,
]

ROUTE = RouteSeed(
    route_id="112B",
    short_name="112Б",
    long_name="Томск — Борики",
    carrier="Перевозчик пассажир.online",
    source_url="https://xn--80aasi5akda.online/documents",
    stops_forward=_STOPS_FORWARD,
    stops_reverse=_STOPS_REVERSE,
)
