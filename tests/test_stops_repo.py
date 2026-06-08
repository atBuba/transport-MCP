import pytest
from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.repositories.stops_repo import StopsRepository
from transport_mcp.config import get_settings
from transport_mcp.utils.geo import haversine_m

@pytest.mark.asyncio
async def test_find_within_radius_longitude_correction():
    settings = get_settings()
    factory = ConnectionFactory(settings.db_path)
    repo = StopsRepository(factory)
    
    # "Лагерный сад" from seed: 56.4577, 84.9599
    # Coordinates 400m away in longitude at 56.4577N
    lat, lon = 56.4577, 84.9659
    radius = 500
    
    # Verify distance is within radius
    dist = haversine_m(56.4577, 84.9599, lat, lon)
    assert dist <= radius
    
    stops = await repo.find_within_radius(lat, lon, radius)
    
    # Before the fix, this would be 0 because 84.9599 was outside the 
    # overly narrow bounding box.
    assert len(stops) >= 1
    assert any(s.name == "Лагерный сад" for s in stops)
