"""Model constraints and derived fields (spec §4)."""

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from assets.models import Asset, AssetType, Category
from containers.models import Container, PackListItem
from core.enums import Status
from locations.models import Location, Spot

pytestmark = pytest.mark.django_db


def test_asset_cannot_be_in_container_and_location():
    at = AssetType.objects.create(name="Tavle")
    loc = Location.objects.create(name="Værksted")
    case = Container.objects.create(name="Case 1")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            Asset.objects.create(asset_type=at, location=loc, container=case)


def test_asset_clean_rejects_spot_without_location():
    at = AssetType.objects.create(name="Tavle")
    loc = Location.objects.create(name="Værksted")
    spot = Spot.objects.create(location=loc, name="Reol 1")
    asset = Asset(asset_type=at, spot=spot)  # no location
    with pytest.raises(ValidationError):
        asset.clean()


def test_asset_clean_rejects_spot_from_other_location():
    at = AssetType.objects.create(name="Tavle")
    loc1 = Location.objects.create(name="Værksted")
    loc2 = Location.objects.create(name="Lager")
    spot = Spot.objects.create(location=loc2, name="Reol 1")
    asset = Asset(asset_type=at, location=loc1, spot=spot)
    with pytest.raises(ValidationError):
        asset.clean()


def test_effective_location_follows_container():
    at = AssetType.objects.create(name="Tavle")
    loc = Location.objects.create(name="Værksted")
    case = Container.objects.create(name="Case 1", location=loc)
    asset = Asset.objects.create(asset_type=at, container=case)
    assert asset.effective_location == loc


def test_assettype_counts():
    at = AssetType.objects.create(name="Tavle")
    Asset.objects.create(asset_type=at, status=Status.AVAILABLE)
    Asset.objects.create(asset_type=at, status=Status.AVAILABLE)
    Asset.objects.create(asset_type=at, status=Status.ON_LOAN)
    Asset.objects.create(asset_type=at, status=Status.RETIRED)
    assert at.available_count == 2
    # unit_count excludes retired units.
    assert at.unit_count == 3


def test_category_single_level_nesting():
    root = Category.objects.create(name="Strøm")
    child = Category.objects.create(name="Kabler", parent=root)
    grandchild = Category(name="Dybt", parent=child)
    with pytest.raises(ValidationError):
        grandchild.clean()


def test_packlistitem_requires_type_xor_asset():
    case = Container.objects.create(name="Case 1")
    with pytest.raises(IntegrityError):
        with transaction.atomic():
            PackListItem.objects.create(container=case)  # neither set


def test_container_and_asset_get_codes_on_create():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    case = Container.objects.create(name="Case 1")
    assert asset.asset_tag.startswith("AST-")
    assert case.code.startswith("CASE-")
