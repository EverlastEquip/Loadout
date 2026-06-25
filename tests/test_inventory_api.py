"""MS11 slice 3: inventory grouping, filters, bulk drill-in (§2, §12)."""

import json

import pytest

from assets.models import Asset, AssetType
from assets.services import apply_stock_adjustment
from core.enums import StockAdjustmentReason, Status, TrackingMode

pytestmark = pytest.mark.django_db


@pytest.fixture
def client_auth(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


@pytest.fixture
def data():
    serialized = AssetType.objects.create(name="Tavle 32A")
    Asset.objects.create(asset_type=serialized, status=Status.AVAILABLE)
    Asset.objects.create(asset_type=serialized, status=Status.ON_LOAN)
    bulk = AssetType.objects.create(
        name="Kabel 10m", tracking_mode=TrackingMode.BULK, quantity_total=100
    )
    empty_bulk = AssetType.objects.create(
        name="Tomt kabel", tracking_mode=TrackingMode.BULK, quantity_total=0
    )
    return dict(serialized=serialized, bulk=bulk, empty_bulk=empty_bulk)


def test_grouped_list_reports_both_modes(client_auth, data):
    rows = {r["name"]: r for r in client_auth.get("/api/asset-types/").json()["results"]}
    assert rows["Tavle 32A"]["tracking_mode"] == "serialized"
    assert rows["Tavle 32A"]["available_count"] == 1
    assert rows["Tavle 32A"]["unit_count"] == 2
    assert rows["Kabel 10m"]["tracking_mode"] == "bulk"
    assert rows["Kabel 10m"]["quantity_available"] == 100
    assert rows["Kabel 10m"]["quantity_total"] == 100


def test_filter_by_tracking_mode(client_auth, data):
    bulk = client_auth.get("/api/asset-types/?tracking_mode=bulk").json()
    names = {r["name"] for r in bulk["results"]}
    assert names == {"Kabel 10m", "Tomt kabel"}


def test_filter_by_availability(client_auth, data):
    avail = client_auth.get("/api/asset-types/?availability=available").json()
    names = {r["name"] for r in avail["results"]}
    assert "Tavle 32A" in names and "Kabel 10m" in names
    assert "Tomt kabel" not in names  # qty 0

    none = client_auth.get("/api/asset-types/?availability=none").json()
    none_names = {r["name"] for r in none["results"]}
    assert "Tomt kabel" in none_names


def test_bulk_detail_includes_log_and_custom_values(client_auth, data):
    apply_stock_adjustment(data["bulk"], delta=10, reason=StockAdjustmentReason.BUY_IN)
    body = client_auth.get(f"/api/asset-types/{data['bulk'].pk}/").json()
    assert "stock_adjustments" in body
    assert len(body["stock_adjustments"]) == 1
    assert body["quantity_total"] == 110


def test_adjust_stock_action(client_auth, data):
    resp = client_auth.post(
        f"/api/asset-types/{data['bulk'].pk}/adjust-stock/",
        data=json.dumps({"delta": -20, "reason": "scrap", "note": "skadet"}),
        content_type="application/json",
    )
    assert resp.status_code == 200
    assert resp.json()["quantity_total"] == 80


def test_adjust_stock_blocks_negative(client_auth, data):
    resp = client_auth.post(
        f"/api/asset-types/{data['empty_bulk'].pk}/adjust-stock/",
        data=json.dumps({"delta": -5, "reason": "scrap"}),
        content_type="application/json",
    )
    assert resp.status_code == 400


def test_flat_units_excludes_bulk(client_auth, data):
    # Bulk types have no Asset rows, so the flat list shows only serialized units.
    body = client_auth.get("/api/assets/").json()
    assert body["count"] == 2  # the two serialized units only


def test_categories_endpoint(client_auth):
    from assets.models import Category

    Category.objects.create(name="Strøm")
    body = client_auth.get("/api/categories/").json()
    assert body["count"] == 1
