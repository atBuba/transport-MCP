import asyncio
from pathlib import Path

import pytest

from transport_mcp.parsers.etv_docx_parser import EtvDocxScheduleParser

FIXTURES = Path(__file__).parent / "fixtures"

_LABELS_112S = [
    "Будни (понедельник—пятница), дневные рейсы",
    "Будни (понедельник—пятница), вечерние рейсы",
    "Суббота",
    "Воскресенье",
]
_LABELS_112B = [
    "Будни (понедельник—пятница)",
    "Суббота",
    "Воскресенье",
]
_LABELS_112D = [
    "Будни (понедельник—пятница), ранние рейсы",
    "Будни (понедельник—пятница), поздние рейсы",
    "Выходные (суббота, воскресенье) и праздники, ранние рейсы",
    "Выходные (суббота, воскресенье) и праздники, поздние рейсы",
]
_FOOTNOTE_112S = (
    "> Звёздочка «*» после номера рейса означает, что рейс выполняется "
    "через микрорайон Левобережный Лайф."
)


def _parse(fixture: str, labels: list[str], footnote: str | None) -> str:
    parser = EtvDocxScheduleParser(day_labels=labels, trip_marker_footnote=footnote)
    return asyncio.run(parser.parse((FIXTURES / fixture).read_bytes(), fixture))


@pytest.fixture
def markdown_112s() -> str:
    return _parse("route_112s.docx", _LABELS_112S, _FOOTNOTE_112S)


@pytest.fixture
def markdown_112b() -> str:
    return _parse("route_112b.docx", _LABELS_112B, None)


@pytest.fixture
def markdown_112d() -> str:
    return _parse("route_112d.docx", _LABELS_112D, None)


def test_renders_full_document_header(markdown_112s: str):
    assert markdown_112s.startswith("# ")
    # Title from DOCX paragraph[0] — exact wording per source
    assert "112С" in markdown_112s.splitlines()[0]


def test_contains_both_directions(markdown_112s: str):
    assert "## Прямое направление" in markdown_112s
    assert "## Обратное направление" in markdown_112s


def test_contains_all_four_day_sections_per_direction(markdown_112s: str):
    for label in _LABELS_112S:
        # Each label appears once per direction → twice total.
        assert markdown_112s.count(f"### {label}") == 2, label


def test_includes_known_stops_with_normalised_times(markdown_112s: str):
    # пл. Ленина row appears in the forward, weekday-day section.
    # Times in DOCX are HH-MM; we normalise them to HH:MM.
    assert "пл. Ленина" in markdown_112s
    assert "06:30" in markdown_112s  # first weekday departure from пл. Ленина (trip 3)
    # The "via Левобережный" suffix collapses into a star marker on the
    # trip number, not on individual times.
    assert "Рейс 3*" in markdown_112s


def test_levoberezhny_stops_present_in_forward(markdown_112s: str):
    forward, _, _ = markdown_112s.partition("## Обратное направление")
    assert "Левобережный, Левитана" in forward
    assert "Левобережный, Три элемента" in forward


def test_reverse_lists_serebryany_first_intern_last(markdown_112s: str):
    _, _, reverse = markdown_112s.partition("## Обратное направление")
    saturday_idx = reverse.find("### Будни (понедельник—пятница), дневные рейсы")
    section = reverse[saturday_idx:]
    table_lines = [line for line in section.splitlines() if line.startswith("| ")]
    first_data_line = table_lines[2]
    last_data_line = table_lines[-1]
    assert first_data_line.startswith("| Серебряный бор |")
    assert last_data_line.startswith("| Интернационалистов |")


def test_dash_cells_normalised_to_em_dash(markdown_112s: str):
    # Empty cells in the source are "-" and should render as "—" so they
    # visually contrast with HH:MM values in the table.
    assert " | — | " in markdown_112s


def test_112b_three_day_sections(markdown_112b: str):
    assert "112Б" in markdown_112b.splitlines()[0]
    for label in _LABELS_112B:
        assert markdown_112b.count(f"### {label}") == 2, label
    # Footnote is absent for 112Б because the carrier publishes no marker.
    assert "Звёздочка" not in markdown_112b


def test_112b_stops_along_western_road(markdown_112b: str):
    forward, _, reverse = markdown_112b.partition("## Обратное направление")
    # Forward goes Tomsk → Боро through villages.
    for name in ("Зоркальцево", "Березкино", "Поросино", "Борики"):
        assert name in forward, name
    assert "Интернационалистов" in reverse
    # Last forward row in the будни section is Березкино (the loop endpoint).
    weekday_section = forward[forward.find("### Будни"):]
    table_lines = [ln for ln in weekday_section.splitlines() if ln.startswith("| ")]
    assert table_lines[-1].startswith("| Березкино")


def test_112d_four_day_sections(markdown_112d: str):
    assert "112Д" in markdown_112d.splitlines()[0]
    for label in _LABELS_112D:
        assert markdown_112d.count(f"### {label}") == 2, label


def test_112d_section_ordering_matches_docx(markdown_112d: str):
    # The first будни label must precede the first выходные label both in
    # forward and reverse directions. Anchor splits on a newline so we do
    # not accidentally match the "## " prefix shared by H3 headings.
    for direction_marker in ("\n## Прямое направление", "\n## Обратное направление"):
        section = markdown_112d.split(direction_marker, 1)[1]
        section = section.split("\n## ", 1)[0]
        budni_idx = section.find("### Будни")
        weekend_idx = section.find("### Выходные")
        assert 0 <= budni_idx < weekend_idx, (budni_idx, weekend_idx)


def test_parser_validates_table_count_matches_labels():
    # 112С DOCX has 4 tables; passing fewer day-labels still parses (only
    # the first N tables are rendered), but passing MORE must raise.
    parser = EtvDocxScheduleParser(day_labels=["A", "B", "C", "D", "E"])
    with pytest.raises(Exception, match="expected at least 5"):
        asyncio.run(parser.parse((FIXTURES / "route_112s.docx").read_bytes(), "X"))


def test_constructor_rejects_empty_labels():
    with pytest.raises(ValueError):
        EtvDocxScheduleParser(day_labels=[])
