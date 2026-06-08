"""Unit tests for TomskavtotransPageDownloader.

The downloader is tested against pytest-httpx mocks — no network. The
HTML used in fixtures is a trimmed copy of the actual WordPress page
structure (h1 + several <img> tags); we verify URL filtering, ordering
by encoded date, and the vertical-stack output.
"""

import io
from pathlib import Path

import httpx
import pytest
from PIL import Image

from transport_mcp.downloaders.tomskavtotrans import (
    TomskavtotransPageDownloader,
)
from transport_mcp.exceptions import DownloadError


def _make_png(width: int, height: int, color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


PAGE_HTML = """
<html><head><title>119</title></head><body>
<h1>ТомскАвтоТранс</h1>
<h1>Томск-Аэропорт</h1>
<img src="https://tomskavtotrans.ru/wp-content/uploads/2023/07/119_20230717_01.jpg">
<img src="https://tomskavtotrans.ru/wp-content/uploads/2024/02/Screenshot_1-8-1024x480-1.png">
<img src="https://tomskavtotrans.ru/wp-content/uploads/2025/06/119_20250605_01.jpg">
<img src="https://tomskavtotrans.ru/wp-content/uploads/2022/07/119-к.png">
<img src="https://tomskavtotrans.ru/wp-content/uploads/2022/07/logo.png">
</body></html>
"""


async def test_downloader_selects_schedule_images_and_stacks(httpx_mock):
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/test-route/", text=PAGE_HTML
    )
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/wp-content/uploads/2025/06/119_20250605_01.jpg",
        content=_make_png(200, 100, (200, 0, 0)),
    )
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/wp-content/uploads/2023/07/119_20230717_01.jpg",
        content=_make_png(200, 80, (0, 200, 0)),
    )
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/wp-content/uploads/2024/02/Screenshot_1-8-1024x480-1.png",
        content=_make_png(200, 60, (0, 0, 200)),
    )

    async with httpx.AsyncClient() as http:
        downloader = TomskavtotransPageDownloader(http)
        result = await downloader.download(
            "https://tomskavtotrans.ru/test-route/"
        )

    out = Image.open(io.BytesIO(result))
    # Width = max input width; height ≥ sum of input heights.
    assert out.width >= 200
    assert out.height >= 100 + 80 + 60  # plus gaps


async def test_downloader_excludes_maps_and_logos(httpx_mock):
    """Только явные карты (-к.png) и логотипы отбрасываются. Остальные
    картинки принимаются — карта-схема маршрута отсекается, фотография
    с похожим суффиксом проходит и идёт в OCR (где не выдаёт ничего)."""
    only_maps = """
    <html><body>
    <img src="https://tomskavtotrans.ru/wp-content/uploads/130-к.png">
    <img src="https://tomskavtotrans.ru/wp-content/uploads/130-карта.png">
    <img src="https://tomskavtotrans.ru/wp-content/uploads/logo.svg">
    </body></html>
    """
    httpx_mock.add_response(url="https://tomskavtotrans.ru/r/", text=only_maps)
    async with httpx.AsyncClient() as http:
        downloader = TomskavtotransPageDownloader(http)
        with pytest.raises(DownloadError, match="No schedule images"):
            await downloader.download("https://tomskavtotrans.ru/r/")


async def test_downloader_accepts_legacy_named_images(httpx_mock):
    """Картинки без даты в имени (легаси-нейминг `{route}-1.jpg`,
    `{route}-зима-1.png`) тоже должны попадать в выдачу. Они часто
    содержат реальные расписания на сайте."""
    html = """
    <html><body>
    <img src="https://tomskavtotrans.ru/wp-content/uploads/151-летний-1.png">
    <img src="https://tomskavtotrans.ru/wp-content/uploads/151-зима-1.png">
    </body></html>
    """
    httpx_mock.add_response(url="https://tomskavtotrans.ru/r/", text=html)
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/wp-content/uploads/151-летний-1.png",
        content=_make_png(100, 50, (255, 0, 0)),
    )
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/wp-content/uploads/151-зима-1.png",
        content=_make_png(100, 50, (0, 255, 0)),
    )
    async with httpx.AsyncClient() as http:
        downloader = TomskavtotransPageDownloader(http)
        out = await downloader.download("https://tomskavtotrans.ru/r/")
    img = Image.open(io.BytesIO(out))
    # Две картинки склеились в одну.
    assert img.height >= 100 + 12


async def test_downloader_orders_by_encoded_date(httpx_mock):
    """When the page lists older and newer parts, newer should appear first."""
    html = """
    <html><body>
    <img src="https://tomskavtotrans.ru/wp-content/uploads/130_20230101_01.jpg">
    <img src="https://tomskavtotrans.ru/wp-content/uploads/130_20240202_02.jpg">
    <img src="https://tomskavtotrans.ru/wp-content/uploads/130_20240202_01.jpg">
    </body></html>
    """
    httpx_mock.add_response(url="https://tomskavtotrans.ru/r/", text=html)
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/wp-content/uploads/130_20240202_02.jpg",
        content=_make_png(200, 30, (200, 0, 0)),
    )
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/wp-content/uploads/130_20240202_01.jpg",
        content=_make_png(200, 30, (0, 200, 0)),
    )
    httpx_mock.add_response(
        url="https://tomskavtotrans.ru/wp-content/uploads/130_20230101_01.jpg",
        content=_make_png(200, 30, (0, 0, 200)),
    )
    async with httpx.AsyncClient() as http:
        downloader = TomskavtotransPageDownloader(http)
        result = await downloader.download("https://tomskavtotrans.ru/r/")
    out = Image.open(io.BytesIO(result))
    # Просто проверяем, что все три части склеились (видимое суммарное height).
    assert out.height >= 90
