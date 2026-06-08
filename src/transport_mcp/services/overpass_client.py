"""Async client for the Overpass API that fetches the ordered stops of a route.

The query is intentionally split into a relation lookup followed by a
member-node resolution. A naive ``(._;>;); out geom;`` works fine for a
small admin area like a single city, but for an oblast it pulls every
way and sub-node of every matching relation and reliably trips the
Overpass server timeout. Resolving stop-role nodes directly via
``node(r.routes)`` keeps the response small (only the bus stops, not the
road geometry).
"""

import asyncio
import logging
import re
import time

import httpx

from transport_mcp.domain import FetchedRoute, FetchedStop
from transport_mcp.exceptions import OverpassError

logger = logging.getLogger(__name__)

_REF_PATTERN = re.compile(r"^\d+$")

_QUERY_TEMPLATE = """
[out:json][timeout:{timeout}];
area["name"="{area}"]["admin_level"="{admin_level}"]->.searchArea;
relation(area.searchArea)["type"="route"]["route"~"bus|trolleybus|share_taxi|minibus"]["ref"="{ref}"]->.routes;
.routes out body;
node(r.routes);
out;
"""

_QUERY_BY_RELATION_ID_TEMPLATE = """
[out:json][timeout:{timeout}];
relation(id:{relation_id})->.routes;
.routes out body;
node(r.routes);
out;
"""


class OverpassRouteFetcher:
    def __init__(
        self,
        http: httpx.AsyncClient,
        overpass_url: str = "https://overpass-api.de/api/interpreter",
        area_name: str = "Томская область",
        admin_level: str = "4",
        request_timeout_s: float = 25.0,
        max_retries: int = 2,
        user_agent: str = "Tomsk-Transport-MCP/1.0 (diploma research)",
    ) -> None:
        self._http = http
        self._overpass_url = overpass_url
        self._area_name = area_name
        self._admin_level = admin_level
        self._request_timeout_s = request_timeout_s
        self._max_retries = max_retries
        self._user_agent = user_agent

    async def fetch_route_stops(self, ref: str) -> list[FetchedRoute]:
        if not _REF_PATTERN.match(ref):
            raise OverpassError(f"Invalid ref for Overpass query: {ref!r}")

        query = _QUERY_TEMPLATE.format(
            timeout=int(self._request_timeout_s),
            area=self._area_name,
            admin_level=self._admin_level,
            ref=ref,
        )

        data = await self._post_with_retries(query, ref)
        relations = _parse_relations(data)
        if not relations:
            logger.warning("Overpass returned no relations for ref=%s", ref)
        return relations

    async def fetch_by_relation_id(self, relation_id: int) -> list[FetchedRoute]:
        """Fetch a single OSM relation directly. Use when ``ref`` is ambiguous
        within the configured area (e.g. Tomsk city route 30 vs. Северск).
        """
        if not isinstance(relation_id, int) or relation_id <= 0:
            raise OverpassError(
                f"Invalid OSM relation id: {relation_id!r}"
            )

        query = _QUERY_BY_RELATION_ID_TEMPLATE.format(
            timeout=int(self._request_timeout_s),
            relation_id=relation_id,
        )

        data = await self._post_with_retries(query, f"rel/{relation_id}")
        relations = _parse_relations(data)
        if not relations:
            logger.warning(
                "Overpass returned no usable stops for relation %d", relation_id,
            )
        return relations

    async def _post_with_retries(self, query: str, ref: str) -> dict:
        attempt = 0
        backoff_s = 1.0
        last_error: Exception | None = None
        while attempt <= self._max_retries:
            attempt += 1
            started = time.monotonic()
            try:
                response = await self._http.post(
                    self._overpass_url,
                    data={"data": query},
                    headers={
                        "User-Agent": self._user_agent,
                        # Overpass returns 406 if Accept is missing or "*/*".
                        "Accept": "application/json",
                    },
                    timeout=self._request_timeout_s,
                )
            except (httpx.TimeoutException, httpx.TransportError) as exc:
                last_error = exc
                logger.info(
                    "Overpass attempt %d for ref=%s failed: %s",
                    attempt, ref, type(exc).__name__,
                )
                if attempt > self._max_retries:
                    break
                await asyncio.sleep(backoff_s)
                backoff_s *= 2
                continue

            elapsed = time.monotonic() - started
            if response.status_code in {429, 502, 503, 504}:
                last_error = OverpassError(
                    f"Overpass returned HTTP {response.status_code}"
                )
                logger.info(
                    "Overpass attempt %d for ref=%s got HTTP %d after %.2fs",
                    attempt, ref, response.status_code, elapsed,
                )
                if attempt > self._max_retries:
                    break
                await asyncio.sleep(backoff_s)
                backoff_s *= 2
                continue

            try:
                response.raise_for_status()
            except httpx.HTTPStatusError as exc:
                raise OverpassError(f"Overpass HTTP error: {exc}") from exc

            try:
                payload = response.json()
            except ValueError as exc:
                raise OverpassError(f"Overpass returned non-JSON: {exc}") from exc

            logger.info(
                "Overpass query for ref=%s succeeded in %.2fs", ref, elapsed
            )
            return payload

        message = (
            f"{type(last_error).__name__}: {last_error}"
            if last_error is not None
            else "unknown error"
        )
        raise OverpassError(
            f"Overpass request failed after {attempt} attempts ({message})"
        )


def _parse_relations(payload: dict) -> list[FetchedRoute]:
    elements = payload.get("elements", [])
    nodes_by_id: dict[int, dict] = {
        el["id"]: el for el in elements if el.get("type") == "node"
    }
    relations = [el for el in elements if el.get("type") == "relation"]

    routes: list[FetchedRoute] = []
    for index, relation in enumerate(relations):
        stops = tuple(_stops_for_relation(relation, nodes_by_id))
        if not stops:
            continue
        direction = 0 if index == 0 else 1
        routes.append(FetchedRoute(direction=direction, stops=stops))
        if direction == 1:
            break
    return routes


def _stops_for_relation(
    relation: dict, nodes_by_id: dict[int, dict]
) -> list[FetchedStop]:
    seen_ids: set[int] = set()
    result: list[FetchedStop] = []
    for member in relation.get("members", []):
        if member.get("type") != "node":
            continue
        role = member.get("role", "")
        if not role.startswith("stop"):
            continue
        node_id = member.get("ref")
        if node_id is None or node_id in seen_ids:
            continue
        seen_ids.add(node_id)

        node = nodes_by_id.get(node_id)
        if node is None:
            continue
        lat = node.get("lat")
        lon = node.get("lon")
        tags = node.get("tags", {})
        name = tags.get("name") or tags.get("official_name")
        if lat is None or lon is None or not name:
            continue
        result.append(
            FetchedStop(
                name=str(name),
                lat=float(lat),
                lon=float(lon),
                wheelchair=tags.get("wheelchair"),
                shelter=tags.get("shelter"),
                bench=tags.get("bench"),
            )
        )
    return result
