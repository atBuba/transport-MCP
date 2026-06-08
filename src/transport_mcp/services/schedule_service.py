import asyncio
import logging

from transport_mcp.domain import ScheduleDocument
from transport_mcp.exceptions import (
    DownloadError,
    ParseError,
    RouteNotFoundError,
    ScheduleUnavailableError,
)
from transport_mcp.parsers.registry import ScheduleSource, SourceRegistry
from transport_mcp.repositories.cache_repo import CacheMetaRepository
from transport_mcp.repositories.routes_repo import RoutesRepository
from transport_mcp.repositories.schedule_docs_repo import ScheduleDocumentsRepository
from transport_mcp.utils.image_join import vstack_images

logger = logging.getLogger(__name__)


class ScheduleService:
    """Returns the markdown schedule for a route, refreshing on TTL miss."""

    def __init__(
        self,
        docs_repo: ScheduleDocumentsRepository,
        cache_repo: CacheMetaRepository,
        routes_repo: RoutesRepository,
        source_registry: SourceRegistry,
        ttl_hours: int,
    ) -> None:
        self._docs_repo = docs_repo
        self._cache_repo = cache_repo
        self._routes_repo = routes_repo
        self._source_registry = source_registry
        self._ttl_hours = ttl_hours
        self._locks: dict[str, asyncio.Lock] = {}

    async def get_or_refresh(self, route_id: str) -> ScheduleDocument:
        if await self._routes_repo.get(route_id) is None:
            raise RouteNotFoundError(f"Route {route_id!r} not found")
        if await self._cache_repo.is_fresh(route_id, self._ttl_hours):
            cached = await self._docs_repo.get(route_id)
            if cached is not None:
                return cached
        async with self._lock_for(route_id):
            if await self._cache_repo.is_fresh(route_id, self._ttl_hours):
                cached = await self._docs_repo.get(route_id)
                if cached is not None:
                    return cached
            return await self._refresh(route_id)

    async def _refresh(self, route_id: str) -> ScheduleDocument:
        sources = self._source_registry.for_route(route_id)
        if not sources:
            raise ScheduleUnavailableError(
                f"No schedule sources registered for route {route_id!r}"
            )
        markdown_parts: list[str] = []
        errors: list[str] = []
        for src in sources:
            try:
                content = await self._download_source(src)
                logger.info(
                    "Downloaded %s/%s (%d bytes)",
                    route_id, src.source_kind, len(content),
                )
                markdown = await src.parser.parse(content, route_id)
                logger.info(
                    "Parser %s produced %d chars of markdown for %s",
                    src.source_kind, len(markdown), route_id,
                )
                markdown_parts.append(markdown)
            except (DownloadError, ParseError) as exc:
                logger.warning(
                    "Source %s/%s failed: %s", route_id, src.source_kind, exc
                )
                errors.append(f"{src.source_kind}: {exc}")
        if not markdown_parts:
            await self._cache_repo.mark_failed(route_id, "; ".join(errors))
            existing = await self._docs_repo.get(route_id)
            if existing is not None:
                logger.info("Returning stale cached schedule for %s", route_id)
                return existing
            raise ScheduleUnavailableError(
                f"All schedule sources failed for {route_id!r}: {'; '.join(errors)}"
            )
        merged = "\n\n---\n\n".join(markdown_parts)
        document = await self._docs_repo.set(route_id, merged)
        await self._cache_repo.mark_ok(route_id)
        return document

    async def _download_source(self, src: ScheduleSource) -> bytes:
        """Returns the bytes to pass into the parser.

        For single-URL sources this is just ``downloader.download(url)``.
        For multi-file sources (``extra_urls`` set) we download every
        document and vertically stack them into one PNG so the OCR
        parser sees a single tall image.
        """
        if not src.extra_urls:
            return await src.downloader.download(src.url)
        urls = [src.url, *src.extra_urls]
        parts = [await src.downloader.download(url) for url in urls]
        return vstack_images(parts)

    def _lock_for(self, route_id: str) -> asyncio.Lock:
        lock = self._locks.get(route_id)
        if lock is None:
            lock = asyncio.Lock()
            self._locks[route_id] = lock
        return lock
