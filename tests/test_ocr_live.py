"""Live OCR tests — run the real rapidocr-onnxruntime engine on real images.

Excluded from the default pytest run (see ``addopts``). To execute:
``pytest -m ocr_live``. Requires the [ocr]/[dev] extras and downloads
PaddleOCR ONNX models on first run.

Tests cover:
  * static JPG fixtures (routes 26 & 29 — local files, no network)
  * full HTTP roundtrip for one route per new source kind (4, 119, 133)
    so the live pipeline is exercised end-to-end. These hit the public
    carrier sites; if you have no internet, run the static-fixture
    tests only via ``pytest tests/test_ocr_live.py::test_parses_real_route_26_screenshot``.
"""

from pathlib import Path

import httpx
import pytest

from transport_mcp.parsers.ocr_table_parser import OcrTableScheduleParser
from transport_mcp.parsers.rasptomsk_ocr_parser import RasptomskScheduleParser
from transport_mcp.parsers.rasptomsk_specs import DAY_BLOCKS_26, DAY_BLOCKS_29, DayBlockSpec
from transport_mcp.services.ocr_service import RapidOcrEngine

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="module")
def ocr_engine() -> RapidOcrEngine:
    return RapidOcrEngine()


def _make_default_blocks(forward: str, reverse: str) -> list[DayBlockSpec]:
    return [
        DayBlockSpec(title="Будни (понедельник—пятница)",
                     forward_terminal=forward, reverse_terminal=reverse),
        DayBlockSpec(title="Выходные и праздничные дни",
                     forward_terminal=forward, reverse_terminal=reverse),
        DayBlockSpec(title="1, 2 января",
                     forward_terminal=forward, reverse_terminal=reverse),
    ]


@pytest.mark.ocr_live
async def test_parses_real_route_26_screenshot(ocr_engine: RapidOcrEngine):
    parser = RasptomskScheduleParser(ocr_engine, day_blocks=DAY_BLOCKS_26)
    image = (FIXTURES / "route_26.jpg").read_bytes()
    markdown = await parser.parse(image, "26")

    assert "## Будни (понедельник—пятница)" in markdown
    assert "## Выходные и праздничные дни" in markdown
    assert "Авангард" in markdown
    assert "Кольцевая Алтайская" in markdown
    # На скрине видны характерные ранние отправления (Авангард: 06:00 / 06:15 / 06:30).
    assert "06:00" in markdown
    assert "06:30" in markdown
    # «Кольцевая Алтайская» начинает раньше: 05:40.
    assert "05:40" in markdown
    # Должно быть достаточно времён в выводе.
    times_found = markdown.count(":")
    assert times_found >= 40, f"recognised only {times_found} time tokens — слишком мало"


@pytest.mark.ocr_live
async def test_parses_real_route_29_screenshot(ocr_engine: RapidOcrEngine):
    parser = RasptomskScheduleParser(ocr_engine, day_blocks=DAY_BLOCKS_29)
    image = (FIXTURES / "route_29.jpg").read_bytes()
    markdown = await parser.parse(image, "29")

    assert "## Будни (понедельник—пятница)" in markdown
    assert "## Выходные и праздничные дни" in markdown
    assert "Спичфабрика" in markdown
    assert "Карандашная фабрика" in markdown
    # Первый рейс маршрута 29 в будни — 06:00 от обеих конечных.
    assert "06:00" in markdown
    # Поздний рейс 22:00 виден внизу скрина в будний столбец.
    assert "22:00" in markdown
    times_found = markdown.count(":")
    assert times_found >= 50, f"recognised only {times_found} time tokens — слишком мало"


@pytest.mark.ocr_live
async def test_route_4_full_jpg_end_to_end(ocr_engine: RapidOcrEngine):
    """Live: маршрут 4 rasptomsk.ru — полное расписание JPG, через сеть."""
    url = "https://rasptomsk.ru/upload/files/4full-11-2025.jpg"
    async with httpx.AsyncClient(timeout=20.0) as http:
        response = await http.get(url, headers={"User-Agent": "Mozilla/5.0"})
        response.raise_for_status()
        image_bytes = response.content

    parser = OcrTableScheduleParser(
        ocr_engine,
        day_blocks=_make_default_blocks("Кольцевая Мюнниха", "Московский тракт"),
        source_label="rasptomsk.ru",
    )
    markdown = await parser.parse(image_bytes, "4")
    assert "Кольцевая Мюнниха" in markdown
    assert "Московский тракт" in markdown
    times_found = markdown.count(":")
    assert times_found >= 30, f"recognised only {times_found} time tokens"


@pytest.mark.ocr_live
async def test_route_119_tomskavtotrans_end_to_end(ocr_engine: RapidOcrEngine):
    """Live: маршрут 119 tomskavtotrans.ru — HTML-страница → набор картинок."""
    from transport_mcp.downloaders.tomskavtotrans import (
        TomskavtotransPageDownloader,
    )

    url = "https://tomskavtotrans.ru/томск-аэропорт/"
    async with httpx.AsyncClient(timeout=30.0) as http:
        downloader = TomskavtotransPageDownloader(http)
        joined_image = await downloader.download(url)

    parser = OcrTableScheduleParser(
        ocr_engine,
        day_blocks=_make_default_blocks("Томск (автовокзал)", "Аэропорт Богашёво"),
        source_label="tomskavtotrans.ru",
    )
    markdown = await parser.parse(joined_image, "119")
    times_found = markdown.count(":")
    assert times_found >= 10, f"recognised only {times_found} time tokens"
