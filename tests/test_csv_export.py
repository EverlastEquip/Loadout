"""Milestone 9: CSV export — columns, custom fields, UTF-8 BOM (spec §8, §12)."""

import csv
import io

import pytest

from assets.models import Asset, AssetType, CustomFieldDefinition, CustomFieldValue
from containers.models import Container
from core.enums import CustomFieldAppliesTo, CustomFieldType, LoanKind
from documents.csv_export import (
    export_asset_types,
    export_assets,
    export_containers,
    export_loans,
)
from loans.models import Customer, Loan, LoanLine

pytestmark = pytest.mark.django_db


def _decode(response):
    """Decode an export response body the way Excel would (utf-8-sig)."""
    return response.content.decode("utf-8-sig")


def _rows(response):
    return list(csv.reader(io.StringIO(_decode(response))))


def test_export_starts_with_utf8_bom():
    AssetType.objects.create(name="Tavle")
    response = export_asset_types(AssetType.objects.all())
    # Raw bytes begin with the UTF-8 BOM (EF BB BF) for Excel on Danish Windows.
    assert response.content[:3] == b"\xef\xbb\xbf"


def test_export_assets_columns_and_danish_chars():
    at = AssetType.objects.create(name="Bæltekasse")
    Asset.objects.create(asset_type=at, serial_number="SN-Ø1")
    rows = _rows(export_assets(Asset.objects.all()))
    header = rows[0]
    assert header[:3] == ["asset_tag", "type", "status"]
    # Danish characters survive the round-trip.
    assert any("Bæltekasse" in cell for cell in rows[1])
    assert any("SN-Ø1" in cell for cell in rows[1])


def test_export_assets_includes_custom_field_columns():
    at = AssetType.objects.create(name="DMX-kabel")
    asset = Asset.objects.create(asset_type=at)
    definition = CustomFieldDefinition.objects.create(
        name="Kabellængde (m)",
        field_type=CustomFieldType.NUMBER,
        applies_to=CustomFieldAppliesTo.ASSET,
    )
    CustomFieldValue.objects.create(definition=definition, asset=asset, value="25")

    rows = _rows(export_assets(Asset.objects.all()))
    header = rows[0]
    assert "Kabellængde (m)" in header
    col = header.index("Kabellængde (m)")
    assert rows[1][col] == "25"


def test_export_containers_columns():
    Container.objects.create(name="Lys-case 1")
    rows = _rows(export_containers(Container.objects.all()))
    assert rows[0][:2] == ["code", "name"]
    assert len(rows) == 2


def test_export_loans_columns():
    customer = Customer.objects.create(name="Kunde A/S")
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    loan = Loan.objects.create(kind=LoanKind.RENTAL, customer=customer)
    LoanLine.objects.create(loan=loan, asset=asset)

    rows = _rows(export_loans(Loan.objects.all()))
    header = rows[0]
    assert "code" in header and "overdue" in header and "line_count" in header
    assert rows[1][header.index("customer")] == "Kunde A/S"
    assert rows[1][header.index("line_count")] == "1"


def test_export_endpoint_requires_login(client):
    resp = client.get("/export/assets.csv")
    assert resp.status_code == 302
    assert "/admin/login/" in resp["Location"]


def test_export_endpoint_returns_csv(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    AssetType.objects.create(name="Tavle")
    resp = client.get("/export/asset-types.csv")
    assert resp.status_code == 200
    assert resp["Content-Type"] == "text/csv; charset=utf-8"
    assert resp.content[:3] == b"\xef\xbb\xbf"


def test_admin_export_action(client, django_user_model):
    django_user_model.objects.create_superuser(username="admin", password="pw")
    client.login(username="admin", password="pw")
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = client.post(
        "/admin/assets/asset/",
        {"action": "export_csv", "_selected_action": [str(asset.pk)]},
    )
    assert resp.status_code == 200
    assert resp["Content-Type"] == "text/csv; charset=utf-8"
