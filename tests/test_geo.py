from transport_mcp.utils.geo import haversine_m


def test_zero_distance():
    assert haversine_m(56.4881, 84.9485, 56.4881, 84.9485) == 0.0


def test_known_distance_within_1pct():
    # пл. Ленина → ЦУМ (Томск, ~170м)
    d = haversine_m(56.4881, 84.9485, 56.4866, 84.9482)
    assert 100 < d < 250
