"""Integration tests for ``StopsService.list_for_route`` and its Overpass path."""

from pathlib import Path
from unittest.mock import AsyncMock

import pytest

from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.db.migrations import apply_schema
from transport_mcp.domain import FetchedRoute, FetchedStop
from transport_mcp.exceptions import OverpassError, RouteNotFoundError
from transport_mcp.repositories.overpass_sync_repo import OverpassSyncRepository
from transport_mcp.repositories.routes_repo import RoutesRepository
from transport_mcp.repositories.stops_repo import StopsRepository
from transport_mcp.services.stops_service import StopsService
from transport_mcp.utils.geo import haversine_m
from transport_mcp.utils.transport_constants import AVG_BUS_SPEED_MPS


async def _seed_route(factory: ConnectionFactory, route_id: str, stops: list[tuple[str, float, float]]) -> None:
    async with factory.connect() as conn:
        await conn.execute(
            "INSERT INTO routes (id, short_name, long_name, carrier) VALUES (?, ?, ?, ?)",
            (route_id, route_id, f"Route {route_id}", "Test"),
        )
        for sequence, (name, lat, lon) in enumerate(stops):
            await conn.execute(
                "INSERT OR IGNORE INTO stops (name, lat, lon) VALUES (?, ?, ?)",
                (name, lat, lon),
            )
            cursor = await conn.execute(
                "SELECT id FROM stops WHERE name=? AND lat=? AND lon=?",
                (name, lat, lon),
            )
            row = await cursor.fetchone()
            await cursor.close()
            await conn.execute(
                "INSERT INTO route_stops (route_id, stop_id, sequence, direction) "
                "VALUES (?, ?, ?, 0)",
                (route_id, row["id"], sequence),
            )
        await conn.commit()


@pytest.fixture
async def env(tmp_path: Path):
    factory = ConnectionFactory(tmp_path / "transport.db")
    await apply_schema(factory)
    routes_repo = RoutesRepository(factory)
    stops_repo = StopsRepository(factory)
    sync_repo = OverpassSyncRepository(factory)
    return factory, routes_repo, stops_repo, sync_repo


def _make_service(routes_repo, stops_repo, sync_repo, fetcher, **kwargs):
    return StopsService(
        stops_repo,
        routes_repo,
        overpass_fetcher=fetcher,
        overpass_sync_repo=sync_repo,
        sync_ttl_hours=kwargs.get("sync_ttl_hours", 168),
        min_stops_threshold=kwargs.get("min_stops_threshold", 3),
    )


async def test_route_not_found(env) -> None:
    factory, routes_repo, stops_repo, sync_repo = env
    fetcher = AsyncMock()
    service = _make_service(routes_repo, stops_repo, sync_repo, fetcher)
    with pytest.raises(RouteNotFoundError):
        await service.list_for_route("ghost")
    fetcher.fetch_route_stops.assert_not_called()


async def test_fetches_overpass_when_thin_db(env) -> None:
    factory, routes_repo, stops_repo, sync_repo = env
    await _seed_route(factory, "12", [("Конечная А", 56.50, 84.95), ("Конечная Б", 56.51, 84.96)])

    fetched = [
        FetchedRoute(
            direction=0,
            stops=(
                FetchedStop(name="Лагерный сад", lat=56.4847, lon=84.9483, wheelchair="yes"),
                FetchedStop(name="пл. Ленина", lat=56.4881, lon=84.9485, shelter="yes"),
                FetchedStop(name="ЦУМ", lat=56.4905, lon=84.9500),
                FetchedStop(name="Дзержинская", lat=56.4951, lon=84.9521),
                FetchedStop(name="Мостовая", lat=56.5008, lon=84.9550),
            ),
        )
    ]
    fetcher = AsyncMock()
    fetcher.fetch_route_stops.return_value = fetched

    service = _make_service(routes_repo, stops_repo, sync_repo, fetcher)
    stops = await service.list_for_route("12")

    assert [s.name for s in stops] == [
        "Лагерный сад", "пл. Ленина", "ЦУМ", "Дзержинская", "Мостовая",
    ]
    assert stops[0].wheelchair == "yes"
    assert stops[1].shelter == "yes"
    fetcher.fetch_route_stops.assert_awaited_once_with("12")


