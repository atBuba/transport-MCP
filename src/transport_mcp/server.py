from contextlib import asynccontextmanager

import httpx
from fastmcp import FastMCP

from transport_mcp.config import Settings, get_settings
from transport_mcp.db.connection import ConnectionFactory
from transport_mcp.db.migrations import apply_schema
from transport_mcp.downloaders.cloud_mail_ru import CloudMailRuDownloader
from transport_mcp.downloaders.http_direct import HttpDirectDownloader
from transport_mcp.downloaders.local_cache import LocalCacheDownloader
from transport_mcp.logging_setup import configure_logging
from transport_mcp.parsers.etv_docx_parser import EtvDocxScheduleParser
from transport_mcp.parsers.rasptomsk_ocr_parser import RasptomskScheduleParser
from transport_mcp.parsers.rasptomsk_specs import DAY_BLOCKS_26, DAY_BLOCKS_29
from transport_mcp.parsers.registry import ScheduleSource, SourceRegistry
from transport_mcp.parsers.route_registry import register_catalog_sources
from transport_mcp.prompts import find_route
from transport_mcp.repositories.cache_repo import CacheMetaRepository
from transport_mcp.repositories.overpass_sync_repo import OverpassSyncRepository
from transport_mcp.repositories.routes_repo import RoutesRepository
from transport_mcp.repositories.schedule_docs_repo import ScheduleDocumentsRepository
from transport_mcp.repositories.stops_repo import StopsRepository
from transport_mcp.resources import routes_resource
from transport_mcp.services.geocoding_service import GeocodingService
from transport_mcp.services.ocr_service import RapidOcrEngine
from transport_mcp.services.overpass_client import OverpassRouteFetcher
from transport_mcp.services.routes_service import RoutesService
from transport_mcp.services.schedule_service import ScheduleService
from transport_mcp.services.stops_service import StopsService
from transport_mcp.tools import find_nearby_stops, get_routes_schedules, get_stops


def _build_source_registry(
    settings: Settings, http: httpx.AsyncClient
) -> SourceRegistry:
    """Registers schedule sources for every supported route.

    Three families of sources are wired up:
    - пассажир.online (112С/112Б/112Д): DOCX on cloud.mail.ru.
    - rasptomsk.ru (26/29): JPG screenshots, parsed via PaddleOCR.
    """
    registry = SourceRegistry()
    cached_downloader = LocalCacheDownloader(
        CloudMailRuDownloader(http), settings.cache_dir
    )
    rasptomsk_downloader = LocalCacheDownloader(
        HttpDirectDownloader(http), settings.cache_dir
    )
    ocr_engine = RapidOcrEngine()

    registry.register(
        ScheduleSource(
            route_id="112S",
            source_kind="etv_docx",
            url="https://cloud.mail.ru/public/YJGH/vLzFF48pJ",
            downloader=cached_downloader,
            parser=EtvDocxScheduleParser(
                day_labels=[
                    "Будни (понедельник—пятница), дневные рейсы",
                    "Будни (понедельник—пятница), вечерние рейсы",
                    "Суббота",
                    "Воскресенье",
                ],
                trip_marker_footnote=(
                    "> Звёздочка «*» после номера рейса означает, что рейс "
                    "выполняется через микрорайон Левобережный Лайф."
                ),
            ),
        )
    )

    registry.register(
        ScheduleSource(
            route_id="112B",
            source_kind="etv_docx",
            url="https://cloud.mail.ru/public/kn16/jzwiKxhG5",
            downloader=cached_downloader,
            parser=EtvDocxScheduleParser(
                day_labels=[
                    "Будни (понедельник—пятница)",
                    "Суббота",
                    "Воскресенье",
                ],
            ),
        )
    )

    registry.register(
        ScheduleSource(
            route_id="112D",
            source_kind="etv_docx",
            url="https://cloud.mail.ru/public/GeSJ/NJPdq89yD",
            downloader=cached_downloader,
            parser=EtvDocxScheduleParser(
                day_labels=[
                    "Будни (понедельник—пятница), ранние рейсы",
                    "Будни (понедельник—пятница), поздние рейсы",
                    "Выходные (суббота, воскресенье) и праздники, ранние рейсы",
                    "Выходные (суббота, воскресенье) и праздники, поздние рейсы",
                ],
                trip_marker_footnote=(
                    "> Звёздочка «*» после номера рейса означает, что рейс "
                    "выполняется через п. Тимирязевское."
                ),
            ),
        )
    )

    registry.register(
        ScheduleSource(
            route_id="26",
            source_kind="rasptomsk_jpg",
            url="https://rasptomsk.ru/upload/files/26-dop-02-2026.jpg",
            downloader=rasptomsk_downloader,
            parser=RasptomskScheduleParser(ocr_engine, day_blocks=DAY_BLOCKS_26),
        )
    )

    registry.register(
        ScheduleSource(
            route_id="29",
            source_kind="rasptomsk_jpg",
            url="https://rasptomsk.ru/upload/files/29-full-DS1-01-2025.jpg",
            downloader=rasptomsk_downloader,
            parser=RasptomskScheduleParser(ocr_engine, day_blocks=DAY_BLOCKS_29),
        )
    )

    register_catalog_sources(registry, http, ocr_engine, settings.cache_dir)

    return registry


