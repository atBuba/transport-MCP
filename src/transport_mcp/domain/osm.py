"""Dataclasses describing stops fetched from the Overpass API.

Kept separate from Pydantic Stop models so repositories and services can
share them without pulling in the persistence layer or the wire format.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class FetchedStop:
    name: str
    lat: float
    lon: float
    wheelchair: str | None = None
    shelter: str | None = None
    bench: str | None = None


@dataclass(frozen=True)
class FetchedRoute:
    direction: int
    stops: tuple[FetchedStop, ...]
