"""MS11 slice 2: numeric banded barcodes + resolver routing (§8, §12)."""

import pytest
from django.conf import settings

from assets.models import Asset, AssetType
from containers.models import Container
from core import codes
from core.barcode import code128_png_data_uri, code128_svg
from core.enums import LoanKind, PickListKind, TrackingMode
from core.resolver import resolve_code
from documents.models import PickList
from loans.models import Loan

pytestmark = pytest.mark.django_db


def test_band_routing():
    assert codes.band_for_number(1_500_000) == "asset"
    assert codes.band_for_number(2_000_000) == "container"
    assert codes.band_for_number(3_000_001) == "loan"
    assert codes.band_for_number(4_999_999) == "picklist"
    assert codes.band_for_number(5_000_005) == "bulk_type"
    assert codes.band_for_number(500_000) is None  # below all bands


def test_next_number_is_banded_and_increments():
    a = codes.next_number("asset")
    b = codes.next_number("asset")
    assert a >= settings.BARCODE_BANDS["asset"]
    assert b == a + 1
    # Different band, independent counter.
    c = codes.next_number("container")
    assert c >= settings.BARCODE_BANDS["container"]


def test_new_records_get_numbers_in_their_band():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    case = Container.objects.create(name="Case 1")
    loan = Loan.objects.create(kind=LoanKind.INTERNAL)
    pick = PickList.objects.create(kind=PickListKind.ADHOC, title="x")

    assert 1_000_000 <= asset.number < 2_000_000
    assert 2_000_000 <= case.number < 3_000_000
    assert 3_000_000 <= loan.number < 4_000_000
    assert 4_000_000 <= pick.number < 5_000_000


def test_bulk_type_gets_bin_number_serialized_does_not():
    bulk = AssetType.objects.create(name="Kabel", tracking_mode=TrackingMode.BULK)
    serialized = AssetType.objects.create(name="Tavle")
    assert bulk.number is not None and bulk.number >= 5_000_000
    assert serialized.number is None


def test_numbers_are_unique():
    at = AssetType.objects.create(name="Tavle")
    numbers = {Asset.objects.create(asset_type=at).number for _ in range(20)}
    assert len(numbers) == 20


def test_resolver_routes_numeric_codes():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    case = Container.objects.create(name="Case 1")
    assert resolve_code(str(asset.number)) == asset
    assert resolve_code(str(case.number)) == case


def test_resolver_still_accepts_legacy_prefixed_codes():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    # Old printed labels carry the prefixed code.
    assert resolve_code(asset.asset_tag) == asset
    assert resolve_code(asset.asset_tag.lower()) == asset


def test_resolver_unknown_numeric_is_none():
    assert resolve_code("1999999") is None  # asset band, no such asset
    assert resolve_code("999") is None       # below all bands


def test_code128_rendering():
    assert "<svg" in code128_svg(1_000_001)
    assert code128_png_data_uri(1_000_001).startswith("data:image/png;base64,")


@pytest.fixture
def auth_client(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


def test_api_resolve_numeric(auth_client):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = auth_client.get(f"/api/resolve/{asset.number}/")
    assert resp.status_code == 200
    assert resp.json()["id"] == asset.pk


def test_api_serializer_exposes_number(auth_client):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    body = auth_client.get(f"/api/assets/{asset.pk}/").json()
    assert body["number"] == asset.number
