"""DOCX parser for пассажир.online schedules (routes 112С / 112Б / 112Д).

The DOCX layout is shared across the carrier's published schedules. The
title block is followed by N tables, one per day-type subsection. Each
table is a stop × trip matrix with this row layout:

* row 0             — repeated header "Кол-во (номер) рейсов"
* row 1             — repeated header "Время отправления каждого рейса
                      из НАЧАЛЬНОГО остановочного пункта"
* row 2             — trip numbers ("1", "2", "31", …). A trailing digit
                      may mark a trip variant (e.g. "31" = trip 3 with
                      marker "1"). The marker semantics are described in
                      the document's footnote and passed in via
                      ``trip_marker_footnote``.
* rows 3..S-1       — direction 0 (forward), one row per stop
* row S             — separator "Время … из КОНЕЧНОГО остановочного пункта"
* rows S+1..end     — direction 1 (reverse)

Cell values are either ``HH-MM``, ``HH-MM<digit>`` (same time, marks the
variant), an empty string, or a single dash ``-``.

Routes differ only in the number of tables and how day-types map onto
them — both are configured per-source via the constructor arguments.
"""

import io
import logging
import re
from dataclasses import dataclass

from docx import Document
from docx.table import Table

from transport_mcp.exceptions import ParseError
from transport_mcp.parsers.base import ScheduleParser

logger = logging.getLogger(__name__)

_TIME_RE = re.compile(r"^(\d{1,2})-(\d{2})(\d?)$")
_REVERSE_MARKER = "конечного"

_DIRECTION_TITLES: dict[int, str] = {
    0: "Прямое направление (направление 0)",
    1: "Обратное направление (направление 1)",
}


@dataclass(frozen=True)
class _ParsedSection:
    trip_numbers: list[str]
    rows: list[tuple[str, list[str]]]  # (stop_name, times)


@dataclass(frozen=True)
class _ParsedTable:
    forward: _ParsedSection
    reverse: _ParsedSection


class EtvDocxScheduleParser(ScheduleParser):
    """Renders a пассажир.online DOCX schedule into markdown.

    Args:
        day_labels: Section titles for each table in document order.
            The number of labels must match the number of tables the
            DOCX is expected to expose.
        trip_marker_footnote: Optional footnote rendered below the
            title block. When set, trip numbers ending in ``1`` are
            rewritten to ``N*`` and the footnote explains what the
            star means. Pass ``None`` for routes that do not use a
            variant marker.
    """

    def __init__(
        self,
        day_labels: list[str],
        trip_marker_footnote: str | None = None,
    ) -> None:
        if not day_labels:
            raise ValueError("day_labels must not be empty")
        self._day_labels = list(day_labels)
        self._marker_footnote = trip_marker_footnote

    async def parse(self, content: bytes, route_id: str) -> str:
        try:
            doc = Document(io.BytesIO(content))
        except Exception as exc:
            raise ParseError(f"Cannot open DOCX: {exc}") from exc

        expected = len(self._day_labels)
        if len(doc.tables) < expected:
            raise ParseError(
                f"DOCX has {len(doc.tables)} tables; expected at least {expected}"
            )

        title, subtitle = _extract_titles(doc)
        parsed = [_parse_table(table) for table in doc.tables[:expected]]
        markdown = self._render(title, subtitle, parsed)
        logger.info(
            "EtvDocxScheduleParser: produced markdown for %s (%d chars)",
            route_id, len(markdown),
        )
        return markdown

    def _render(
        self, title: str, subtitle: str, parsed: list[_ParsedTable]
    ) -> str:
        parts: list[str] = [f"# {title}"]
        if subtitle:
            parts.append(subtitle)
        if self._marker_footnote:
            parts.append(self._marker_footnote)

        for direction in (0, 1):
            parts.append(f"## {_DIRECTION_TITLES[direction]}")
            for table_index, day_label in enumerate(self._day_labels):
                section = (
                    parsed[table_index].forward
                    if direction == 0
                    else parsed[table_index].reverse
                )
                parts.append(_render_section(section, day_label))
        return "\n\n".join(parts) + "\n"


