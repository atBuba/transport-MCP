"""Unit tests for ``OverpassRouteFetcher`` via the ``pytest-httpx`` mock."""

import json
from pathlib import Path

import httpx
import pytest
from pytest_httpx import HTTPXMock

from transport_mcp.exceptions import OverpassError
from transport_mcp.services.overpass_client import OverpassRouteFetcher

FIXTURES = Path(__file__).parent / "fixtures"
URL = "https://overpass-api.de/api/interpreter"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / name).read_text(encoding="utf-8"))


@pytest.fixture
def fetcher():
    async def _factory():
        client = httpx.AsyncClient()
        return client, OverpassRouteFetcher(client, overpass_url=URL, max_retries=2)

    return _factory


async def test_fetch_route_stops_parses_two_directions(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url=URL, json=_load_fixture("overpass_route_12.json"))
    async with httpx.AsyncClient() as client:
        fetcher = OverpassRouteFetcher(client, overpass_url=URL, max_retries=0)
        relations = await fetcher.fetch_route_stops("12")

    assert len(relations) == 2

    forward, reverse = relations
    assert forward.direction == 0
    assert reverse.direction == 1

    names_forward = [s.name for s in forward.stops]
    assert names_forward == [
        "Лагерный сад",
        "пл. Ленина",
        "ЦУМ",
        "Дзержинская",
        "Мостовая",
    ]
    assert names_forward[::-1] == [s.name for s in reverse.stops]

    lagerny = forward.stops[0]
    assert lagerny.wheelchair == "yes"
    assert lagerny.shelter == "yes"
    assert lagerny.bench == "yes"


async def test_fetch_route_stops_empty_returns_empty_list(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url=URL, json=_load_fixture("overpass_empty.json"))
    async with httpx.AsyncClient() as client:
        fetcher = OverpassRouteFetcher(client, overpass_url=URL, max_retries=0)
        assert await fetcher.fetch_route_stops("999") == []


async def test_fetch_route_stops_retries_on_timeout(httpx_mock: HTTPXMock):
    httpx_mock.add_exception(httpx.ReadTimeout("boom"))
    httpx_mock.add_response(url=URL, json=_load_fixture("overpass_route_12.json"))
    async with httpx.AsyncClient() as client:
        fetcher = OverpassRouteFetcher(client, overpass_url=URL, max_retries=2)
        relations = await fetcher.fetch_route_stops("12")
    assert relations
    assert len(httpx_mock.get_requests()) == 2


async def test_fetch_route_stops_raises_after_max_retries(httpx_mock: HTTPXMock):
    for _ in range(3):
        httpx_mock.add_exception(httpx.ReadTimeout("boom"))
    async with httpx.AsyncClient() as client:
        fetcher = OverpassRouteFetcher(client, overpass_url=URL, max_retries=2)
        with pytest.raises(OverpassError):
            await fetcher.fetch_route_stops("12")


async def test_query_includes_ref_and_area(httpx_mock: HTTPXMock):
    httpx_mock.add_response(url=URL, json=_load_fixture("overpass_route_12.json"))
    async with httpx.AsyncClient() as client:
        fetcher = OverpassRouteFetcher(
            client,
            overpass_url=URL,
            area_name="Томская область",
            admin_level="4",
            max_retries=0,
        )
        await fetcher.fetch_route_stops("12")

    request = httpx_mock.get_requests()[0]
    body = request.read().decode()
    assert "ref" in body
    assert "12" in body
    # area gets URL-encoded by httpx in form bodies — accept either form:
    assert "Томская область" in body or "%D0%A2%D0%BE%D0%BC%D1%81%D0%BA" in body
    assert "admin_level" in body


async def test_rejects_non_numeric_ref():
    async with httpx.AsyncClient() as client:
        fetcher = OverpassRouteFetcher(client, overpass_url=URL, max_retries=0)
        with pytest.raises(OverpassError):
            await fetcher.fetch_route_stops("12; DROP TABLE stops;")
