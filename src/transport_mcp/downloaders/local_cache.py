import hashlib
from pathlib import Path

from transport_mcp.downloaders.base import FileDownloader


class LocalCacheDownloader(FileDownloader):
    """Decorator that caches downloads on disk by SHA-256 of the URL.

    Files persist between runs, which keeps the server resilient to flaky
    upstream sources (e.g. cloud.mail.ru) and avoids redundant network calls.
    """

    def __init__(self, inner: FileDownloader, cache_dir: Path) -> None:
        self._inner = inner
        self._cache_dir = cache_dir

    async def download(self, url: str) -> bytes:
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        path = self._cache_path(url)
        if path.exists():
            return path.read_bytes()
        data = await self._inner.download(url)
        path.write_bytes(data)
        return data

    def _cache_path(self, url: str) -> Path:
        digest = hashlib.sha256(url.encode("utf-8")).hexdigest()
        return self._cache_dir / digest
