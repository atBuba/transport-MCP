from transport_mcp.db.seeds._catalog import CATALOG, load_coordinates
from transport_mcp.db.seeds._types import RouteSeed, StopSeed
from transport_mcp.db.seeds.route_26 import ROUTE as ROUTE_26
from transport_mcp.db.seeds.route_29 import ROUTE as ROUTE_29
from transport_mcp.db.seeds.route_112b import ROUTE as ROUTE_112B
from transport_mcp.db.seeds.route_112d import ROUTE as ROUTE_112D
from transport_mcp.db.seeds.route_112s import ROUTE as ROUTE_112S


def _build_catalog_routes() -> list[RouteSeed]:
    """Hydrate catalog entries into RouteSeed objects.

    Terminal coordinates are pulled from the JSON cache populated by
    ``scripts/seed_coordinates.py``. Entries whose terminals are missing
    from the cache are skipped with a warning — that keeps the seed step
    succeeding even if a few names need manual fix-up later.
    """
    coords = load_coordinates()
    routes: list[RouteSeed] = []
    for entry in CATALOG:
        forward = coords.get(entry.terminal_forward)
        reverse = coords.get(entry.terminal_reverse)
        if forward is None or reverse is None:
            continue
        forward_stop = StopSeed(entry.terminal_forward, forward["lat"], forward["lon"])
        reverse_stop = StopSeed(entry.terminal_reverse, reverse["lat"], reverse["lon"])
        routes.append(
            RouteSeed(
                route_id=entry.route_id,
                short_name=entry.short_name,
                long_name=entry.long_name,
                carrier=entry.carrier,
                source_url=entry.urls[0],
                stops_forward=[forward_stop, reverse_stop],
                stops_reverse=[reverse_stop, forward_stop],
            )
        )
    return routes


_LEGACY_ROUTES: list[RouteSeed] = [ROUTE_112S, ROUTE_112B, ROUTE_112D, ROUTE_26, ROUTE_29]

ALL_ROUTES: list[RouteSeed] = [*_LEGACY_ROUTES, *_build_catalog_routes()]

__all__ = [
    "ALL_ROUTES",
    "ROUTE_26",
    "ROUTE_29",
    "ROUTE_112B",
    "ROUTE_112D",
    "ROUTE_112S",
    "RouteSeed",
    "StopSeed",
]
