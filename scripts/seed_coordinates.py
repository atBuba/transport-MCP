"""Batch-geocode terminal-stop names via OSM Nominatim.

Usage:
    python scripts/seed_coordinates.py

Reads the names listed in ``TERMINALS`` and looks each up on the public
Nominatim instance (1 request per second per Nominatim's policy). Writes
results to ``data/terminal_coordinates.json`` so subsequent runs and the
seed catalog reuse the cache instead of hitting the API repeatedly.

Manually edit the JSON afterwards if Nominatim picks an irrelevant
result for ambiguous names.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

ROOT = Path(__file__).resolve().parents[1]
CACHE_FILE = ROOT / "data" / "terminal_coordinates.json"

NOMINATIM_URL = "https://nominatim.openstreetmap.org/search"
USER_AGENT = "transport-mcp-thesis/0.1 (atbuba@gmail.com)"

# Terminal-stop names paired with a city hint to help Nominatim disambiguate.
# Keys are kept in Russian — they are also the names used downstream in seed
# data, so anything reused here lines up with the StopSeed.name field.
TERMINALS: dict[str, str] = {
    # rasptomsk.ru
    "Кольцевая Мюнниха": "улица Мюнниха, Томск",
    "Московский тракт": "Московский тракт, Томск",
    "Станция Товарная": "станция Томск-Товарный, Томск",
    "Особая экономическая зона": "Особая экономическая зона Томск",
    "Посёлок Кузовлево": "Кузовлево, Томск",
    "Областная клиническая больница": "Областная клиническая больница, Томск",
    "Улица Мостовая": "улица Мостовая, Томск",
    "СО Весна": "СО Весна, Томск",
    "Кольцевая Героев Чубаровцев": "Героев Чубаровцев, Томск",
    "улица Яковлева": "улица Яковлева, Томск",
    "Вокзал Томск-2": "Вокзал Томск-2",
    "микрорайон Мокрушинский": "Мокрушинский, Томск",
    "улица Демьяна Бедного": "улица Демьяна Бедного, Томск",
    "Приборный завод": "Приборный завод, Томск",
    "Инженерный центр": "Инженерный центр, Томск",
    "Троллейбусное депо": "Троллейбусное депо, Томск",
    "микрорайон Солнечный": "Солнечная Долина, Томск",
    "Площадь Ленина": "площадь Ленина, Томск",
    "посёлок 105-й квартал": "105-й квартал, Томск",
    "посёлок Нижний Склад": "Нижний Склад, Томск",
    "Сосновый бор": "Сосновый Бор, Томск",
    "Посёлок Росинка": "Росинка, Томск",
    # tomskavtotrans.ru — пригородные конечные
    "Томск (автовокзал)": "Томский автовокзал",
    "Басандайка": "Басандайка, Томская область",
    "Аэропорт Богашёво": "Богашёво аэропорт",
    "Семилужки": "Семилужки, Томская область",
    "Копылово": "Копылово, Томский район",
    "Ярское": "Ярское, Томский район",
    "Аркашёво": "Аркашёво, Томская область",
    "Кисловка": "Кисловка, Томский район",
    "Петухово": "Петухово, Томская область",
    "Александровское": "Александровское, Томская область",
    "Лучаново": "Лучаново, Томский район",
    "Георгиевка": "Георгиевка, Томская область",
    "Орловка": "Орловка, Томская область",
    "Северск": "Северск, Томская область",
    "Итатка": "Итатка, Томская область",
    "Романовка": "Романовка, Томская область",
    # пассажир.online — пригородные/межгородние конечные
    "Эушта": "Эушта, Томский район",
    "Курлек": "Курлек, Томский район",
    "Моряковка": "Моряковский Затон, Томский район",
    "Верхнее Сеченово": "Верхнее Сеченово, Томская область",
    "Позднеево": "Поздеево, Томская область",
    "Камень": "Камень, Северск",
}


async def main() -> None:
    cache: dict[str, dict[str, float]] = {}
    if CACHE_FILE.exists():
        cache = json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        logger.info("Loaded %d cached coordinates from %s", len(cache), CACHE_FILE)

    headers = {"User-Agent": USER_AGENT, "Accept-Language": "ru-RU,ru"}
    async with httpx.AsyncClient(timeout=20.0, headers=headers) as http:
        for canonical_name, query in TERMINALS.items():
            if canonical_name in cache:
                logger.info("cached: %s", canonical_name)
                continue
            logger.info("geocoding: %s -> %s", canonical_name, query)
            try:
                response = await http.get(
                    NOMINATIM_URL,
                    params={"q": query, "format": "json", "limit": 1},
                )
                response.raise_for_status()
                results = response.json()
            except httpx.HTTPError as exc:
                logger.warning("HTTP error for %s: %s", canonical_name, exc)
                continue
            if not results:
                logger.warning("no result: %s (query=%s)", canonical_name, query)
                continue
            top = results[0]
            cache[canonical_name] = {
                "lat": float(top["lat"]),
                "lon": float(top["lon"]),
                "display_name": top.get("display_name", ""),
            }
            CACHE_FILE.parent.mkdir(parents=True, exist_ok=True)
            CACHE_FILE.write_text(
                json.dumps(cache, ensure_ascii=False, indent=2), encoding="utf-8"
            )
            # Nominatim usage policy: ≤ 1 request per second.
            time.sleep(1.1)

    logger.info("Done. %d coordinates in %s", len(cache), CACHE_FILE)


if __name__ == "__main__":
    asyncio.run(main())
