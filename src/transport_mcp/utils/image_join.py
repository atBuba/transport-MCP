"""Vertical stacking of images for OCR pipelines.

Some carriers split a single timetable across multiple files (e.g.
tomskavtotrans.ru publishes a schedule as 2-4 separate PNGs on one
WordPress page; пассажир.online publishes per-day-type DOCX-like images
for routes 101/133/134/...). Glue them into one tall image so the
downstream OCR + clustering parser sees a single document.
"""

import io

from PIL import Image


def vstack_images(image_bytes_list: list[bytes], gap_px: int = 12) -> bytes:
    """Stacks a list of images vertically into one PNG.

    All inputs are normalised to RGB and padded to the widest source so
    columns from different files do not bleed into each other after the
    join. A configurable transparent-white gap separates parts to keep
    OCR row clustering clean between sub-tables.
    """
    if not image_bytes_list:
        raise ValueError("image_bytes_list must not be empty")

    images = [Image.open(io.BytesIO(data)).convert("RGB") for data in image_bytes_list]
    width = max(img.width for img in images)
    total_height = sum(img.height for img in images) + gap_px * (len(images) - 1)

    canvas = Image.new("RGB", (width, total_height), color=(255, 255, 255))
    cursor_y = 0
    for img in images:
        canvas.paste(img, (0, cursor_y))
        cursor_y += img.height + gap_px

    output = io.BytesIO()
    canvas.save(output, format="PNG", optimize=False)
    return output.getvalue()
