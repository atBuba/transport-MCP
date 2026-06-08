from pydantic import BaseModel


class RouteSummary(BaseModel):
    id: str
    short_name: str
    long_name: str
    carrier: str


class Route(RouteSummary):
    source_url: str | None = None
    is_active: bool = True
