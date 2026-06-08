"""Manual OCR verification: pull the live carrier source for a list of
routes through the real pipeline and save the resulting markdown to disk
for visual comparison with the original images.

Usage:
    python scripts/manual_ocr_check.py

Edit ``ROUTES_TO_CHECK`` to control which routes are exercised. Each
markdown lands in ``data/ocr_manual_check/route_<id>.md``.
"""

import asyncio
import sys
from pathlib import Path

import httpx

# PowerShell на Windows по умолчанию использует cp1251, который не понимает
# «—», «≈» и прочие юникод-символы в логе. Принудительно переключаем
# stdout/stderr на UTF-8 — на отладочные принты этого скрипта.
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from transport_mcp.config import get_settings
from transport_mcp.db.seeds._catalog import CATALOG, OcrRouteCatalogEntry
from transport_mcp.downloaders.cloud_mail_ru import CloudMailRuDownloader
from transport_mcp.downloaders.http_direct import HttpDirectDownloader
from transport_mcp.downloaders.local_cache import LocalCacheDownloader
from transport_mcp.downloaders.tomskavtotrans import (
    TomskavtotransPageDownloader,
)
from transport_mcp.parsers.ocr_table_parser import OcrTableScheduleParser
from transport_mcp.parsers.rasptomsk_ocr_parser import RasptomskScheduleParser
from transport_mcp.parsers.rasptomsk_specs import (
    DAY_BLOCKS_26,
    DAY_BLOCKS_29,
    DayBlockSpec,
)
from transport_mcp.parsers.route_registry import _build_day_blocks
from transport_mcp.services.ocr_service import RapidOcrEngine
from transport_mcp.utils.image_join import vstack_images

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures"
OUTPUT = ROOT / "data" / "ocr_manual_check"

# A representative slice — one or two routes from every source so the
# spot-check is meaningful but bounded. Edit freely.
ROUTES_TO_CHECK: tuple[str, ...] = (
    # все 17 маршрутов tomskavtotrans для диагностики качества парсинга
    "118", "119", "120", "130", "131", "141", "149", "150",
    "151", "156", "165", "308", "313", "442", "443", "503", "505", "510",
)


async def _run_legacy_fixture(
    ocr_engine: RapidOcrEngine, route_id: str
) -> str:
    if route_id == "26":
        parser = RasptomskScheduleParser(ocr_engine, day_blocks=DAY_BLOCKS_26)
        return await parser.parse((FIXTURES / "route_26.jpg").read_bytes(), "26")
    if route_id == "29":
        parser = RasptomskScheduleParser(ocr_engine, day_blocks=DAY_BLOCKS_29)
        return await parser.parse((FIXTURES / "route_29.jpg").read_bytes(), "29")
    raise ValueError(f"Unknown legacy route: {route_id}")


async def _run_catalog_route(
    ocr_engine: RapidOcrEngine,
    entry: OcrRouteCatalogEntry,
    http: httpx.AsyncClient,
    cache_dir: Path,
) -> str:
    if entry.source_kind == "rasptomsk_image":
        downloader = LocalCacheDownloader(HttpDirectDownloader(http), cache_dir)
    elif entry.source_kind == "tomskavtotrans_page":
        downloader = LocalCacheDownloader(TomskavtotransPageDownloader(http), cache_dir)
    elif entry.source_kind == "pasazhir_image":
        downloader = LocalCacheDownloader(CloudMailRuDownloader(http), cache_dir)
    else:
        raise ValueError(f"Unknown source_kind: {entry.source_kind}")

    primary, *extras = entry.urls
    primary_bytes = await downloader.download(primary)
    if extras:
        extra_bytes = [await downloader.download(u) for u in extras]
        content = vstack_images([primary_bytes, *extra_bytes])
    else:
        content = primary_bytes

    parser = OcrTableScheduleParser(
        ocr_engine,
        day_blocks=_build_day_blocks(entry),
        source_label=entry.source_kind,
    )
    return await parser.parse(content, entry.route_id)


async def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    settings = get_settings()
    engine = RapidOcrEngine()
    catalog_by_id: dict[str, OcrRouteCatalogEntry] = {e.route_id: e for e in CATALOG}

    async with httpx.AsyncClient(timeout=30.0) as http:
        for route_id in ROUTES_TO_CHECK:
            print(f"--- Route {route_id} ---")
            try:
                if route_id in ("26", "29"):
                    markdown = await _run_legacy_fixture(engine, route_id)
                elif route_id in catalog_by_id:
                    markdown = await _run_catalog_route(
                        engine, catalog_by_id[route_id], http, settings.cache_dir
                    )
                else:
                    print(f"  unknown route_id: {route_id}")
                    continue
            except Exception as exc:
                print(f"  FAILED: {exc}")
                continue
            out_file = OUTPUT / f"route_{route_id}.md"
            out_file.write_text(markdown, encoding="utf-8")
            preview_lines = [ln for ln in markdown.splitlines() if ln.startswith("##")]
            print(f"  saved {out_file.relative_to(ROOT)} ({len(markdown)} chars)")
            for ln in preview_lines[:6]:
                print(f"    {ln}")


if __name__ == "__main__":
    asyncio.run(main())
