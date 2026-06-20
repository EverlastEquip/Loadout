"""CSV export for assets, types, containers, loans (spec §8).

Uses the stdlib ``csv`` module and writes a UTF-8 **BOM** first, so Excel on
Danish Windows detects the encoding and shows æ/ø/å correctly. Custom field
columns are included where applicable (assets and containers).
"""

import csv

from django.http import HttpResponse

from assets.models import CustomFieldDefinition
from core.enums import CustomFieldAppliesTo


def _csv_response(filename):
    """A streaming-friendly CSV HttpResponse with a UTF-8 BOM prefix."""
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    response.write("﻿")  # UTF-8 BOM (EF BB BF) for Excel
    return response


def _custom_defs(*applies_to):
    return list(
        CustomFieldDefinition.objects.filter(applies_to__in=applies_to).order_by("name")
    )


def _values_by_def(obj):
    """Map definition_id -> stored value for an asset/container."""
    return {v.definition_id: v.value for v in obj.custom_field_values.all()}


def export_assets(queryset):
    queryset = queryset.select_related(
        "asset_type", "location", "spot", "container"
    ).prefetch_related("custom_field_values")
    defs = _custom_defs(CustomFieldAppliesTo.ASSET, CustomFieldAppliesTo.ASSET_TYPE)

    response = _csv_response("assets.csv")
    writer = csv.writer(response)
    header = [
        "asset_tag", "type", "status", "location", "spot", "container",
        "serial_number", "purchase_date", "purchase_price", "notes", "created_at",
    ] + [d.name for d in defs]
    writer.writerow(header)

    for asset in queryset:
        values = _values_by_def(asset)
        writer.writerow(
            [
                asset.asset_tag,
                asset.asset_type.name,
                asset.get_status_display(),
                asset.location.name if asset.location else "",
                asset.spot.name if asset.spot else "",
                asset.container.code if asset.container else "",
                asset.serial_number,
                asset.purchase_date or "",
                asset.purchase_price if asset.purchase_price is not None else "",
                asset.notes,
                asset.created_at.isoformat(),
            ]
            + [values.get(d.id, "") for d in defs]
        )
    return response


def export_asset_types(queryset):
    queryset = queryset.select_related("category")
    response = _csv_response("asset_types.csv")
    writer = csv.writer(response)
    writer.writerow(
        ["name", "category", "manufacturer", "model_number", "unit_count",
         "available_count", "description"]
    )
    for at in queryset:
        writer.writerow(
            [
                at.name,
                at.category.name if at.category else "",
                at.manufacturer,
                at.model_number,
                at.unit_count,
                at.available_count,
                at.description,
            ]
        )
    return response


def export_containers(queryset):
    queryset = queryset.select_related("location", "spot").prefetch_related(
        "assets", "custom_field_values"
    )
    defs = _custom_defs(CustomFieldAppliesTo.CONTAINER)

    response = _csv_response("containers.csv")
    writer = csv.writer(response)
    header = [
        "code", "name", "kind", "status", "location", "spot", "item_count", "notes",
    ] + [d.name for d in defs]
    writer.writerow(header)

    for container in queryset:
        values = _values_by_def(container)
        writer.writerow(
            [
                container.code,
                container.name,
                container.get_kind_display(),
                container.get_status_display(),
                container.location.name if container.location else "",
                container.spot.name if container.spot else "",
                container.assets.count(),
                container.notes,
            ]
            + [values.get(d.id, "") for d in defs]
        )
    return response


def export_loans(queryset):
    queryset = queryset.select_related("customer").prefetch_related("lines")
    response = _csv_response("loans.csv")
    writer = csv.writer(response)
    writer.writerow(
        ["code", "kind", "status", "customer", "job_reference",
         "checked_out_at", "due_at", "returned_at", "overdue", "line_count"]
    )
    for loan in queryset:
        writer.writerow(
            [
                loan.code,
                loan.get_kind_display(),
                loan.get_status_display(),
                loan.customer.name if loan.customer else "",
                loan.job_reference,
                loan.checked_out_at.isoformat() if loan.checked_out_at else "",
                loan.due_at.isoformat() if loan.due_at else "",
                loan.returned_at.isoformat() if loan.returned_at else "",
                "ja" if loan.is_overdue else "nej",
                loan.lines.count(),
            ]
        )
    return response