def build_mcp(settings: Settings) -> FastMCP:
    http_client = httpx.AsyncClient(timeout=30.0)
    factory = ConnectionFactory(settings.db_path)

    @asynccontextmanager
    async def lifespan(_app: FastMCP):
        await apply_schema(factory)
        try:
            yield
        finally:
            await http_client.aclose()

    mcp = FastMCP(
        name="tomsk-transport",
        instructions=(
            "MCP server providing Tomsk public transport schedules. "
            "Use get_stops to list stops on a route, get_routes_schedules to "
            "get departure times, find_nearby_stops to locate stops near an "
            "address, and read transport://routes for the list of available routes."
        ),
        lifespan=lifespan,
    )

    routes_repo = RoutesRepository(factory)
    stops_repo = StopsRepository(factory)
    docs_repo = ScheduleDocumentsRepository(factory)
    cache_repo = CacheMetaRepository(factory)
    overpass_sync_repo = OverpassSyncRepository(factory)
    source_registry = _build_source_registry(settings, http_client)

    overpass_fetcher = (
        OverpassRouteFetcher(
            http_client,
            overpass_url=settings.overpass_url,
            area_name=settings.overpass_area_name,
            admin_level=settings.overpass_admin_level,
            request_timeout_s=settings.overpass_timeout_s,
        )
        if settings.overpass_enabled
        else None
    )

    routes_service = RoutesService(routes_repo)
    stops_service = StopsService(
        stops_repo,
        routes_repo,
        overpass_fetcher=overpass_fetcher,
        overpass_sync_repo=overpass_sync_repo,
        sync_ttl_hours=settings.overpass_sync_ttl_hours,
        min_stops_threshold=settings.overpass_min_stops_threshold,
    )
    geocoding_service = GeocodingService(http_client, settings.yandex_geocoder_api_key)
    schedule_service = ScheduleService(
        docs_repo,
        cache_repo,
        routes_repo,
        source_registry,
        ttl_hours=settings.schedule_cache_ttl_hours,
    )

    get_stops.register(mcp, stops_service)
    find_nearby_stops.register(mcp, stops_service, geocoding_service)
    get_routes_schedules.register(mcp, schedule_service)
    routes_resource.register(mcp, routes_service)
    find_route.register(mcp)

    return mcp


def run() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    mcp = build_mcp(settings)
    mcp.run(transport="http", host=settings.host, port=settings.port)


if __name__ == "__main__":
    run()
