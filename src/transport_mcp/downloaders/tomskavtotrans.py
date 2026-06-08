"""Downloader for tomskavtotrans.ru WordPress route pages.

ТомскАвтоТранс publishes each route's timetable as a small set of `<img>`
tags scattered on a WordPress page (e.g. /томск-аэропорт/). There is no
plaintext schedule on the page; the value lives inside the JPG/PNG
pixels. We turn one page URL into one tall image:

  1. GET the page HTML with a browser-like UA.
  2. Parse <img src="..."> elements.
  3. Keep only the schedule images:
       - {route}_{YYYYMMDD}_{NN}.jpg
       - Screenshot_*.png
     Drop layout assets (logos, menu items) and route maps
     ({route}-к.png, {route}-{stop}.jpg).
  4. Sort by date encoded in the file name so the freshest dataset wins.
  5. Download the chosen images in parallel and glue them vertically
     with ``vstack_images`` → one PNG that downstream OCR digests.

The downloader exposes the standard ``FileDownloader.download(url)``
contract: ``url`` is the page URL (Cyrillic-encoded percent-encoding is
handled by ``httpx.URL``).
"""

import asyncio
import logging
import re
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from transport_mcp.downloaders.base import FileDownloader
from transport_mcp.exceptions import DownloadError
from transport_mcp.utils.image_join import vstack_images

logger = logging.getLogger(__name__)

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}

# Carrier file-naming conventions on tomskavtotrans.ru — wide variety:
#   <route>_<YYYYMMDD>_<NN>.jpg  — newer schedule parts (preferred when present)
#   Screenshot_<N>-<M>(-1024xHHH-1)?.png — re-renders of the same data
#   <route>-зима-N.png / <route>-летний-N.png — seasonal schedules
#   <route>-N.jpg / <route>-N.png — numbered parts (also schedules)
#
# We accept any image under /wp-content/uploads/ and reject only obvious
# non-schedule files: route maps (-к / -карта) and the site logo. Photos of
# the bus that happen to live in the same uploads folder pass through the
# filter — OCR on them simply yields no time tokens, so the parser drops
# them silently rather than introducing made-up entries.
_ROUTE_DATED_RE = re.compile(r"/(\d+)_(\d{8})_(\d+)\.(?:jpg|jpeg|png)$", re.IGNORECASE)
_SCREENSHOT_RE = re.compile(r"/Screenshot_[^/]+\.(?:jpg|jpeg|png)$", re.IGNORECASE)
_MAP_SUFFIX_RE = re.compile(
    r"-(к|карта|карта-маршрута)\.(?:jpg|jpeg|png|svg)$", re.IGNORECASE
)
_LOGO_RE = re.compile(r"/logo[^/]*\.(?:png|svg|jpg|jpeg)$", re.IGNORECASE)
MAX_IMAGES = 6  # cap stitched output — see _select_image_urls docstring


class TomskavtotransPageDownloader(FileDownloader):
    """Downloads a tomskavtotrans.ru route page and joins its images."""

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def download(self, url: str) -> bytes:
        page_url = httpx.URL(url)
        try:
            response = await self._http.get(
                page_url, headers=BROWSER_HEADERS, follow_redirects=True
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise DownloadError(f"Failed to load page {url!r}: {exc}") from exc

        image_urls = self._select_image_urls(response.text, str(response.url))
        if not image_urls:
            raise DownloadError(
                f"No schedule images found on {url!r} — "
                "all <img> filtered out as logos/maps."
            )

        logger.info(
            "TomskavtotransPageDownloader: %d schedule images selected from %s",
            len(image_urls), url,
        )

        image_bytes_list = await asyncio.gather(
            *(self._download_image(image_url) for image_url in image_urls)
        )
        return vstack_images(list(image_bytes_list))

    @staticmethod
    def _select_image_urls(html: str, base_url: str) -> list[str]:
        """Returns schedule image URLs in priority order.

        Strategy:
          1. Collect both dated parts (`{route}_{YYYYMMDD}_{NN}.jpg`) and
             legacy named files (`{route}-1.jpg`, `{route}-зима-N.png`).
          2. Sort dated parts newest-first, then append legacy files.
             For some routes (118, 151, 313, 442/443, 503, 505) the
             dated images are photos of the bus while the legacy files
             carry the timetable; for the rest the dated images are the
             current schedule. Putting both into the OCR stack — with
             dated first — covers both cases without per-route tuning.
          3. Cap the result at ``MAX_IMAGES`` so a route with a dozen
             photos doesn't produce a 15-MB stitched PNG that drowns the
             OCR signal in noise.

        Maps (-к.png / -карта.png) and the site logo are still rejected.
        """
        soup = BeautifulSoup(html, "html.parser")
        dated: list[tuple[int, str]] = []
        legacy: list[str] = []
        seen: set[str] = set()
        for img in soup.find_all("img"):
            src = img.get("src")
            if not src:
                continue
            absolute = urljoin(base_url, src)
            if absolute in seen:
                continue
            if not _is_uploads_path(absolute):
                continue
            if _MAP_SUFFIX_RE.search(absolute) or _LOGO_RE.search(absolute):
                continue
            seen.add(absolute)
            dated_match = _ROUTE_DATED_RE.search(absolute)
            if dated_match:
                dated.append(
                    (int(dated_match.group(2)) * 100 + int(dated_match.group(3)), absolute)
                )
            else:
                legacy.append(absolute)

        dated.sort(key=lambda item: item[0], reverse=True)
        merged = [url for _date, url in dated] + legacy
        return merged[:MAX_IMAGES]

    async def _download_image(self, image_url: str) -> bytes:
        try:
            response = await self._http.get(
                image_url, headers=BROWSER_HEADERS, follow_redirects=True
            )
            response.raise_for_status()
            return response.content
        except httpx.HTTPError as exc:
            raise DownloadError(f"Image download failed {image_url!r}: {exc}") from exc


def _is_uploads_path(url: str) -> bool:
    parsed = urlparse(url)
    return "/wp-content/uploads/" in parsed.path


def _sort_key_for(url: str) -> int:
    """Returns a sortable integer: higher means «likely freshest schedule».

    ``{route}_{YYYYMMDD}_{NN}`` files encode the publication date and the
    part number, so they sort newest-first. Everything else (legacy
    `{route}-N.jpg`, seasonal `{route}-зима-N.png`, screenshots, photos)
    falls back to a low-rank bucket so it still appears in the stack but
    after any dated schedule parts.
    """
    dated = _ROUTE_DATED_RE.search(url)
    if dated:
        return int(dated.group(2)) * 100 + int(dated.group(3))
    if _SCREENSHOT_RE.search(url):
        return 19700101
    return 0
