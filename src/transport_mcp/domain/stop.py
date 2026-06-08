from pydantic import BaseModel


class Stop(BaseModel):
    id: int
    name: str
    lat: float
    lon: float
    distance_to_next_m: float | None = None
    estimated_travel_time_s: float | None = None
    wheelchair: str | None = None
    shelter: str | None = None
    bench: str | None = None


class StopWithDistance(Stop):
    distance_m: float
