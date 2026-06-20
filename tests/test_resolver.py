"""Milestone 7: code resolver and QR generation (spec §5.10, §7.2, §12)."""

import pytest
from django.test import override_settings

from assets.models import Asset, AssetType
from containers.models import Container
from core.qr import make_qr_svg, qr_target
from core.resolver import resolve_code
from documents.models import PickList
from loans.models import Loan
from core.enums import LoanKind, PickListKind

pytestmark = pytest.mark.django_db


def test_resolve_code_dispatches_by_prefix():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    case = Container.objects.create(name="Case 1")
    loan = Loan.objects.create(kind=LoanKind.INTERNAL)
    pick = PickList.objects.create(kind=PickListKind.ADHOC, title="Test")

    assert resolve_code(asset.asset_tag) == asset
    assert resolve_code(case.code) == case
    assert resolve_code(loan.code) == loan
    assert resolve_code(pick.code) == pick


def test_resolve_code_normalises_case():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    assert resolve_code(asset.asset_tag.lower()) == asset


def test_resolve_unknown_code_returns_none():
    assert resolve_code("AST-999999") is None
    assert resolve_code("NOPE-1") is None
    assert resolve_code("") is None


@pytest.fixture
def auth_client(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


def test_resolver_route_redirects_to_entity(auth_client):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = auth_client.get(f"/r/{asset.asset_tag}/")
    assert resp.status_code == 302
    assert resp["Location"] == asset.get_absolute_url()


def test_resolver_route_404_on_unknown(auth_client):
    assert auth_client.get("/r/AST-000999/").status_code == 404


def test_resolver_requires_login(client):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = client.get(f"/r/{asset.asset_tag}/")
    assert resp.status_code == 302
    assert "/admin/login/" in resp["Location"]


@override_settings(BASE_URL="https://loadout.example.com")
def test_qr_target_with_base_url():
    assert qr_target("AST-000001") == "https://loadout.example.com/r/AST-000001"


@override_settings(BASE_URL="")
def test_qr_target_without_base_url_is_bare_code():
    assert qr_target("AST-000001") == "AST-000001"


def test_make_qr_svg_returns_svg():
    svg = make_qr_svg("AST-000001")
    assert "<svg" in svg
