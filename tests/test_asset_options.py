"""MS11 slice 8: asset options — photo, files, history, clone, warranty (§3)."""

import json

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from assets.models import (
    Asset,
    AssetEvent,
    AssetType,
    CustomFieldDefinition,
    CustomFieldValue,
)
from core.enums import AssetEventKind, CustomFieldAppliesTo, CustomFieldType, Status
from service.services import report_fault

pytestmark = pytest.mark.django_db


@pytest.fixture
def client_auth(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = str(tmp_path)
    return settings


def test_warranty_fields_patch(client_auth):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = client_auth.patch(
        f"/api/assets/{asset.pk}/",
        data=json.dumps({"supplier": "PCE A/S", "warranty_until": "2028-01-01"}),
        content_type="application/json",
    )
    assert resp.status_code == 200
    asset.refresh_from_db()
    assert asset.supplier == "PCE A/S"
    assert str(asset.warranty_until) == "2028-01-01"


def test_clone_creates_fresh_unit(client_auth):
    at = AssetType.objects.create(name="Tavle")
    source = Asset.objects.create(asset_type=at, serial_number="SN-1", supplier="PCE")
    definition = CustomFieldDefinition.objects.create(
        name="Mærke", field_type=CustomFieldType.TEXT, applies_to=CustomFieldAppliesTo.ASSET
    )
    CustomFieldValue.objects.create(definition=definition, asset=source, value="ABB")

    resp = client_auth.post(f"/api/assets/{source.pk}/clone/")
    assert resp.status_code == 201
    body = resp.json()
    clone = Asset.objects.get(pk=body["id"])
    assert clone.pk != source.pk
    assert clone.number != source.number       # fresh barcode
    assert clone.serial_number == ""           # blank serial
    assert clone.supplier == "PCE"             # copied warranty/purchase info
    assert clone.custom_field_values.get(definition=definition).value == "ABB"
    assert clone.events.filter(kind=AssetEventKind.CLONE).exists()
    assert not clone.events.filter(kind=AssetEventKind.STATUS_CHANGE).exists()  # blank history


def test_history_timeline_merges_events_and_records(client_auth):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)  # logs 'created'
    report_fault(asset, reported_by="MML", description="Brummer")  # status change + fault

    resp = client_auth.get(f"/api/assets/{asset.pk}/history/")
    assert resp.status_code == 200
    history = resp.json()
    types = [h["type"] for h in history]
    assert "Oprettet" in types
    assert "Statusændring" in types
    assert "Fejlmelding" in types


def test_status_and_move_events_logged():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at, status=Status.AVAILABLE)
    asset.status = Status.FAULTY
    asset.save()
    assert asset.events.filter(kind=AssetEventKind.STATUS_CHANGE).count() == 1

    from locations.models import Location

    loc = Location.objects.create(name="Værksted")
    asset.location = loc
    asset.save()
    assert asset.events.filter(kind=AssetEventKind.MOVE).count() == 1


PNG_1PX = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06"
    b"\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00"
    b"\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def test_image_upload(client_auth, media):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    img = SimpleUploadedFile("x.png", PNG_1PX, content_type="image/png")
    resp = client_auth.post(f"/api/assets/{asset.pk}/images/", {"image": img, "caption": "front"})
    assert resp.status_code == 201
    assert asset.images.count() == 1


def test_attachment_upload(client_auth, media):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    doc = SimpleUploadedFile("manual.txt", b"hello", content_type="text/plain")
    resp = client_auth.post(f"/api/assets/{asset.pk}/attachments/", {"file": doc})
    assert resp.status_code == 201
    assert asset.attachments.count() == 1
    assert asset.attachments.first().name == "manual.txt"
