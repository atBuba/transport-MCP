from abc import ABC, abstractmethod


class FileDownloader(ABC):
    @abstractmethod
    async def download(self, url: str) -> bytes:
        """Download the contents at `url` and return raw bytes."""
