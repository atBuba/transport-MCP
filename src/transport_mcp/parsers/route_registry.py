"""Bulk registration of OCR-fed schedule sources from the catalog.

The legacy 112С/112Б/112Д routes keep their hand-built DOCX pipeline
(see ``server.build_mcp``); everything else — 38 routes across three
carriers — is wired up from a single catalog so adding a new route is
one record in ``db/seeds/_catalog.py``.

Each source binds:
  * a downloader matching its ``source_kind``
  * an ``OcrTableScheduleParser`` with a carrier-specific
    ``DayBlockSpec`` list and source label.
"""

from __future__ import annotations

import logging
from pathlib import Path

import httpx

from transport_mcp.db.seeds._catalog import CATALOG, OcrRouteCatalogEntry
from transport_mcp.downloaders.cloud_mail_ru import CloudMailRuDownloader
from transport_mcp.downloaders.http_direct import HttpDirectDownloader
from transport_mcp.downloaders.local_cache import LocalCacheDownloader
from transport_mcp.downloaders.tomskavtotrans import TomskavtotransPageDownloader
from transport_mcp.parsers.ocr_table_parser import OcrTableScheduleParser
from transport_mcp.parsers.rasptomsk_specs import DayBlockSpec
from transport_mcp.parsers.registry import ScheduleSource, SourceRegistry
from transport_mcp.services.ocr_service import OcrEngine

logger = logging.getLogger(__name__)


_SOURCE_LABEL: dict[str, str] = {
    "rasptomsk_image": "rasptomsk.ru",
    "tomskavtotrans_page": "tomskavtotrans.ru",
    "pasazhir_image": "пассажир.online",
}


def register_catalog_sources(
    registry: SourceRegistry,
    http: httpx.AsyncClient,
    ocr_engine: OcrEngine,
    cache_dir: Path,
) -> int:
    """Registers every catalog entry. Returns the number of registrations."""
    rasptomsk_dl = LocalCacheDownloader(HttpDirectDownloader(http), cache_dir)
    tomskavtotrans_dl = LocalCacheDownloader(
        TomskavtotransPageDownloader(http), cache_dir
    )
    pasazhir_dl = LocalCacheDownloader(CloudMailRuDownloader(http), cache_dir)

    downloaders = {
        "rasptomsk_image": rasptomsk_dl,
        "tomskavtotrans_page": tomskavtotrans_dl,
        "pasazhir_image": pasazhir_dl,
    }

    count = 0
    for entry in CATALOG:
        downloader = downloaders.get(entry.source_kind)
        if downloader is None:
            logger.warning(
                "Skipping %s: unknown source_kind %s", entry.route_id, entry.source_kind
            )
            continue
        day_blocks = _build_day_blocks(entry)
        parser = OcrTableScheduleParser(
            ocr_engine,
            day_blocks=day_blocks,
            source_label=_SOURCE_LABEL.get(entry.source_kind, entry.source_kind),
        )
        primary_url, *extras = entry.urls
        registry.register(
            ScheduleSource(
                route_id=entry.route_id,
                source_kind=entry.source_kind,
                url=primary_url,
                downloader=downloader,
                parser=parser,
                extra_urls=tuple(extras),
            )
        )
        count += 1
    logger.info("Registered %d catalog OCR sources", count)
    return count


def _build_day_blocks(entry: OcrRouteCatalogEntry) -> list[DayBlockSpec]:
    """Picks a layout spec based on the catalog hint.

    Most carriers publish the same three-block layout (будни / выходные /
    1-2 января) with two terminal columns each. Sources that don't fit —
    e.g. tomskavtotrans pages that bundle multiple schedules — still use
    the same template; mismatches surface as "Дополнительные распознанные
    колонки" in the rendered markdown rather than dropped data.
    """
    forward = entry.terminal_forward
    reverse = entry.terminal_reverse
    return [
        DayBlockSpec(
            title="Будни (понедельник—пятница)",
            forward_terminal=forward,
            reverse_terminal=reverse,
        ),
        DayBlockSpec(
            title="Выходные и праздничные дни",
            forward_terminal=forward,
            reverse_terminal=reverse,
        ),
        DayBlockSpec(
            title="1, 2 января",
            forward_terminal=forward,
            reverse_terminal=reverse,
        ),
    ]
