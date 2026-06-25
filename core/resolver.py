"""Resolve a code back to its entity (spec §5.10, §7.3; MS11 §8).

Two code shapes are accepted:
- **Numeric** (the MS11 barcode): routed by which band the number falls in
  (settings.BARCODE_BANDS), then looked up by the ``number`` field.
- **Prefixed** legacy codes (AST-/CASE-/LOAN-/PICK-): still resolve so
  previously printed labels keep working (back-compat).
"""

from django.apps import apps

from core.codes import band_for_number

# prefix -> (app_label, model_name, lookup_field) for legacy codes.
PREFIX_MAP = {
    "AST": ("assets", "Asset", "asset_tag"),
    "CASE": ("containers", "Container", "code"),
    "LOAN": ("loans", "Loan", "code"),
    "PICK": ("documents", "PickList", "code"),
}

# numeric band -> (app_label, model_name, lookup_field).
BAND_MAP = {
    "asset": ("assets", "Asset", "number"),
    "container": ("containers", "Container", "number"),
    "loan": ("loans", "Loan", "number"),
    "picklist": ("documents", "PickList", "number"),
    "bulk_type": ("assets", "AssetType", "number"),
}


def _lookup(entry, value):
    app_label, model_name, field = entry
    model = apps.get_model(app_label, model_name)
    return model.objects.filter(**{field: value}).first()


def resolve_code(code):
    """Return the entity for a code, or None if it is unknown."""
    if not code:
        return None
    code = code.strip().upper()

    # Numeric barcode -> band routing.
    if code.isdigit():
        band = band_for_number(int(code))
        entry = BAND_MAP.get(band) if band else None
        return _lookup(entry, int(code)) if entry else None

    # Legacy prefixed code.
    prefix = code.split("-", 1)[0]
    entry = PREFIX_MAP.get(prefix)
    return _lookup(entry, code) if entry else None
