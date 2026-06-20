"""Centralised, prefixed code generation (spec §7.3).

All entity codes are issued here so the format and the uniqueness/no-reuse
guarantee live in one place:

    AST-000123     asset_tag          (continuous, 6 digits)
    CASE-0042      container.code     (continuous, 4 digits)
    LOAN-2026-0033 loan.code          (year-scoped, 4 digits)
    PICK-2026-0017 picklist.code      (year-scoped, 4 digits)

Codes come from :class:`core.models.CodeSequence` counters, never from
``max(existing)``, so deleting a row never frees its number for reuse.
"""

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
