"""Milestone 3: inventory, asset detail, and location views (spec §5)."""

from datetime import date

import pytest

from assets.models import Asset, AssetType
from containers.models import Container
from core.enums import Status
from locations.models import Location, Spot
from service.models import FaultReport, ServiceRecord

pytestmark = pytest.mark.django_db


@pytest.fixture
def auth_client(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


def test_views_require_login(client):
    for url in ["/inventory/", "/locations/"]:
        resp = client.get(url)
        assert resp.status_code == 302
        assert "/admin/login/" in resp["Location"]


def test_inventory_counts(auth_client):
    at = AssetType.objects.create(name="Byggestrømstavle 32A")
    Asset.objects.create(asset_type=at, status=Status.AVAILABLE)
    Asset.objects.create(asset_type=at, status=Status.AVAILABLE)
    Asset.objects.create(asset_type=at, status=Status.ON_LOAN)
    Asset.objects.create(asset_type=at, status=Status.FAULTY)
    Asset.objects.create(asset_type=at, status=Status.RETIRED)

    resp = auth_client.get("/inventory/")
    assert resp.status_code == 200
    row = next(t for t in resp.context["types"] if t.pk == at.pk)
    assert row.total == 4  # retired excluded
    assert row.available == 2
    assert row.on_loan == 1
    assert row.faulty == 1


def test_asset_detail_shows_history(auth_client):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    ServiceRecord.objects.create(
        asset=asset, date=date(2026, 1, 5), record_type="repair",
        description="Skiftede sikring", performed_by="MML",
    )
    FaultReport.objects.create(
        asset=asset, reported_by="MML", description="Brummer", severity="high",
    )

    resp = auth_client.get(f"/assets/{asset.pk}/")
    assert resp.status_code == 200
    body = resp.content.decode()
    assert "Skiftede sikring" in body
    assert "Brummer" in body


def test_assettype_detail_lists_units(auth_client):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = auth_client.get(f"/types/{at.pk}/")
    assert resp.status_code == 200
    assert asset.asset_tag in resp.content.decode()


def test_location_detail_lists_assets_and_containers(auth_client):
    loc = Location.objects.create(name="Værksted")
    spot = Spot.objects.create(location=loc, name="Reol 1")
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at, location=loc, spot=spot)
    container = Container.objects.create(name="Lys-case 1", location=loc)

    resp = auth_client.get(f"/locations/{loc.pk}/")
    assert resp.status_code == 200
    body = resp.content.decode()
    assert asset.asset_tag in body
    assert container.code in body
    assert "Reol 1" in body
