"""Numeric Code128 barcode rendering (MS11 §8).

Server-side only (python-barcode). Code128 has no fixed length and no check
digit, so cheap 1D scanners read the bare number. SVG for inline HTML; a PNG
data URI for robust embedding in WeasyPrint PDFs.
"""

import base64
import io

import barcode
from barcode.writer import ImageWriter, SVGWriter


def code128_svg(number, *, module_height=12.0):
    """Inline SVG string for a numeric code."""
    buff = io.BytesIO()
    barcode.get(
        "code128", str(number), writer=SVGWriter()
    ).write(buff, options={"module_height": module_height, "write_text": True})
    return buff.getvalue().decode("utf-8")


def code128_png_data_uri(number, *, module_height=12.0):
    """``data:`` PNG URI for a numeric code (embeds cleanly in WeasyPrint)."""
    buff = io.BytesIO()
    barcode.get(
        "code128", str(number), writer=ImageWriter()
    ).write(buff, options={"module_height": module_height, "write_text": True})
    encoded = base64.b64encode(buff.getvalue()).decode("ascii")
    return f"data:image/png;base64,{encoded}"
