"""QR generation for codes (spec §7.2).

A QR encodes ``{BASE_URL}/r/{code}`` so a scan hits the resolver and lands on
the item. ``BASE_URL`` is configurable; when it is unset the QR encodes the
bare code (host-independent), which the resolver also accepts.
"""

import io

import segno
from django.conf import settings


def qr_target(code):
    """The string a QR should encode for a given code."""
    base = (settings.BASE_URL or "").rstrip("/")
    if base:
        return f"{base}/r/{code}"
    return code


def make_qr_svg(code, *, scale=4):
    """An inline SVG string for the code (embeddable in HTML/PDF)."""
    qr = segno.make(qr_target(code), error="m")
    buff = io.BytesIO()
    qr.save(buff, kind="svg", scale=scale, xmldecl=False, svgns=True)
    return buff.getvalue().decode("utf-8")


def make_qr_png_data_uri(code, *, scale=4):
    """A ``data:`` PNG URI for the code (robust to embed in WeasyPrint PDFs)."""
    qr = segno.make(qr_target(code), error="m")
    return qr.png_data_uri(scale=scale)
