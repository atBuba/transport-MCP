"""OCR engine abstraction backed by rapidocr-onnxruntime.

rapidocr-onnxruntime packages the PaddleOCR detection/recognition models
in ONNX format so they run on the ONNX Runtime without PaddlePaddle —
the latter has a long-standing oneDNN bug on Windows that makes 3.x
unusable for inference. ONNX Runtime is stable on Windows and ships
multilingual recognition models out of the box (Russian works).

The engine exposes an async ``recognise`` method that returns a list of
``OcrBox`` items — text fragments with bounding-box coordinates. The
rapidocr import and model load are deferred until the first call so that
unit tests using a fake engine never pay for the dependency.
"""

from __future__ import annotations

import asyncio
import io
import logging
from dataclasses import dataclass
from typing import Any, Protocol

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class OcrBox:
    """A single text fragment recognised by the OCR engine.

    Coordinates are in pixels of the source image; (x_min, y_min) is the
    top-left corner of the bounding box, (x_max, y_max) the bottom-right.
    """

    text: str
    x_min: float
    y_min: float
    x_max: float
    y_max: float
    confidence: float

    @property
    def x_center(self) -> float:
        return (self.x_min + self.x_max) / 2

    @property
    def y_center(self) -> float:
        return (self.y_min + self.y_max) / 2


class OcrEngine(Protocol):
    """Strategy interface used by image-based schedule parsers.

    ``document_bytes`` may be a JPG, PNG, or PDF; the implementation
    dispatches on the magic header.
    """

    async def recognise(self, document_bytes: bytes) -> list[OcrBox]: ...


class RapidOcrEngine:
    """Process-wide singleton wrapping rapidocr-onnxruntime for CPU inference.

    rapidocr-onnxruntime is synchronous; ``recognise`` offloads it to a
    worker thread so the asyncio event loop is not blocked while the model
    runs. The bundled recognition model is multilingual and handles Russian.
    """

    _shared_ocr: Any = None  # rapidocr_onnxruntime.RapidOCR — typed Any to avoid the import

    async def recognise(self, document_bytes: bytes) -> list[OcrBox]:
        ocr = self._get_or_load_ocr()
        return await asyncio.to_thread(self._run_sync, ocr, document_bytes)

    def _get_or_load_ocr(self) -> Any:
        if RapidOcrEngine._shared_ocr is None:
            logger.info("Loading rapidocr-onnxruntime model (CPU, ONNX)")
            from rapidocr_onnxruntime import RapidOCR

            RapidOcrEngine._shared_ocr = RapidOCR()
        return RapidOcrEngine._shared_ocr

    @staticmethod
    def _run_sync(ocr: Any, document_bytes: bytes) -> list[OcrBox]:
        """Runs OCR on raster (JPG/PNG) or PDF input.

        PDF pages are rendered to PIL images via pypdfium2 (already a
        project dependency) and concatenated by adding a Y-offset to
        each page's boxes — the downstream parser clusters by Y so the
        offset makes pages appear as one tall document.
        """
        if document_bytes[:4] == b"%PDF":
            return RapidOcrEngine._ocr_pdf(ocr, document_bytes)
        return RapidOcrEngine._ocr_raster(ocr, document_bytes)

    @staticmethod
    def _ocr_raster(ocr: Any, image_bytes: bytes) -> list[OcrBox]:
        import numpy as np
        from PIL import Image

        image = Image.open(io.BytesIO(image_bytes)).convert("RGB")
        return RapidOcrEngine._ocr_pil_image(ocr, image, y_offset=0.0)

    @staticmethod
    def _ocr_pdf(ocr: Any, pdf_bytes: bytes) -> list[OcrBox]:
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(pdf_bytes)
        boxes: list[OcrBox] = []
        y_offset = 0.0
        for page in pdf:
            pil_image = page.render(scale=2.0).to_pil().convert("RGB")
            boxes.extend(
                RapidOcrEngine._ocr_pil_image(ocr, pil_image, y_offset=y_offset)
            )
            y_offset += pil_image.height
        return boxes

    @staticmethod
    def _ocr_pil_image(ocr: Any, image: Any, y_offset: float) -> list[OcrBox]:
        import numpy as np

        result, _elapse = ocr(np.array(image))
        if not result:
            return []

        boxes: list[OcrBox] = []
        for entry in result:
            polygon, text, confidence = entry
            xs = [point[0] for point in polygon]
            ys = [point[1] for point in polygon]
            boxes.append(
                OcrBox(
                    text=str(text).strip(),
                    x_min=float(min(xs)),
                    y_min=float(min(ys)) + y_offset,
                    x_max=float(max(xs)),
                    y_max=float(max(ys)) + y_offset,
                    confidence=float(confidence),
                )
            )
        return boxes


# Backwards-compatible alias — older imports may still reference the
# Paddle-era class name.
PaddleOcrEngine = RapidOcrEngine
