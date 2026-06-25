"""MS11 slice 1: tracking mode + bulk stock + adjustment log (§9, §12)."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from assets.models import (
    Asset,
    AssetType,
    CustomFieldDefinition,
    CustomFieldValue,
    StockAdjustment,
)
from assets.services import apply_stock_adjustment
from core.enums import (
    CustomFieldAppliesTo,
    CustomFieldType,
    StockAdjustmentReason,
    TrackingMode,
)

pytestmark = pytest.mark.django_db


def _bulk(name="10m 3G1.5 kabel", qty=0):
    return AssetType.objects.create(
        name=name, tracking_mode=TrackingMode.BULK, quantity_total=qty
    )


def test_bulk_type_has_no_units():
    bulk = _bulk(qty=100)
    assert bulk.is_bulk
    assert bulk.assets.count() == 0
    assert bulk.quantity_total == 100


def test_buy_in_increases_and_logs():
    bulk = _bulk(qty=10)
    adj = apply_stock_adjustment(
        bulk, delta=40, reason=StockAdjustmentReason.BUY_IN, note="Indkøb", created_by="mml"
    )
    bulk.refresh_from_db()
    assert bulk.quantity_total == 50
    assert adj.quantity_after == 50
    assert StockAdjustment.objects.filter(asset_type=bulk).count() == 1


def test_scrap_decreases():
    bulk = _bulk(qty=10)
    apply_stock_adjustment(bulk, delta=-3, reason=StockAdjustmentReason.SCRAP)
    bulk.refresh_from_db()
    assert bulk.quantity_total == 7


def test_adjustment_cannot_go_negative():
    bulk = _bulk(qty=5)
    with pytest.raises(ValidationError):
        apply_stock_adjustment(bulk, delta=-10, reason=StockAdjustmentReason.CORRECTION)
    bulk.refresh_from_db()
    assert bulk.quantity_total == 5  # unchanged


def test_adjustment_rejected_for_serialized_type():
    serialized = AssetType.objects.create(name="Tavle")  # default serialized
    with pytest.raises(ValidationError):
        apply_stock_adjustment(serialized, delta=5, reason=StockAdjustmentReason.BUY_IN)


def test_quantity_available_derives():
    bulk = _bulk(qty=100)
    # No loans yet (slice 4 wires quantity_on_loan); available == total.
    assert bulk.quantity_on_loan == 0
    assert bulk.quantity_available == 100


def test_type_with_units_cannot_become_bulk():
    serialized = AssetType.objects.create(name="Tavle")
    Asset.objects.create(asset_type=serialized)
    serialized.tracking_mode = TrackingMode.BULK
    with pytest.raises(ValidationError):
        serialized.clean()


def test_custom_value_can_target_asset_type():
    bulk = _bulk()
    definition = CustomFieldDefinition.objects.create(
        name="Tværsnit", field_type=CustomFieldType.TEXT,
        applies_to=CustomFieldAppliesTo.ASSET_TYPE, target_asset_type=bulk,
    )
    value = CustomFieldValue.objects.create(definition=definition, asset_type=bulk, value="1.5")
    assert value.python_value == "1.5"


def test_custom_value_requires_exactly_one_owner():
    bulk = _bulk()
    definition = CustomFieldDefinition.objects.create(
        name="X", field_type=CustomFieldType.TEXT, applies_to=CustomFieldAppliesTo.ASSET_TYPE,
        target_asset_type=bulk,
    )
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    # Two owners set -> constraint violation.
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            CustomFieldValue.objects.create(
                definition=definition, asset=asset, asset_type=bulk, value="x"
            )


def test_admin_adjust_stock_action(client, django_user_model):
    django_user_model.objects.create_superuser(username="admin", password="pw")
    client.login(username="admin", password="pw")
    bulk = _bulk(qty=20)
    resp = client.post(
        "/admin/assets/assettype/",
        {
            "action": "adjust_stock",
            "_selected_action": [str(bulk.pk)],
            "apply": "1",
            "delta": "30",
            "reason": StockAdjustmentReason.BUY_IN,
            "note": "Levering",
        },
        follow=True,
    )
    assert resp.status_code == 200
    bulk.refresh_from_db()
    assert bulk.quantity_total == 50
