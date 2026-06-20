"""Resolve a prefixed code back to its entity (spec §5.10, §7.3).

The QR/label scheme is host-independent: every code carries a prefix, so the
resolver dispatches purely on that prefix without scanning every table.
"""

from django.apps import apps

# prefix -> (app_label, model_name, lookup_field)
PREFIX_MAP = {
    "AST": ("assets", "Asset", "asset_tag"),
    "CASE": ("containers", "Container", "code"),
    "LOAN": ("loans", "Loan", "code"),
    "PICK": ("documents", "PickList", "code"),
}


def resolve_code(code):
    """Return the entity for a code, or None if the code is unknown.

    Codes are normalised to upper case so manually typed lookups still match
    the stored (upper-case) values.
    """
    if not code:
        return None
    code = code.strip().upper()
    prefix = code.split("-", 1)[0]
    entry = PREFIX_MAP.get(prefix)
    if entry is None:
        return None
    app_label, model_name, field = entry
    model = apps.get_model(app_label, model_name)
    return model.objects.filter(**{field: code}).first()
