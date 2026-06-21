"""MS9.5 sub-milestone 2: API resources and custom actions (addendum §3, §7)."""

import json

import pytest

from assets.models import Asset, AssetType, CustomFieldDefinition, CustomFieldValue
from containers.models import Container, PackListItem
from core.enums import CustomFieldAppliesTo, CustomFieldType, LoanKind, Status
from loans.models import Loan, LoanLine
from service.models import FaultReport

pytestmark = pytest.mark.django_db


@pytest.fixture
def client_auth(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


def _post(client, url, payload):
    return client.post(url, data=json.dumps(payload), content_type="application/json")


def _patch(client, url, payload):
    return client.patch(url, data=json.dumps(payload), content_type="application/json")


# --- gating + pagination + filtering -------------------------------------


def test_list_endpoints_require_auth(client):
    for url in ["/api/assets/", "/api/asset-types/", "/api/loans/", "/api/containers/"]:
        assert client.get(url).status_code == 403


def test_assets_paginated_and_filterable(client_auth):
    at = AssetType.objects.create(name="Tavle")
    Asset.objects.create(asset_type=at, status=Status.AVAILABLE)
    Asset.objects.create(asset_type=at, status=Status.FAULTY)

    resp = client_auth.get("/api/assets/")
    body = resp.json()
    assert "results" in body and "count" in body  # pagination
    assert body["count"] == 2

    filtered = client_auth.get("/api/assets/?status=faulty").json()
    assert filtered["count"] == 1


def test_asset_type_counts_exposed(client_auth):
    at = AssetType.objects.create(name="Tavle")
    Asset.objects.create(asset_type=at, status=Status.AVAILABLE)
    Asset.objects.create(asset_type=at, status=Status.ON_LOAN)
    row = client_auth.get(f"/api/asset-types/{at.pk}/").json()
    assert row["unit_count"] == 2
    assert row["available_count"] == 1
    assert row["on_loan_count"] == 1


# --- asset update incl. custom values ------------------------------------


def test_asset_patch_updates_fields_and_custom_values(client_auth):
    at = AssetType.objects.create(name="DMX-kabel")
    asset = Asset.objects.create(asset_type=at)
    definition = CustomFieldDefinition.objects.create(
        name="Længde", field_type=CustomFieldType.NUMBER,
        applies_to=CustomFieldAppliesTo.ASSET,
    )
    resp = _patch(
        client_auth,
        f"/api/assets/{asset.pk}/",
        {"notes": "ny note", "custom_values_input": [{"definition": definition.pk, "value": "30"}]},
    )
    assert resp.status_code == 200
    asset.refresh_from_db()
    assert asset.notes == "ny note"
    assert CustomFieldValue.objects.get(asset=asset, definition=definition).value == "30"


def test_asset_patch_rejects_invalid_custom_value(client_auth):
    at = AssetType.objects.create(name="DMX-kabel")
    asset = Asset.objects.create(asset_type=at)
    definition = CustomFieldDefinition.objects.create(
        name="Længde", field_type=CustomFieldType.NUMBER,
        applies_to=CustomFieldAppliesTo.ASSET,
    )
    resp = _patch(
        client_auth,
        f"/api/assets/{asset.pk}/",
        {"custom_values_input": [{"definition": definition.pk, "value": "ikke-tal"}]},
    )
    assert resp.status_code == 400


# --- fault / service actions ---------------------------------------------


def test_report_fault_action(client_auth):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = _post(
        client_auth,
        f"/api/assets/{asset.pk}/report-fault/",
        {"description": "Brummer", "severity": "high"},
    )
    assert resp.status_code == 201
    asset.refresh_from_db()
    assert asset.status == Status.FAULTY


def test_resolve_fault_action(client_auth):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    fault = FaultReport.objects.create(asset=asset, reported_by="x", description="y")
    resp = _post(
        client_auth, f"/api/fault-reports/{fault.pk}/resolve/", {"return_to": "available"}
    )
    assert resp.status_code == 200
    asset.refresh_from_db()
    assert asset.status == Status.AVAILABLE


def test_log_service_action(client_auth):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = _post(
        client_auth,
        f"/api/assets/{asset.pk}/log-service/",
        {"date": "2026-01-10", "record_type": "repair", "description": "fix", "performed_by": "MML"},
    )
    assert resp.status_code == 201
    assert asset.service_records.count() == 1


# --- containers: pack + missing ------------------------------------------


def test_container_pack_and_detail_missing(client_auth):
    at = AssetType.objects.create(name="DMX-kabel")
    case = Container.objects.create(name="Lys-case 1")
    PackListItem.objects.create(container=case, asset_type=at, quantity=2)
    asset = Asset.objects.create(asset_type=at)

    resp = _post(client_auth, f"/api/containers/{case.pk}/pack/", {"asset_ids": [asset.pk]})
    assert resp.status_code == 200
    asset.refresh_from_db()
    assert asset.container_id == case.id

    detail = client_auth.get(f"/api/containers/{case.pk}/").json()
    assert detail["packlist"]["missing_count"] == 1
    assert len(detail["contents"]) == 1


# --- loans: create + check-out + return ----------------------------------


def test_loan_create_checkout_return(client_auth):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)

    created = _post(
        client_auth, "/api/loans/", {"kind": LoanKind.INTERNAL, "lines": [{"asset": asset.pk}]}
    )
    assert created.status_code == 201
    loan_id = created.json()["id"]
    assert Loan.objects.get(pk=loan_id).lines.count() == 1

    out = _post(client_auth, f"/api/loans/{loan_id}/check-out/", {})
    assert out.status_code == 200
    asset.refresh_from_db()
    assert asset.status == Status.ON_LOAN

    ret = _post(client_auth, f"/api/loans/{loan_id}/return/", {})
    assert ret.status_code == 200
    asset.refresh_from_db()
    assert asset.status == Status.AVAILABLE