async def test_second_call_does_not_hit_overpass(env) -> None:
    factory, routes_repo, stops_repo, sync_repo = env
    await _seed_route(factory, "12", [("A", 56.50, 84.95), ("B", 56.51, 84.96)])

    fetcher = AsyncMock()
    fetcher.fetch_route_stops.return_value = [
        FetchedRoute(
            direction=0,
            stops=(
                FetchedStop(name="X", lat=56.49, lon=84.94),
                FetchedStop(name="Y", lat=56.50, lon=84.95),
                FetchedStop(name="Z", lat=56.51, lon=84.96),
            ),
        )
    ]
    service = _make_service(routes_repo, stops_repo, sync_repo, fetcher)
    await service.list_for_route("12")
    await service.list_for_route("12")
    fetcher.fetch_route_stops.assert_awaited_once()


async def test_overpass_failure_returns_existing_stops(env) -> None:
    factory, routes_repo, stops_repo, sync_repo = env
    await _seed_route(factory, "12", [("A", 56.50, 84.95), ("B", 56.51, 84.96)])
    fetcher = AsyncMock()
    fetcher.fetch_route_stops.side_effect = OverpassError("boom")

    service = _make_service(routes_repo, stops_repo, sync_repo, fetcher)
    stops = await service.list_for_route("12")
    assert [s.name for s in stops] == ["A", "B"]
    assert await sync_repo.is_fresh("12", 24)


async def test_empty_relations_marked_skipped(env) -> None:
    factory, routes_repo, stops_repo, sync_repo = env
    await _seed_route(factory, "12", [("A", 56.50, 84.95), ("B", 56.51, 84.96)])
    fetcher = AsyncMock()
    fetcher.fetch_route_stops.return_value = []
    service = _make_service(routes_repo, stops_repo, sync_repo, fetcher)
    stops = await service.list_for_route("12")
    assert [s.name for s in stops] == ["A", "B"]
    assert await sync_repo.is_fresh("12", 24)


async def test_legacy_route_skips_overpass(env) -> None:
    factory, routes_repo, stops_repo, sync_repo = env
    await _seed_route(factory, "112S", [("A", 56.50, 84.95), ("B", 56.51, 84.96)])
    fetcher = AsyncMock()
    service = _make_service(routes_repo, stops_repo, sync_repo, fetcher)
    stops = await service.list_for_route("112S")
    assert len(stops) == 2
    fetcher.fetch_route_stops.assert_not_called()


async def test_returns_existing_when_threshold_met(env) -> None:
    factory, routes_repo, stops_repo, sync_repo = env
    await _seed_route(
        factory,
        "12",
        [("A", 56.50, 84.95), ("B", 56.51, 84.96), ("C", 56.52, 84.97)],
    )
    fetcher = AsyncMock()
    service = _make_service(routes_repo, stops_repo, sync_repo, fetcher)
    stops = await service.list_for_route("12")
    assert [s.name for s in stops] == ["A", "B", "C"]
    fetcher.fetch_route_stops.assert_not_called()


async def test_distance_and_eta_computed(env) -> None:
    factory, routes_repo, stops_repo, sync_repo = env
    await _seed_route(
        factory,
        "12",
        [
            ("A", 56.4881, 84.9485),
            ("B", 56.4905, 84.9500),
            ("C", 56.4951, 84.9521),
        ],
    )
    fetcher = AsyncMock()
    service = _make_service(routes_repo, stops_repo, sync_repo, fetcher)
    stops = await service.list_for_route("12")

    expected_ab = haversine_m(56.4881, 84.9485, 56.4905, 84.9500)
    expected_bc = haversine_m(56.4905, 84.9500, 56.4951, 84.9521)

    assert stops[0].distance_to_next_m == pytest.approx(expected_ab, rel=1e-6)
    assert stops[1].distance_to_next_m == pytest.approx(expected_bc, rel=1e-6)
    assert stops[2].distance_to_next_m is None

    assert stops[0].estimated_travel_time_s == pytest.approx(
        expected_ab / AVG_BUS_SPEED_MPS, rel=1e-6
    )
    assert stops[2].estimated_travel_time_s is None


async def test_no_overpass_components_returns_db(env) -> None:
    """Construct StopsService without Overpass — must just return DB rows."""
    factory, routes_repo, stops_repo, _sync = env
    await _seed_route(factory, "12", [("A", 56.50, 84.95)])
    service = StopsService(stops_repo, routes_repo)
    stops = await service.list_for_route("12")
    assert [s.name for s in stops] == ["A"]