def _extract_titles(doc) -> tuple[str, str]:
    paragraphs = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
    title = paragraphs[0] if paragraphs else "Расписание маршрута"
    subtitle = paragraphs[1] if len(paragraphs) > 1 else ""
    return title, subtitle


def _parse_table(table: Table) -> _ParsedTable:
    rows = list(table.rows)
    if len(rows) < 4:
        raise ParseError(f"Table has {len(rows)} rows; expected at least 4")

    raw_trip_numbers = [c.text.strip() for c in rows[2].cells[1:]]
    trip_numbers = _format_trip_numbers(raw_trip_numbers)

    separator_index = _find_separator(rows)
    forward_rows = _extract_rows(rows[3:separator_index])
    reverse_rows = _extract_rows(rows[separator_index + 1 :])

    return _ParsedTable(
        forward=_ParsedSection(trip_numbers=trip_numbers, rows=forward_rows),
        reverse=_ParsedSection(trip_numbers=trip_numbers, rows=reverse_rows),
    )


def _find_separator(rows) -> int:
    for index in range(3, len(rows)):
        cells = rows[index].cells
        if len(cells) < 2:
            continue
        # The separator row repeats the same long header in every column
        # except the first; check column 1 to dodge the stop-name column.
        if _REVERSE_MARKER in cells[1].text.strip().lower():
            return index
    raise ParseError("Could not locate direction-1 separator row in table")


def _extract_rows(table_rows) -> list[tuple[str, list[str]]]:
    result: list[tuple[str, list[str]]] = []
    seen_stops: set[str] = set()
    for row in table_rows:
        cells = row.cells
        if not cells:
            continue
        stop_name = cells[0].text.strip()
        if not stop_name:
            continue
        # Some routes loop through the same stop twice (e.g. Цветаевой ↔ Маяк).
        # We keep both occurrences but mark the duplicate so the markdown is unambiguous.
        display_name = stop_name
        if stop_name in seen_stops:
            display_name = f"{stop_name} (повторно)"
        seen_stops.add(stop_name)
        times = [_normalise_time(c.text) for c in cells[1:]]
        result.append((display_name, times))
    return result


def _format_trip_numbers(raw_numbers: list[str]) -> list[str]:
    """Replace the trailing ``1`` marker with a footnote-friendly ``*``.

    Trip numbers in the DOCX are sequential (e.g. 1, 2, 3, …). A carrier
    may append ``1`` to mark a route variant, so ``31`` is really trip 3
    with the marker, not trip 31. We disambiguate by knowing the position
    in the row.
    """
    if not raw_numbers:
        return []
    base = _detect_base_trip_number(raw_numbers[0])
    if base is None:
        return list(raw_numbers)
    formatted: list[str] = []
    for offset, raw in enumerate(raw_numbers):
        expected = base + offset
        if raw == str(expected):
            formatted.append(str(expected))
        elif raw == f"{expected}1":
            formatted.append(f"{expected}*")
        else:
            # Unexpected pattern (e.g. blank or extra suffix) — keep as-is.
            formatted.append(raw)
    return formatted


def _detect_base_trip_number(first_cell: str) -> int | None:
    text = first_cell.strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    if text.endswith("1") and text[:-1].isdigit():
        return int(text[:-1])
    return None


def _normalise_time(text: str) -> str:
    cleaned = text.strip().replace("\n", " ")
    if not cleaned or cleaned == "-":
        return "—"
    match = _TIME_RE.match(cleaned)
    if match is None:
        return cleaned
    hour = int(match.group(1))
    minute = int(match.group(2))
    if not (0 <= hour < 24 and 0 <= minute < 60):
        return cleaned
    return f"{hour:02d}:{minute:02d}"


def _render_section(section: _ParsedSection, day_label: str) -> str:
    if not section.rows:
        return f"### {day_label}\n\n_Нет данных в источнике._"
    header_cells = ["Остановка", *(f"Рейс {n}" for n in section.trip_numbers)]
    separator_cells = ["---" for _ in header_cells]
    lines = [
        f"### {day_label}",
        "",
        "| " + " | ".join(header_cells) + " |",
        "| " + " | ".join(separator_cells) + " |",
    ]
    for stop_name, times in section.rows:
        lines.append("| " + " | ".join([stop_name, *times]) + " |")
    return "\n".join(lines)
