"""Registry mapping (route_id, source_kind) to a (downloader, parser, url).

Adding support for a new route or carrier means registering its sources
here, without changing services or tools.
"""

from dataclasses import dataclass

from transport_mcp.downloaders.base import FileDownloader
from transport_mcp.parsers.base import ScheduleParser


@dataclass(frozen=True)
class ScheduleSource:
    """A single carrier source for a route.

    ``url`` is the primary document URL. ``extra_urls`` lists additional
    document URLs whose contents must be combined with the primary one
    before parsing — used by carriers (e.g. пассажир.online) that split
    a route's schedule across separate per-day-type files. The schedule
    service downloads everything via the same ``downloader``, joins the
    bytes into a single image with ``vstack_images``, and hands the
    result to ``parser``.
    """

    route_id: str
    source_kind: str
    url: str
    downloader: FileDownloader
    parser: ScheduleParser
    extra_urls: tuple[str, ...] = ()


class SourceRegistry:
    def __init__(self) -> None:
        self._sources: dict[str, list[ScheduleSource]] = {}

    def register(self, source: ScheduleSource) -> None:
        self._sources.setdefault(source.route_id, []).append(source)

    def for_route(self, route_id: str) -> list[ScheduleSource]:
        return list(self._sources.get(route_id, []))

    def known_routes(self) -> list[str]:
        return sorted(self._sources.keys())
