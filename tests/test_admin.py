"""Admin smoke tests: key pages render and the bulk-add action works (spec §6)."""

import pytest

from assets.models import Asset, AssetType
from core.enums import Status

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin_client(client, django_user_model):
    django_user_model.objects.create_superuser(username="admin", password="pw")
    client.login(username="admin", password="pw")
    return client


@pytest.mark.parametrize(
    "url",
    [
        "/admin/",
        "/admin/assets/assettype/",
        "/admin/assets/asset/",
        "/admin/assets/asset/add/",
        "/admin/assets/customfielddefinition/",
        "/admin/containers/container/",
        "/admin/containers/container/add/",
        "/admin/loans/loan/",
        "/admin/documents/picklist/",
        "/admin/locations/location/",
    ],
)
def test_admin_pages_render(admin_client, url):
    assert admin_client.get(url).status_code == 200


def test_bulk_add_units_action(admin_client):
    asset_type = AssetType.objects.create(name="Byggestrømstavle 32A")

    # Step 1: choose the action -> intermediate page.
    resp = admin_client.post(
        "/admin/assets/assettype/",
        {"action": "add_units", "_selected_action": [str(asset_type.pk)]},
    )
    assert resp.status_code == 200
    assert b"Antal enheder" in resp.content

    # Step 2: submit the quantity -> assets created.
    resp = admin_client.post(
        "/admin/assets/assettype/",
        {
            "action": "add_units",
            "_selected_action": [str(asset_type.pk)],
            "apply": "1",
            "quantity": "5",
            "status": Status.AVAILABLE,
        },
        follow=True,
    )
    assert resp.status_code == 200
    units = Asset.objects.filter(asset_type=asset_type)
    assert units.count() == 5
    # Each got a unique generated tag.
    assert len({u.asset_tag for u in units}) == 5
