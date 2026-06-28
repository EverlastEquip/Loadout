"""Bulk-type stock operations + asset clone/history (MS11 §2/§3/§9)."""

from datetime import datetime, time

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from assets.models import Asset, AssetEvent, CustomFieldValue, StockAdjustment
from core.enums import AssetEventKind, Status, TrackingMode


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


def clone_asset(source, *, created_by=""):
    """Create a new unit pre-filled from an existing one (MS11 §3.4).

    Copies type, placement, purchase/warranty info, notes and custom field
    values. Serial number and history start blank; a fresh barcode is generated.
    """
    clone = Asset.objects.create(
        asset_type=source.asset_type,
        location=source.location,
        spot=source.spot,
        status=Status.AVAILABLE,
        purchase_date=source.purchase_date,
        purchase_price=source.purchase_price,
        supplier=source.supplier,
        warranty_until=source.warranty_until,
        notes=source.notes,
    )
    for value in source.custom_field_values.all():
        CustomFieldValue.objects.create(
            definition=value.definition, asset=clone, value=value.value
        )
    AssetEvent.objects.create(
        asset=clone,
        kind=AssetEventKind.CLONE,
        description=f"Klonet fra {source.number}",
        created_by=created_by,
    )
    return clone


def asset_history(asset):
    """Merge events + fault reports + service records into a timeline (§3.3)."""
    items = []
    for event in asset.events.all():
        items.append({
            "timestamp": event.created_at,
            "type": event.get_kind_display(),
            "description": event.description,
        })
    for fault in asset.fault_reports.all():
        items.append({
            "timestamp": fault.reported_at,
            "type": "Fejlmelding",
            "description": fault.description,
        })
    for record in asset.service_records.all():
        ts = timezone.make_aware(datetime.combine(record.date, time.min))
        items.append({
            "timestamp": ts,
            "type": f"Service ({record.get_record_type_display()})",
            "description": record.description,
        })
    items.sort(key=lambda i: i["timestamp"], reverse=True)
    return items