def test_loan_checkout_twice_is_400(client_auth):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    loan = Loan.objects.create(kind=LoanKind.INTERNAL)
    LoanLine.objects.create(loan=loan, asset=asset)
    _post(client_auth, f"/api/loans/{loan.pk}/check-out/", {})
    again = _post(client_auth, f"/api/loans/{loan.pk}/check-out/", {})
    assert again.status_code == 400


# --- pick lists + resolve -------------------------------------------------


def test_picklist_create_from_container_and_mark_picked(client_auth):
    at = AssetType.objects.create(name="Tavle")
    case = Container.objects.create(name="Case 1")
    PackListItem.objects.create(container=case, asset_type=at, quantity=1)

    created = _post(client_auth, "/api/pick-lists/", {"from_container": case.pk})
    assert created.status_code == 201
    pl = created.json()
    assert pl["code"].startswith("PICK-")
    assert len(pl["lines"]) == 1

    marked = _post(client_auth, f"/api/pick-lists/{pl['id']}/mark-picked/", {})
    assert marked.status_code == 200
    assert all(line["picked"] for line in marked.json()["lines"])


def test_custom_fields_filter_by_applies_to(client_auth):
    CustomFieldDefinition.objects.create(
        name="A", field_type=CustomFieldType.TEXT, applies_to=CustomFieldAppliesTo.CONTAINER
    )
    CustomFieldDefinition.objects.create(
        name="B", field_type=CustomFieldType.TEXT, applies_to=CustomFieldAppliesTo.ASSET
    )
    resp = client_auth.get("/api/custom-fields/?applies_to=container").json()
    assert resp["count"] == 1
    assert resp["results"][0]["name"] == "A"


def test_resolve_endpoint(client_auth):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = client_auth.get(f"/api/resolve/{asset.asset_tag}/")
    assert resp.status_code == 200
    body = resp.json()
    assert body["type"] == "asset"
    assert body["id"] == asset.pk
    assert body["url"] == asset.get_absolute_url()


def test_resolve_unknown_is_404(client_auth):
    assert client_auth.get("/api/resolve/AST-000999/").status_code == 404
