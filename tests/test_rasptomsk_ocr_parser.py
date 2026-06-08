"""Unit tests for RasptomskScheduleParser.

The parser is tested via a FakeOcrEngine that returns hand-crafted
OcrBoxes — no real PaddleOCR model is touched. This lets us exercise the
clustering and markdown rendering logic deterministically without paying
for the heavyweight OCR dependency.
"""

import pytest

from transport_mcp.parsers.rasptomsk_ocr_parser import RasptomskScheduleParser
from transport_mcp.parsers.rasptomsk_specs import DAY_BLOCKS_26, DAY_BLOCKS_29, DayBlockSpec
from transport_mcp.services.ocr_service import OcrBox


class FakeOcrEngine:
    def __init__(self, boxes: list[OcrBox]) -> None:
        self._boxes = boxes

    async def recognise(self, _: bytes) -> list[OcrBox]:
        return list(self._boxes)


def _box(text: str, x_center: float, y_center: float, width: float = 60.0, height: float = 18.0) -> OcrBox:
    half_w = width / 2
    half_h = height / 2
    return OcrBox(
        text=text,
        x_min=x_center - half_w,
        y_min=y_center - half_h,
        x_max=x_center + half_w,
        y_max=y_center + half_h,
        confidence=0.99,
    )


def _build_route_26_boxes() -> list[OcrBox]:
    """Emulates a clean recognition of a 3-block × 2-column schedule.

    Six physical columns at x ∈ {100, 200, 300, 400, 500, 600}; each
    column hosts five times stepping from 06:00 down the page. Header
    labels are also included (and ignored by the parser).
    """
    boxes: list[OcrBox] = []
    # Headers — должны игнорироваться парсером, т.к. не парсятся как время.
    boxes.append(_box("Будни", 150, 20, width=120))
    boxes.append(_box("Выходные", 350, 20, width=120))
    boxes.append(_box("1, 2 января", 550, 20, width=120))
    boxes.append(_box("«Авангард»", 100, 50))
    boxes.append(_box("Кольцевая", 200, 50))
    boxes.append(_box("«Авангард»", 300, 50))
    boxes.append(_box("Кольцевая", 400, 50))
    boxes.append(_box("«Авангард»", 500, 50))
    boxes.append(_box("Кольцевая", 600, 50))

    times_per_column = [
        ["06:00", "06:15", "06:30"],
        ["05:40", "05:54", "06:08", "06:22", "06:36"],
        ["06:25", "06:45", "07:05"],
        ["06:30", "06:45", "07:00", "07:15", "07:30"],
        ["08:00", "08:25", "08:50"],  # 1-2 января «Авангард»
        ["07:50", "08:15", "08:40", "09:05", "09:30"],
    ]
    x_centers = [100, 200, 300, 400, 500, 600]
    for col_index, (x, times) in enumerate(zip(x_centers, times_per_column, strict=True)):
        for row_index, time_value in enumerate(times):
            y = 100 + row_index * 25
            boxes.append(_box(time_value, x, y))
    return boxes


@pytest.fixture
def parser_26() -> RasptomskScheduleParser:
    boxes = _build_route_26_boxes()
    return RasptomskScheduleParser(FakeOcrEngine(boxes), day_blocks=DAY_BLOCKS_26)


async def test_renders_three_day_blocks_for_route_26(parser_26: RasptomskScheduleParser):
    markdown = await parser_26.parse(b"", "26")
    assert "## Будни (понедельник—пятница)" in markdown
    assert "## Выходные и праздничные дни" in markdown
    assert "## 1, 2 января" in markdown


async def test_blocks_use_correct_terminal_layout(parser_26: RasptomskScheduleParser):
    markdown = await parser_26.parse(b"", "26")
    # Будни и Выходные — двухколоночные.
    assert markdown.count("| От «Авангард» | От «Кольцевая Алтайская» |") == 2
    # «1, 2 января» — однокалоночный (только Кольцевая Алтайская), потому что
    # на скрине rasptomsk.ru этот блок не публикует колонку от «Авангард».
    assert "| От «Кольцевая Алтайская» |\n| --- |" in markdown


