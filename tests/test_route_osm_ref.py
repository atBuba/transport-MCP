import pytest

from transport_mcp.domain import Route
from transport_mcp.services.route_osm_ref import osm_ref_for_route


def _route(route_id: str, short_name: str) -> Route:
    return Route(
        id=route_id,
        short_name=short_name,
        long_name=f"Route {route_id}",
        carrier="Test",
    )


@pytest.mark.parametrize(
    ("route_id", "short_name", "expected"),
    [
        ("112S", "112С", None),
        ("112B", "112Б", None),
        ("112D", "112Д", None),
        ("26", "26", None),
        ("29", "29", None),
        ("12", "12", "12"),
        ("4", "4", "4"),
        ("442", "442", "442"),
        ("503", "503", "503"),
    ],
)
def test_osm_ref(route_id: str, short_name: str, expected: str | None) -> None:
    assert osm_ref_for_route(_route(route_id, short_name)) == expected


def test_osm_ref_strips_cyrillic_suffix() -> None:
    # If a non-legacy short_name happens to carry a letter suffix, just take digits.
    assert osm_ref_for_route(_route("99A", "99A")) == "99"
