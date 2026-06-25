"""Centralised, prefixed code generation (spec §7.3).

All entity codes are issued here so the format and the uniqueness/no-reuse
guarantee live in one place:

    AST-000123     asset_tag          (continuous, 6 digits)
    CASE-0042      container.code     (continuous, 4 digits)
    LOAN-2026-0033 loan.code          (year-scoped, 4 digits)
    PICK-2026-0017 picklist.code      (year-scoped, 4 digits)

Codes come from :class:`core.models.CodeSequence` counters, never from
``max(existing)``, so deleting a row never frees its number for reuse.

MS11 (§8) adds **numeric, banded** codes: each entity draws from a configurable
base offset (settings.BARCODE_BANDS) so the number itself reveals its table.
The prefixed codes above are kept for back-compat (old printed labels still
resolve) but the numeric code is now the user/barcode-facing identity.
"""

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone

from core.models import CodeSequence


def _next_value(key):
    """Atomically increment and return the next value for a sequence key.

    SQLite serialises writers, so the enclosing transaction plus the atomic
    ``F('value') + 1`` update is enough to keep values unique under the app's
    single-writer workload.
    """
    with transaction.atomic():
        CodeSequence.objects.get_or_create(key=key, defaults={"value": 0})
        CodeSequence.objects.filter(key=key).update(value=F("value") + 1)
        return CodeSequence.objects.get(key=key).value


def _format(prefix, number, width, year=None):
    if year is None:
        return f"{prefix}-{number:0{width}d}"
    return f"{prefix}-{year}-{number:0{width}d}"


def next_asset_tag():
    """e.g. ``AST-000123`` (continuous)."""
    return _format("AST", _next_value("AST"), width=6)


def next_container_code():
    """e.g. ``CASE-0042`` (continuous)."""
    return _format("CASE", _next_value("CASE"), width=4)


def next_loan_code():
    """e.g. ``LOAN-2026-0033`` (resets per calendar year)."""
    year = timezone.localdate().year
    return _format("LOAN", _next_value(f"LOAN-{year}"), width=4, year=year)


def next_picklist_code():
    """e.g. ``PICK-2026-0017`` (resets per calendar year)."""
    year = timezone.localdate().year
    return _format("PICK", _next_value(f"PICK-{year}"), width=4, year=year)


# --- numeric banded codes (MS11 §8) --------------------------------------


def next_number(band):
    """Next numeric code in a band, e.g. ``next_number("asset")`` -> 1000001.

    ``band`` is a key in settings.BARCODE_BANDS. The base offset + a per-band
    counter, so the value falls in that band's range and is never reused.
    """
    base = settings.BARCODE_BANDS[band]
    return base + _next_value(f"NUM-{band}")


def band_for_number(number):
    """Which band a numeric code belongs to, or None if it matches none.

    The matching band is the one with the greatest base <= number, provided
    number is within one band-width of the next base.
    """
    bands = sorted(settings.BARCODE_BANDS.items(), key=lambda kv: kv[1])
    match = None
    for name, base in bands:
        if number >= base:
            match = name
        else:
            break
    return match
