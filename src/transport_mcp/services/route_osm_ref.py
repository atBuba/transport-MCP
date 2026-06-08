"""Mapping from internal route ids to the OSM ``ref`` used by Overpass.

Some legacy routes are seeded by hand from carrier-provided documents and
already have a curated list of stops in the database. For those the
Overpass enrichment must be a no-op so that hand-curated names and order
are not overwritten by community OSM data.
"""

from transport_mcp.domain import Route

LEGACY_SEED_ONLY: frozenset[str] = frozenset({"112S", "112B", "112D", "26", "29"})

# Direct OSM-relation overrides for routes whose ``ref`` is ambiguous within
# the configured area. Tomsk Oblast has several different bus routes that
# share the same ``ref`` (Tomsk city vs. Северск vs. inter-city), so a plain
# ref-based query may pick the wrong relation. When an entry is present here,
# StopsService bypasses the ref lookup and fetches that relation directly.
OSM_RELATION_OVERRIDES: dict[str, int] = {
    # Route 30 (Инженерный центр — Троллейбусное депо, Tomsk city). The
    # ref=30 query also matches the Северск route "Ленинградская — ПАТП"
    # (relation 16306361), which lands first and shadows the Tomsk one.
    "30": 16306385,
}


def osm_ref_for_route(route: Route) -> str | None:
    """Returns the numeric ``ref`` to query OSM for, or ``None`` to skip OSM."""
    if route.id in LEGACY_SEED_ONLY:
        return None
    digits = "".join(c for c in route.short_name if c.isdigit())
    return digits or None


def osm_relation_override_for_route(route: Route) -> int | None:
    """Returns the explicit OSM relation id to fetch, or ``None``."""
    if route.id in LEGACY_SEED_ONLY:
        return None
    return OSM_RELATION_OVERRIDES.get(route.id)
