"""Backwards-compatible alias kept for existing imports.

The real parser now lives in ``ocr_table_parser.py`` because it serves
all OCR-based sources, not just rasptomsk.ru. Older code (and existing
tests) imports ``RasptomskScheduleParser`` — keep that name available
as a thin alias that defaults the source label.
"""

from transport_mcp.parsers.ocr_table_parser import (
    OcrTableScheduleParser,
)
from transport_mcp.parsers.rasptomsk_specs import DayBlockSpec
from transport_mcp.services.ocr_service import OcrEngine


class RasptomskScheduleParser(OcrTableScheduleParser):
    """Compatibility shim. Use ``OcrTableScheduleParser`` in new code."""

    def __init__(self, ocr: OcrEngine, day_blocks: list[DayBlockSpec]) -> None:
        super().__init__(ocr, day_blocks=day_blocks, source_label="rasptomsk.ru")
