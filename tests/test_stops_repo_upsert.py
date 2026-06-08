from pathlib import Path

import pytest

from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.db.migrations import apply_schema
from transport_mcp.domain import FetchedStop
from transport_mcp.repositories.stops_repo import StopsRepository


@pytest.fixture
async def repo(tmp_path: Path) -> StopsRepository:
    factory = ConnectionFactory(tmp_path / "transport.db")
    await apply_schema(factory)
    async with factory.connect() as conn:
        await conn.execute(
            "INSERT INTO routes (id, short_name, long_name, carrier) VALUES (?, ?, ?, ?)",
            ("12", "12", "Route 12", "Test"),
        )
        await conn.commit()
    return StopsRepository(factory)


async def test_upsert_persists_osm_tags(repo: StopsRepository) -> None:
    stops = [
        FetchedStop(name="A", lat=56.50, lon=84.95, wheelchair="yes", shelter="yes", bench="no"),
        FetchedStop(name="B", lat=56.51, lon=84.96),
    ]
    count = await repo.upsert_route_stops("12", 0, stops)
    assert count == 2

    listed = await repo.list_by_route("12")
    assert [s.name for s in listed] == ["A", "B"]
    assert listed[0].wheelchair == "yes"
    assert listed[0].shelter == "yes"
    assert listed[0].bench == "no"
    assert listed[1].wheelchair is None


async def test_upsert_replaces_previous_links(repo: StopsRepository) -> None:
    await repo.upsert_route_stops(
        "12", 0, [FetchedStop(name="A", lat=56.50, lon=84.95)]
    )
    await repo.upsert_route_stops(
        "12",
        0,
        [
            FetchedStop(name="X", lat=56.60, lon=84.90),
            FetchedStop(name="Y", lat=56.61, lon=84.91),
        ],
    )
    listed = await repo.list_by_route("12")
    assert [s.name for s in listed] == ["X", "Y"]


async def test_count_for_route(repo: StopsRepository) -> None:
    assert await repo.count_for_route("12") == 0
    await repo.upsert_route_stops(
        "12",
        0,
        [FetchedStop(name="A", lat=56.50, lon=84.95), FetchedStop(name="B", lat=56.51, lon=84.96)],
    )
    assert await repo.count_for_route("12") == 2
