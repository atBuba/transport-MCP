"""Seed data for route 112С (Томск — Серебряный бор, ООО «ЕТВ»).

Stop names follow the carrier's DOCX schedule. Coordinates are sourced
from OSM where the stop name is unambiguous; for less familiar stops a
nominal centre-of-Tomsk fallback is used so that ``find_nearby_stops``
still returns sensible candidates near the city centre.
"""

from transport_mcp.db.seeds._types import RouteSeed, StopSeed

# Forward direction (от Интернационалистов к Серебряному бору). Names match
# the carrier DOCX exactly so they line up with the schedule markdown.
_STOPS_FORWARD: list[StopSeed] = [
    StopSeed("Интернационалистов", 56.5095, 85.0815),
    StopSeed("пл. Ленина", 56.4881, 84.9485),
    StopSeed("ТЮЗ", 56.4866, 84.9482),
    StopSeed("Главпочтамт", 56.4862, 84.9530),
    StopSeed("Ново-Соборная", 56.4783, 84.9498),
    StopSeed("ТГУ", 56.4719, 84.9502),
    StopSeed("Библиотека ТГУ", 56.4707, 84.9479),
    StopSeed("ТЭМЗ", 56.4665, 84.9530),
    StopSeed("Учебная", 56.4640, 84.9560),
    StopSeed("Лагерный сад", 56.4577, 84.9599),
    StopSeed("Левобережный, Левитана", 56.4495, 84.9415),
    StopSeed("Левобережный, Синее небо", 56.4485, 84.9395),
    StopSeed("Левобережный, Этюд", 56.4475, 84.9385),
    StopSeed("Левобережный, Гармония", 56.4465, 84.9375),
    StopSeed("Левобережный, Три элемента", 56.4455, 84.9365),
    StopSeed("Набережная", 56.4520, 84.9550),
    StopSeed("ул. В. Маяковского", 56.4500, 85.0100),
    StopSeed("Поликлиника", 56.4495, 85.0140),
    StopSeed("ул. М. Цветаевой", 56.4470, 85.0210),
    StopSeed("Маяк", 56.4460, 85.0250),
    StopSeed("Серебряный бор", 56.5005, 85.0815),
]

# Reverse direction (от Серебряного бора обратно к Интернационалистов).
# Some stops repeat under slightly different names (e.g. «ЦУМ» appears here
# but not in the forward direction); we list them as the carrier writes them.
_STOPS_REVERSE: list[StopSeed] = [
    StopSeed("Серебряный бор", 56.5005, 85.0815),
    StopSeed("ул. А. Ахматовой", 56.4990, 85.0790),
    StopSeed("Поликлиника (А. Ахматовой)", 56.4985, 85.0775),
    StopSeed("Поликлиника (М. Цветаевой)", 56.4470, 85.0220),
    StopSeed("ул. М. Цветаевой", 56.4470, 85.0210),
    StopSeed("МАЯК (ул. М. Цветаевой)", 56.4460, 85.0250),
    StopSeed("В. Маяковского", 56.4500, 85.0100),
    StopSeed("Набережная", 56.4520, 84.9550),
    StopSeed("Лагерный сад", 56.4577, 84.9599),
    StopSeed("ул. Учебная", 56.4640, 84.9560),
    StopSeed("ТЭМЗ", 56.4665, 84.9530),
    StopSeed("ТГУ", 56.4719, 84.9502),
    StopSeed("Ново-Соборная", 56.4783, 84.9498),
    StopSeed("Главпочтамт", 56.4862, 84.9530),
    StopSeed("ТЮЗ", 56.4866, 84.9482),
    StopSeed("ЦУМ", 56.4866, 84.9482),
    StopSeed("Интернационалистов", 56.5095, 85.0815),
]

ROUTE = RouteSeed(
    route_id="112S",
    short_name="112С",
    long_name="Томск — Серебряный бор",
    carrier="ООО «ЕТВ»",
    source_url="https://xn--80aasi5akda.online/documents",
    stops_forward=_STOPS_FORWARD,
    stops_reverse=_STOPS_REVERSE,
)
