"""Backfill numeric barcodes for existing rows (MS11 §8).

Assigns banded numeric codes to every existing Asset, Container, Loan, PickList
and bulk AssetType, and advances the per-band CodeSequence counters so codes
issued after this migration continue without collision.
"""

from django.conf import settings
from django.db import migrations


def backfill_numbers(apps, schema_editor):
    CodeSequence = apps.get_model("core", "CodeSequence")
    bands = settings.BARCODE_BANDS

    def assign(model, band, extra_filter=None):
        base = bands[band]
        seq, _ = CodeSequence.objects.get_or_create(
            key=f"NUM-{band}", defaults={"value": 0}
        )
        n = seq.value
        qs = model.objects.filter(number__isnull=True)
        if extra_filter:
            qs = qs.filter(**extra_filter)
        for obj in qs.order_by("id"):
            n += 1
            obj.number = base + n
            obj.save(update_fields=["number"])
        seq.value = n
        seq.save(update_fields=["value"])

    assign(apps.get_model("assets", "Asset"), "asset")
    assign(apps.get_model("containers", "Container"), "container")
    assign(apps.get_model("loans", "Loan"), "loan")
    assign(apps.get_model("documents", "PickList"), "picklist")
    assign(apps.get_model("assets", "AssetType"), "bulk_type", {"tracking_mode": "bulk"})


def noop(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ("assets", "0004_asset_number_alter_asset_asset_tag"),
        ("containers", "0002_container_number_alter_container_code"),
        ("loans", "0002_loan_number_alter_loan_code"),
        ("documents", "0002_picklist_number_alter_picklist_code"),
        ("core", "0001_initial"),
    ]

    operations = [
        migrations.RunPython(backfill_numbers, noop),
    ]
