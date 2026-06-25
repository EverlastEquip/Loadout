"""Bulk-type stock operations (MS11 §2/§9)."""

from django.core.exceptions import ValidationError
from django.db import transaction

from assets.models import StockAdjustment
from core.enums import TrackingMode


def apply_stock_adjustment(asset_type, *, delta, reason, note="", created_by=""):
    """Adjust a bulk type's quantity and log the change (buy-in/scrap/correction).

    Returns the created StockAdjustment. Raises ValidationError for a
    non-bulk type or an adjustment that would drive the total negative.
    """
    if asset_type.tracking_mode != TrackingMode.BULK:
        raise ValidationError("Lagerregulering gælder kun for bulk-typer.")
    with transaction.atomic():
        new_total = asset_type.quantity_total + delta
        if new_total < 0:
            raise ValidationError("Reguleringen ville give et negativt antal.")
        asset_type.quantity_total = new_total
        asset_type.save(update_fields=["quantity_total"])
        return StockAdjustment.objects.create(
            asset_type=asset_type,
            delta=delta,
            reason=reason,
            note=note,
            quantity_after=new_total,
            created_by=created_by,
        )
