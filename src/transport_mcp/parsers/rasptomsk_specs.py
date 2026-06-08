"""Per-route layout specs for rasptomsk.ru JPG schedules.

Each schedule on rasptomsk.ru lays out times in three day-type blocks
(weekdays / weekends / 1-2 Jan), each block having two columns of
departure times — one per terminal stop. The spec lists the blocks in
left-to-right document order and names the terminals so the parser can
title the rendered markdown sections meaningfully.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class DayBlockSpec:
    """Layout of a single day-type block on a rasptomsk.ru schedule.

    Each block has one or two columns of departure times. When
    ``forward_terminal`` is ``None`` the block has only the reverse
    column (e.g. route 26's "1, 2 January" block on rasptomsk.ru lists
    departures only from "Кольцевая Алтайская").
    """

    title: str
    forward_terminal: str | None
    reverse_terminal: str

    @property
    def column_count(self) -> int:
        return 1 if self.forward_terminal is None else 2


_BLOCKS_26: list[DayBlockSpec] = [
    DayBlockSpec(
        title="Будни (понедельник—пятница)",
        forward_terminal="Авангард",
        reverse_terminal="Кольцевая Алтайская",
    ),
    DayBlockSpec(
        title="Выходные и праздничные дни",
        forward_terminal="Авангард",
        reverse_terminal="Кольцевая Алтайская",
    ),
    DayBlockSpec(
        title="1, 2 января",
        forward_terminal=None,
        reverse_terminal="Кольцевая Алтайская",
    ),
]

_BLOCKS_29: list[DayBlockSpec] = [
    DayBlockSpec(
        title="Будни (понедельник—пятница)",
        forward_terminal="Спичфабрика «Сибирь»",
        reverse_terminal="Карандашная фабрика",
    ),
    DayBlockSpec(
        title="Выходные и праздничные дни",
        forward_terminal="Спичфабрика «Сибирь»",
        reverse_terminal="Карандашная фабрика",
    ),
    DayBlockSpec(
        title="1, 2 января",
        forward_terminal="Спичфабрика «Сибирь»",
        reverse_terminal="Карандашная фабрика",
    ),
]

DAY_BLOCKS_26: list[DayBlockSpec] = _BLOCKS_26
DAY_BLOCKS_29: list[DayBlockSpec] = _BLOCKS_29
