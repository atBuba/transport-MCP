"""Unit tests for vstack_images utility."""

import io

import pytest
from PIL import Image

from transport_mcp.utils.image_join import vstack_images


def _png(width: int, height: int, color: tuple[int, int, int]) -> bytes:
    buf = io.BytesIO()
    Image.new("RGB", (width, height), color).save(buf, format="PNG")
    return buf.getvalue()


def test_vstack_single_image_returns_compatible_output():
    src = _png(100, 50, (255, 0, 0))
    out = vstack_images([src])
    img = Image.open(io.BytesIO(out))
    assert img.width == 100
    assert img.height == 50


def test_vstack_multiple_images_pads_to_max_width():
    a = _png(100, 30, (255, 0, 0))
    b = _png(140, 40, (0, 255, 0))
    out = vstack_images([a, b])
    img = Image.open(io.BytesIO(out))
    assert img.width == 140
    # 30 + 40 + 1 gap of default size (12px)
    assert img.height == 30 + 40 + 12


def test_vstack_rejects_empty_list():
    with pytest.raises(ValueError):
        vstack_images([])


def test_vstack_works_with_jpeg_input():
    """vstack_images принимает любые форматы, которые читает PIL."""
    img = Image.new("RGB", (50, 50), (128, 128, 128))
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    out = vstack_images([buf.getvalue(), buf.getvalue()])
    result = Image.open(io.BytesIO(out))
    assert result.height == 50 + 50 + 12
