"""Milestone 5: container packing and PackList comparison (spec §4.7, §5.5, §12)."""

import pytest

from assets.models import Asset, AssetType
from containers.models import Container, PackListItem
from containers.services import compare_packlist, pack_asset, unpack_asset
from core.enums import Status
from locations.models import Location, Spot

pytestmark = pytest.mark.django_db


@pytest.fixture
def setup():
    loc = Location.objects.create(name="Værksted")
    spot = Spot.objects.create(location=loc, name="Reol 1")
    cable = AssetType.objects.create(name="DMX-kabel")
    lamp = AssetType.objects.create(name="PAR64")
    case = Container.objects.create(name="Lys-case 1", location=loc)
    return dict(loc=loc, spot=spot, cable=cable, lamp=lamp, case=case)


def test_pack_asset_clears_location(setup):
    asset = Asset.objects.create(
        asset_type=setup["cable"], location=setup["loc"], spot=setup["spot"]
    )
    pack_asset(asset, setup["case"])
    asset.refresh_from_db()
    assert asset.container_id == setup["case"].id
    assert asset.location_id is None
    assert asset.spot_id is None
    # Effective location now follows the container.
    assert asset.effective_location == setup["loc"]


def test_unpack_asset(setup):
    asset = Asset.objects.create(asset_type=setup["cable"], container=setup["case"])
    unpack_asset(asset, location=setup["loc"], spot=setup["spot"])
    asset.refresh_from_db()
    assert asset.container_id is None
    assert asset.location_id == setup["loc"].id


def test_packlist_complete(setup):
    case = setup["case"]
    PackListItem.objects.create(container=case, asset_type=setup["cable"], quantity=2)
    Asset.objects.create(asset_type=setup["cable"], container=case)
    Asset.objects.create(asset_type=setup["cable"], container=case)

    comparison = compare_packlist(case)
    assert comparison.is_complete
    assert comparison.missing_count == 0


def test_packlist_missing_items_flagged(setup):
    case = setup["case"]
    PackListItem.objects.create(container=case, asset_type=setup["cable"], quantity=3)
    Asset.objects.create(asset_type=setup["cable"], container=case)  # only 1 of 3

    comparison = compare_packlist(case)
    assert not comparison.is_complete
    assert comparison.missing_count == 2
    line = comparison.lines[0]
    assert line.expected == 3
    assert line.present == 1
    assert line.missing == 2


def test_packlist_specific_unit_missing(setup):
    case = setup["case"]
    specific = Asset.objects.create(asset_type=setup["lamp"])  # not in case
    PackListItem.objects.create(container=case, asset=specific)

    comparison = compare_packlist(case)
    assert comparison.missing_count == 1
    assert comparison.lines[0].label == specific.asset_tag


def test_packlist_flags_extras(setup):
    case = setup["case"]
    PackListItem.objects.create(container=case, asset_type=setup["cable"], quantity=1)
    Asset.objects.create(asset_type=setup["cable"], container=case)
    extra = Asset.objects.create(asset_type=setup["lamp"], container=case)  # unexpected

    comparison = compare_packlist(case)
    assert comparison.is_complete  # the cable requirement is met
    assert extra in comparison.extras


# --- view + admin ---------------------------------------------------------


@pytest.fixture
def auth_client(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


def test_container_detail_view(auth_client, setup):
    case = setup["case"]
    PackListItem.objects.create(container=case, asset_type=setup["cable"], quantity=2)
    asset = Asset.objects.create(asset_type=setup["cable"], container=case)

    resp = auth_client.get(f"/containers/{case.pk}/")
    assert resp.status_code == 200
    body = resp.content.decode()
    assert asset.asset_tag in body
    assert "Mangler" in body  # 1 of 2 present


def test_admin_pack_action(setup, client, django_user_model):
    django_user_model.objects.create_superuser(username="admin", password="pw")
    client.login(username="admin", password="pw")
    asset = Asset.objects.create(asset_type=setup["cable"], location=setup["loc"])

    resp = client.post(
        "/admin/assets/asset/",
        {
            "action": "pack_action",
            "_selected_action": [str(asset.pk)],
            "apply": "1",
            "container": str(setup["case"].pk),
        },
        follow=True,
    )
    assert resp.status_code == 200
    asset.refresh_from_db()
    assert asset.container_id == setup["case"].id
    assert asset.location_id is None
