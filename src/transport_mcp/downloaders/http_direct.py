"""Downloader for direct file URLs (e.g. rasptomsk.ru JPG schedules)."""

import httpx

from transport_mcp.downloaders.base import FileDownloader
from transport_mcp.exceptions import DownloadError

BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}


class HttpDirectDownloader(FileDownloader):
    """Plain GET wrapper for sources that publish files at static URLs.

    Adds browser-like headers because some carriers' CDNs return 403 to
    httpx's default User-Agent.
    """

    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def download(self, url: str) -> bytes:
        try:
            response = await self._http.get(
                url, headers=BROWSER_HEADERS, follow_redirects=True
            )
            response.raise_for_status()
            return response.content
        except httpx.HTTPError as exc:
            raise DownloadError(f"Failed to download {url!r}: {exc}") from exc
