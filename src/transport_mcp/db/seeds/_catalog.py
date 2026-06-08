"""Catalog of OCR-fed routes (rasptomsk.ru, tomskavtotrans.ru, пассажир.online).

Each entry binds together:

* identity (``route_id``, short/long names, carrier)
* source location (one or more URLs, plus the carrier-kind tag that the
  registry uses to pick a downloader)
* two terminal stops (canonical names — coordinates are loaded from
  ``data/terminal_coordinates.json``, populated by
  ``scripts/seed_coordinates.py``)
* layout hint (``day_blocks_kind``) — most rasptomsk-style schedules
  expose 3 day-type blocks with two terminal columns each, but a few
  carriers publish single-direction lists or fewer blocks. The kind is
  consumed by ``OcrTableScheduleParser`` to label rendered markdown.

The catalog is consumed by both ``db.seeds`` (to upsert routes + stops)
and ``parsers.route_registry`` (to wire up downloaders and parsers).
Keeping it in one place means adding a new route is a single-record
change, not five files of boilerplate.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[4]
COORDS_FILE = PROJECT_ROOT / "data" / "terminal_coordinates.json"


SourceKind = str  # "rasptomsk_image" | "tomskavtotrans_page" | "pasazhir_image"


@dataclass(frozen=True)
class OcrRouteCatalogEntry:
    route_id: str
    short_name: str
    long_name: str
    carrier: str
    source_kind: SourceKind
    urls: tuple[str, ...]                # primary URL first, extras follow
    terminal_forward: str                # canonical name (key in coordinates JSON)
    terminal_reverse: str
    day_blocks_kind: str = "standard"    # "standard" (3 blocks ×2) | "single_block" | "tomskavtotrans"


# Stable order of catalog entries — when adding new routes append to the
# matching section so diffs stay legible.
CATALOG: tuple[OcrRouteCatalogEntry, ...] = (
    # ---------- rasptomsk.ru — 15 routes ----------
    OcrRouteCatalogEntry(
        route_id="4",
        short_name="4",
        long_name="Кольцевая Мюнниха — Московский тракт",
        carrier="ООО «ЛАНА»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/4full-11-2025.jpg",),
        terminal_forward="Кольцевая Мюнниха",
        terminal_reverse="Московский тракт",
    ),
    OcrRouteCatalogEntry(
        route_id="5",
        short_name="5",
        long_name="Станция Товарная — Особая экономическая зона",
        carrier="ООО «ТРАНСАВТО»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/5marh-s31-03-2.jpg",),
        terminal_forward="Станция Товарная",
        terminal_reverse="Особая экономическая зона",
    ),
    OcrRouteCatalogEntry(
        route_id="11",
        short_name="11",
        long_name="Кузовлево — Областная клиническая больница",
        carrier="ООО «ЛАНА»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/11dop-VSE-budni-vih-2025.jpg",),
        terminal_forward="Посёлок Кузовлево",
        terminal_reverse="Областная клиническая больница",
    ),
    OcrRouteCatalogEntry(
        route_id="12",
        short_name="12",
        long_name="Улица Мостовая — СО «Весна»",
        carrier="ООО «Евротрансвладимир»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/12full-11-2025.jpg",),
        terminal_forward="Улица Мостовая",
        terminal_reverse="СО Весна",
    ),
    OcrRouteCatalogEntry(
        route_id="13",
        short_name="13",
        long_name="Кольцевая Героев Чубаровцев — Авангард",
        carrier="ООО «РЕГИОНСИБИРЬ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/13-14-01-02-2026.jpg",),
        terminal_forward="Кольцевая Героев Чубаровцев",
        terminal_reverse="Авангард",
    ),
    OcrRouteCatalogEntry(
        route_id="14",
        short_name="14",
        long_name="улица Яковлева — Авангард",
        carrier="ООО «РЕГИОНСИБИРЬ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/13-14-01-02-2026.jpg",),
        terminal_forward="улица Яковлева",
        terminal_reverse="Авангард",
    ),
    OcrRouteCatalogEntry(
        route_id="19",
        short_name="19",
        long_name="Вокзал Томск-2 — микрорайон Мокрушинский",
        carrier="ООО «Евротрансвладимир»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/19-vse(1).pdf",),
        terminal_forward="Вокзал Томск-2",
        terminal_reverse="микрорайон Мокрушинский",
    ),
    OcrRouteCatalogEntry(
        route_id="20",
        short_name="20",
        long_name="Станция Товарная — улица Демьяна Бедного",
        carrier="ООО «РЕГИОНСИБИРЬ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/20full-zima-11-2025.jpg",),
        terminal_forward="Станция Товарная",
        terminal_reverse="улица Демьяна Бедного",
    ),
    OcrRouteCatalogEntry(
        route_id="23",
        short_name="23",
        long_name="Приборный завод — Особая экономическая зона",
        carrier="ООО «Авто-Рио»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/23dop2-zima2025-2026.jpg",),
        terminal_forward="Приборный завод",
        terminal_reverse="Особая экономическая зона",
    ),
    OcrRouteCatalogEntry(
        route_id="30",
        short_name="30",
        long_name="Инженерный центр — Троллейбусное депо",
        carrier="ООО «АНЯ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/30i33-full-11-2025.jpg",),
        terminal_forward="Инженерный центр",
        terminal_reverse="Троллейбусное депо",
    ),
    OcrRouteCatalogEntry(
        route_id="33",
        short_name="33",
        long_name="микрорайон Солнечный — Троллейбусное депо",
        carrier="ООО «АНЯ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/30i33-full-11-2025.jpg",),
        terminal_forward="микрорайон Солнечный",
        terminal_reverse="Троллейбусное депо",
    ),
    OcrRouteCatalogEntry(
        route_id="36",
        short_name="36",
        long_name="Площадь Ленина — посёлок 105-й квартал",
        carrier="ТГУМП «ТТУ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/marshrut-36-na-sayt.PNG",),
        terminal_forward="Площадь Ленина",
        terminal_reverse="посёлок 105-й квартал",
    ),
    OcrRouteCatalogEntry(
        route_id="37",
        short_name="37",
        long_name="Площадь Ленина — Нижний Склад / Эушта",
        carrier="ТГУМП «ТТУ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/37-15-08-2025.jpg",),
        terminal_forward="Площадь Ленина",
        terminal_reverse="посёлок Нижний Склад",
    ),
    OcrRouteCatalogEntry(
        route_id="38",
        short_name="38",
        long_name="Сосновый бор — Приборный завод / 2-е Мичуринские",
        carrier="ООО «МЕДЕЯ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/38full-11-2025.jpg",),
        terminal_forward="Сосновый бор",
        terminal_reverse="Приборный завод",
    ),
    OcrRouteCatalogEntry(
        route_id="53",
        short_name="53",
        long_name="Посёлок Росинка — СО «Весна»",
        carrier="ООО «РЕГИОНСИБИРЬ»",
        source_kind="rasptomsk_image",
        urls=("https://rasptomsk.ru/upload/files/53full-11-2025.jpg",),
        terminal_forward="Посёлок Росинка",
        terminal_reverse="СО Весна",
    ),
    # ---------- tomskavtotrans.ru — 17 routes ----------
    *(
        OcrRouteCatalogEntry(
            route_id=route_id,
            short_name=route_id,
            long_name=long_name,
            carrier="ТомскАвтоТранс",
            source_kind="tomskavtotrans_page",
            urls=(url,),
            terminal_forward="Томск (автовокзал)",
            terminal_reverse=reverse_terminal,
            day_blocks_kind="tomskavtotrans",
        )
        for route_id, long_name, url, reverse_terminal in (
            ("118", "Томск — Басандайка",
             "https://tomskavtotrans.ru/томск-межениновка/", "Басандайка"),
            ("119", "Томск — Аэропорт",
             "https://tomskavtotrans.ru/томск-аэропорт/", "Аэропорт Богашёво"),
            ("120", "Томск — Семилужки",
             "https://tomskavtotrans.ru/томск-семилужки/", "Семилужки"),
            ("130", "Томск — Южные ворота — Копылово",
             "https://tomskavtotrans.ru/томск-южные-ворота-копылово/", "Копылово"),
            ("131", "Томск — Кузовлево — Копылово",
             "https://tomskavtotrans.ru/томск-кузовлево-копылово/", "Копылово"),
            ("141", "Томск — Ярское",
             "https://tomskavtotrans.ru/томск-ярское/", "Ярское"),
            ("149", "Томск — Аркашёво",
             "https://tomskavtotrans.ru/томск-аркашиво/", "Аркашёво"),
            ("150", "Томск — Кисловка",
             "https://tomskavtotrans.ru/томск-кисловка/", "Кисловка"),
            ("151", "Томск — Петухово",
             "https://tomskavtotrans.ru/томск-петухово/", "Петухово"),
            ("156", "Томск — Октябрьское — Александровское",
             "https://tomskavtotrans.ru/томск-октябрьское-александровское/",
             "Александровское"),
            ("165", "Томск — Лучаново",
             "https://tomskavtotrans.ru/томск-лучаново/", "Лучаново"),
            ("308", "Томск — Наумовка — Георгиевка",
             "https://tomskavtotrans.ru/томск-наумовка-георгиевка/", "Георгиевка"),
            ("313", "Томск — Орловка",
             "https://tomskavtotrans.ru/томск-орловка/", "Орловка"),
            ("442", "Томск — Северск",
             "https://tomskavtotrans.ru/томск-северск/", "Северск"),
            ("443", "Томск — Северск",
             "https://tomskavtotrans.ru/томск-северск/", "Северск"),
            ("503", "Томск — Итатка",
             "https://tomskavtotrans.ru/томск-итатка/", "Итатка"),
            ("505", "Томск — Новорождественское — Романовка",
             "https://tomskavtotrans.ru/томск-новорождественское-романовка/",
             "Романовка"),
            ("510", "Томск — Басандайка",
             "https://tomskavtotrans.ru/томск-басандайка/", "Басандайка"),
        )
    ),
    # ---------- пассажир.online — 6 routes (multi-file) ----------
    OcrRouteCatalogEntry(
        route_id="101",
        short_name="101",
        long_name="Томск — Эушта",
        carrier="ООО «ЕТВ»",
        source_kind="pasazhir_image",
        urls=("https://cloud.mail.ru/public/1j98/Zx3kF3KrB",),
        terminal_forward="Томск (автовокзал)",
        terminal_reverse="Эушта",
    ),
    OcrRouteCatalogEntry(
        route_id="133",
        short_name="133",
        long_name="Томск — Курлек",
        carrier="ООО «ЕТВ»",
        source_kind="pasazhir_image",
        urls=(
            "https://cloud.mail.ru/public/j4e3/dq7mQxUjb",
            "https://cloud.mail.ru/public/uMNL/FtFu4UDBK",
        ),
        terminal_forward="Томск (автовокзал)",
        terminal_reverse="Курлек",
    ),
    OcrRouteCatalogEntry(
        route_id="134",
        short_name="134",
        long_name="Томск — Моряковка",
        carrier="ООО «ЕТВ»",
        source_kind="pasazhir_image",
        urls=(
            "https://cloud.mail.ru/public/s8zN/Jfr3RA1g8",
            "https://cloud.mail.ru/public/hySW/mAWAjw2tX",
        ),
        terminal_forward="Томск (автовокзал)",
        terminal_reverse="Моряковка",
    ),
    OcrRouteCatalogEntry(
        route_id="301",
        short_name="301",
        long_name="Томск — Верхнее Сеченово",
        carrier="ООО «ЕТВ»",
        source_kind="pasazhir_image",
        urls=(
            "https://cloud.mail.ru/public/Ae82/tmJ2wkGhc",
            "https://cloud.mail.ru/public/o68P/F77kPgaJJ",
        ),
        terminal_forward="Томск (автовокзал)",
        terminal_reverse="Верхнее Сеченово",
    ),
    OcrRouteCatalogEntry(
        route_id="401",
        short_name="401",
        long_name="Томск — Позднеево",
        carrier="ООО «ЕТВ»",
        source_kind="pasazhir_image",
        urls=(
            "https://cloud.mail.ru/public/B158/DAzzF6hbA",
            "https://cloud.mail.ru/public/6VhZ/Q4iJ1bVUC",
        ),
        terminal_forward="Томск (автовокзал)",
        terminal_reverse="Позднеево",
    ),
    OcrRouteCatalogEntry(
        route_id="514",
        short_name="514",
        long_name="Северск — Камень",
        carrier="ООО «ЕТВ»",
        source_kind="pasazhir_image",
        urls=("https://cloud.mail.ru/public/B158/DAzzF6hbA",),
        terminal_forward="Северск",
        terminal_reverse="Камень",
    ),
)


def load_coordinates() -> dict[str, dict[str, float]]:
    """Loads the terminal coordinates JSON populated by the seed script."""
    if not COORDS_FILE.exists():
        return {}
    return json.loads(COORDS_FILE.read_text(encoding="utf-8"))
