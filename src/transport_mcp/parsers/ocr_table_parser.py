"""Generic OCR-driven parser for tabular timetables.

The carriers covered by this project (rasptomsk.ru, tomskavtotrans.ru,
пассажир.online's pictorial routes) all publish schedules as images
showing 1-3 day-type blocks, each holding 1-2 columns of departure
times from terminal stops. After OCR they all reduce to the same shape:
text fragments with bounding-box coordinates that need clustering into
columns by X and sorting within columns by Y.

This module is a single parser that handles all of them. The carrier-
specific knowledge (block titles, terminal names, single- vs double-
column layouts) lives entirely in the ``list[DayBlockSpec]`` passed to
the constructor.

The pure-clustering helpers below take ``OcrBox`` directly and contain
no OCR engine references, which makes them straightforward to unit-test
with hand-crafted boxes.
"""

import logging
import re
from dataclasses import dataclass

from transport_mcp.parsers.base import ScheduleParser
from transport_mcp.parsers.rasptomsk_specs import DayBlockSpec
from transport_mcp.services.ocr_service import OcrBox, OcrEngine

logger = logging.getLogger(__name__)

_TIME_RE = re.compile(r"^(\d{1,2})[:.\-](\d{2})$")
_COLUMN_X_TOLERANCE = 30.0  # px — boxes within this x_center delta share a column


@dataclass(frozen=True)
class _Column:
    x_center: float
    times: list[str]  # already normalised to "HH:MM", ordered top-to-bottom


class OcrTableScheduleParser(ScheduleParser):
    """OCR-driven schedule parser for image-based timetables.

    Args:
        ocr: OCR engine that converts raw bytes (JPG/PNG/PDF) into bbox-
            annotated text fragments.
        day_blocks: Layout specification — the title and terminal labels
            for each day-type block in left-to-right page order.
        source_label: Free-form source attribution rendered in the doc
            title (e.g. "rasptomsk.ru" or "tomskavtotrans.ru").
    """

    def __init__(
        self,
        ocr: OcrEngine,
        day_blocks: list[DayBlockSpec],
        source_label: str = "OCR",
    ) -> None:
        if not day_blocks:
            raise ValueError("day_blocks must not be empty")
        self._ocr = ocr
        self._day_blocks = list(day_blocks)
        self._source_label = source_label

    async def parse(self, content: bytes, route_id: str) -> str:
        boxes = await self._ocr.recognise(content)
        logger.info(
            "OcrTableScheduleParser: OCR returned %d boxes for %s",
            len(boxes), route_id,
        )
        columns = _cluster_into_columns(boxes)
        markdown = self._render(route_id, columns)
        logger.info(
            "OcrTableScheduleParser: rendered %d chars of markdown for %s",
            len(markdown), route_id,
        )
        return markdown

    def _render(self, route_id: str, columns: list[_Column]) -> str:
        parts: list[str] = [
            f"# Расписание маршрута {route_id} ({self._source_label})"
        ]

        expected = sum(block.column_count for block in self._day_blocks)
        recognised = sum(len(c.times) for c in columns)
        parts.append(
            f"_Распознано колонок: {len(columns)} (ожидалось {expected}); "
            f"распознанных значений времени: {recognised}._"
        )

        cursor = 0
        for block in self._day_blocks:
            if block.column_count == 2:
                forward = columns[cursor] if cursor < len(columns) else None
                reverse = columns[cursor + 1] if cursor + 1 < len(columns) else None
                cursor += 2
            else:
                forward = None
                reverse = columns[cursor] if cursor < len(columns) else None
                cursor += 1
            parts.append(_render_block(block, forward, reverse))

        leftover = columns[expected:]
        if leftover:
            parts.append("## Дополнительные распознанные колонки")
            parts.append(
                "_Эти колонки превышают ожидаемое число по спецификации источника — "
                "вероятно, длинный список рейсов разбит на странице на несколько столбцов._"
            )
            for index, col in enumerate(leftover, start=expected + 1):
                parts.append(_render_extra_column(index, col))

        return "\n\n".join(parts) + "\n"


def _render_block(
    block: DayBlockSpec, forward: _Column | None, reverse: _Column | None
) -> str:
    lines = [f"## {block.title}"]
    forward_times = forward.times if forward is not None else []
    reverse_times = reverse.times if reverse is not None else []
    if not forward_times and not reverse_times:
        lines.append("_Нет распознанных значений в источнике._")
        return "\n\n".join(lines)
    if block.column_count == 1:
        lines.extend(["", f"| От «{block.reverse_terminal}» |", "| --- |"])
        for time_value in reverse_times:
            lines.append(f"| {time_value} |")
        return "\n".join(lines)
    header = (
        f"| От «{block.forward_terminal}» | От «{block.reverse_terminal}» |"
    )
    lines.extend(["", header, "| --- | --- |"])
    row_count = max(len(forward_times), len(reverse_times))
    for row_index in range(row_count):
        left = forward_times[row_index] if row_index < len(forward_times) else "—"
        right = reverse_times[row_index] if row_index < len(reverse_times) else "—"
        lines.append(f"| {left} | {right} |")
    return "\n".join(lines)


def _render_extra_column(index: int, column: _Column) -> str:
    if not column.times:
        return f"### Колонка {index}\n\n_Пусто._"
    times = ", ".join(column.times)
    return f"### Колонка {index} (x≈{column.x_center:.0f})\n\n{times}"


def _cluster_into_columns(boxes: list[OcrBox]) -> list[_Column]:
    """Group time-like boxes by x-centre into chronological columns.

    Boxes whose text does not parse as ``HH:MM`` are dropped — title and
    terminal labels are recovered from the route's ``DayBlockSpec`` instead.
    """
    times_with_pos: list[tuple[float, float, str]] = []
    for box in boxes:
        normalised = _normalise_time(box.text)
        if normalised is None:
            continue
        times_with_pos.append((box.x_center, box.y_center, normalised))

    if not times_with_pos:
        return []

    times_with_pos.sort(key=lambda item: item[0])

    clusters: list[list[tuple[float, float, str]]] = []
    for x_center, y_center, text in times_with_pos:
        if clusters and abs(x_center - clusters[-1][-1][0]) <= _COLUMN_X_TOLERANCE:
            clusters[-1].append((x_center, y_center, text))
            continue
        clusters.append([(x_center, y_center, text)])

    columns: list[_Column] = []
    for cluster in clusters:
        cluster.sort(key=lambda item: item[1])  # top-to-bottom
        mean_x = sum(item[0] for item in cluster) / len(cluster)
        times = [item[2] for item in cluster]
        columns.append(_Column(x_center=mean_x, times=times))
    return columns


def _normalise_time(text: str) -> str | None:
    cleaned = text.strip().replace(" ", "")
    match = _TIME_RE.match(cleaned)
    if match is None:
        return None
    hour = int(match.group(1))
    minute = int(match.group(2))
    if not (0 <= hour < 24 and 0 <= minute < 60):
        return None
    return f"{hour:02d}:{minute:02d}"
