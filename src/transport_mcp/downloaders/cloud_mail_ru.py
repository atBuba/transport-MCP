"""Downloader for cloud.mail.ru public weblinks.

Strategy: fetch the public HTML page once, extract the per-session
``weblink_get`` host URL from the embedded JS state, then download the file
by appending the weblink path. This avoids the JSON API endpoints which
return 403 to anonymous clients.
"""

import json
import re

import httpx

from transport_mcp.downloaders.base import FileDownloader
from transport_mcp.exceptions import DownloadError

WEBLINK_RE = re.compile(r"cloud\.mail\.ru/public/([^?#]+)")
STATE_RE = re.compile(
    r'"weblink_get"\s*:\s*\{[^}]*?"url"\s*:\s*"([^"]+)"'
)
BROWSER_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "ru-RU,ru;q=0.9,en;q=0.8",
}


class CloudMailRuDownloader(FileDownloader):
    def __init__(self, http: httpx.AsyncClient) -> None:
        self._http = http

    async def download(self, url: str) -> bytes:
        weblink = self._extract_weblink(url)
        page_url = f"https://cloud.mail.ru/public/{weblink}"
        get_base = await self._fetch_get_base(page_url)
        download_url = f"{get_base.rstrip('/')}/{weblink}"
        try:
            response = await self._http.get(
                download_url,
                headers={**BROWSER_HEADERS, "Referer": page_url},
                follow_redirects=True,
            )
            response.raise_for_status()
            return response.content
        except httpx.HTTPError as exc:
            raise DownloadError(
                f"Failed to download {download_url!r}: {exc}"
            ) from exc

    @staticmethod
    def _extract_weblink(url: str) -> str:
        match = WEBLINK_RE.search(url)
        if not match:
            raise DownloadError(f"Not a cloud.mail.ru public URL: {url!r}")
        return match.group(1).strip("/")

    async def _fetch_get_base(self, page_url: str) -> str:
        try:
            response = await self._http.get(
                page_url, headers=BROWSER_HEADERS, follow_redirects=True
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise DownloadError(f"Public page request failed: {exc}") from exc

        match = STATE_RE.search(response.text)
        if not match:
            raise DownloadError(
                "Could not locate weblink_get URL in cloud.mail.ru page state"
            )
        return json.loads(f'"{match.group(1)}"')
