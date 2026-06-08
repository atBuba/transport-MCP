from dataclasses import dataclass


@dataclass(frozen=True)
class StopSeed:
    name: str
    lat: float
    lon: float


@dataclass(frozen=True)
class RouteSeed:
    """Static description of a public-transport route used by ``db.seed``.

    Stops are listed in the same order as they appear in the carrier's
    schedule, separately for each direction (0 = forward, 1 = reverse).
    Coordinates are entered manually because no GTFS feed is available
    for Tomsk's public transport — see the diploma chapter on data
    availability for the rationale.
    """

    route_id: str
    short_name: str
    long_name: str
    carrier: str
    source_url: str
    stops_forward: list[StopSeed]
    stops_reverse: list[StopSeed]