async def test_times_are_in_clustered_columns(parser_26: RasptomskScheduleParser):
    markdown = await parser_26.parse(b"", "26")
    # Будний короткий столбец «Авангарда»: 06:00, 06:15, 06:30.
    assert "| 06:00 | 05:40 |" in markdown
    assert "| 06:15 | 05:54 |" in markdown
    assert "| 06:30 | 06:08 |" in markdown
    # Выходной короткий столбец «Авангарда»: 06:25, 06:45, 07:05.
    assert "| 06:25 | 06:30 |" in markdown
    assert "| 06:45 | 06:45 |" in markdown
    assert "| 07:05 | 07:00 |" in markdown


async def test_empty_short_column_padded_with_em_dash(parser_26: RasptomskScheduleParser):
    markdown = await parser_26.parse(b"", "26")
    # Колонка «Авангард» в будних имеет 3 рейса, «Кольцевая» — 5.
    # Поэтому строки 4 и 5 должны иметь «—» слева.
    assert "| — | 06:22 |" in markdown
    assert "| — | 06:36 |" in markdown


async def test_column_clustering_handles_x_jitter():
    """Боксы со смещением до ±10px относительно центра колонки должны
    объединяться в один столбец, потому что PaddleOCR не возвращает
    идеально стабильные x-координаты для разных строк."""

    boxes = [
        _box("06:00", 100, 100),
        _box("06:15", 105, 125),  # +5px
        _box("06:30", 95, 150),   # -5px
        _box("06:45", 102, 175),  # +2px
    ]
    block = DayBlockSpec(
        title="Test",
        forward_terminal="A",
        reverse_terminal="B",
    )
    parser = RasptomskScheduleParser(FakeOcrEngine(boxes), day_blocks=[block])
    markdown = await parser.parse(b"", "X")
    for time_value in ("06:00", "06:15", "06:30", "06:45"):
        assert time_value in markdown


async def test_invalid_time_strings_dropped():
    """Тексты вроде "abc" или "25:00" не должны попасть в markdown."""
    boxes = [
        _box("abc", 100, 100),
        _box("25:99", 100, 125),
        _box("06:00", 100, 150),
    ]
    block = DayBlockSpec(title="Test", forward_terminal="A", reverse_terminal="B")
    parser = RasptomskScheduleParser(FakeOcrEngine(boxes), day_blocks=[block])
    markdown = await parser.parse(b"", "X")
    assert "06:00" in markdown
    assert "abc" not in markdown
    assert "25:99" not in markdown


async def test_extra_columns_appended_under_dedicated_section():
    """Если OCR находит больше колонок чем ожидает спецификация —
    лишние должны попасть в секцию «Дополнительные распознанные колонки»,
    чтобы ни одна цифра не потерялась."""
    boxes = []
    # 4 колонки (ожидается 2 по спеке: 1 блок × 2 терминала)
    for col_index, x in enumerate((100, 200, 300, 400)):
        boxes.append(_box(f"0{col_index}:00", x, 100))
    block = DayBlockSpec(title="Test", forward_terminal="A", reverse_terminal="B")
    parser = RasptomskScheduleParser(FakeOcrEngine(boxes), day_blocks=[block])
    markdown = await parser.parse(b"", "X")
    assert "## Дополнительные распознанные колонки" in markdown
    # Третья и четвёртая колонки появляются как "Колонка 3" и "Колонка 4"
    assert "### Колонка 3" in markdown
    assert "### Колонка 4" in markdown


async def test_constructor_rejects_empty_day_blocks():
    with pytest.raises(ValueError):
        RasptomskScheduleParser(FakeOcrEngine([]), day_blocks=[])


async def test_29_route_renders_with_correct_terminals():
    """Проверка, что спецификация для 29 маршрута даёт правильные имена
    терминалов в заголовке таблицы."""
    boxes = [
        _box("06:00", 100, 100),
        _box("06:10", 200, 100),
    ] * 3  # 6 колонок данных для 3 блоков
    # Сделаем 6 разных X-центров чтобы получить 6 колонок
    boxes = []
    for col_index, x in enumerate((100, 200, 300, 400, 500, 600)):
        boxes.append(_box(f"{6 + col_index:02d}:00", x, 100))
    parser = RasptomskScheduleParser(FakeOcrEngine(boxes), day_blocks=DAY_BLOCKS_29)
    markdown = await parser.parse(b"", "29")
    assert "От «Спичфабрика «Сибирь»»" in markdown
    assert "От «Карандашная фабрика»" in markdown
