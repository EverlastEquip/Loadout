"""MS11 slice 6: edit flows with state guards (§6, §12)."""

import json

import pytest

from assets.models import Asset, AssetType
from containers.models import Container, PackListItem
from core.enums import (
    ContainerKind,
    LoanKind,
    LoanStatus,
    PickListKind,
    PickListStatus,
)
from documents.models import PickList
from loans.models import Loan, LoanLine

pytestmark = pytest.mark.django_db


@pytest.fixture
def client_auth(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


def _patch(client, url, body):
    return client.patch(url, data=json.dumps(body), content_type="application/json")


# --- loans ----------------------------------------------------------------


def test_reserved_loan_can_edit_lines_and_fields(client_auth):
    at = AssetType.objects.create(name="Tavle")
    a1 = Asset.objects.create(asset_type=at)
    loan = Loan.objects.create(kind=LoanKind.INTERNAL)
    LoanLine.objects.create(loan=loan, asset=a1)

    resp = _patch(client_auth, f"/api/loans/{loan.pk}/", {
        "job_reference": "Festival",
        "lines": [{"asset_type": at.pk, "quantity": 2}],
    })
    assert resp.status_code == 200
    loan.refresh_from_db()
    assert loan.job_reference == "Festival"
    assert loan.lines.count() == 1
    assert loan.lines.first().asset_type_id == at.pk


def test_out_loan_cannot_change_lines(client_auth):
    at = AssetType.objects.create(name="Tavle")
    loan = Loan.objects.create(kind=LoanKind.INTERNAL, status=LoanStatus.OUT)
    resp = _patch(client_auth, f"/api/loans/{loan.pk}/", {"lines": []})
    assert resp.status_code == 400
    # But notes are fine.
    assert _patch(client_auth, f"/api/loans/{loan.pk}/", {"notes": "ok"}).status_code == 200


def test_returned_loan_notes_only(client_auth):
    loan = Loan.objects.create(kind=LoanKind.INTERNAL, status=LoanStatus.RETURNED)
    assert _patch(client_auth, f"/api/loans/{loan.pk}/", {"notes": "x"}).status_code == 200
    assert _patch(client_auth, f"/api/loans/{loan.pk}/", {"job_reference": "y"}).status_code == 400


# --- containers -----------------------------------------------------------


def test_container_editable_anytime(client_auth):
    case = Container.objects.create(name="Case 1", status="on_loan")
    resp = _patch(client_auth, f"/api/containers/{case.pk}/", {
        "name": "Lys-case", "kind": ContainerKind.FLIGHTCASE,
    })
    assert resp.status_code == 200
    case.refresh_from_db()
    assert case.name == "Lys-case"
    assert case.kind == ContainerKind.FLIGHTCASE


def test_packlist_item_crud(client_auth):
    at = AssetType.objects.create(name="Kabel")
    case = Container.objects.create(name="Case 1")
    # create
    resp = client_auth.post("/api/packlist-items/", data=json.dumps({
        "container": case.pk, "asset_type": at.pk, "quantity": 4,
    }), content_type="application/json")
    assert resp.status_code == 201
    item_id = resp.json()["id"]
    # update
    assert _patch(client_auth, f"/api/packlist-items/{item_id}/", {"quantity": 6}).status_code == 200
    assert PackListItem.objects.get(id=item_id).quantity == 6
    # delete
    assert client_auth.delete(f"/api/packlist-items/{item_id}/").status_code == 204


# --- pick lists -----------------------------------------------------------


def test_draft_picklist_editable(client_auth):
    pl = PickList.objects.create(kind=PickListKind.ADHOC, title="Gammel")
    resp = _patch(client_auth, f"/api/pick-lists/{pl.pk}/", {"title": "Ny titel"})
    assert resp.status_code == 200
    pl.refresh_from_db()
    assert pl.title == "Ny titel"


def test_completed_picklist_read_only(client_auth):
    pl = PickList.objects.create(
        kind=PickListKind.ADHOC, title="Færdig", status=PickListStatus.COMPLETED
    )
    resp = _patch(client_auth, f"/api/pick-lists/{pl.pk}/", {"title": "x"})
    assert resp.status_code == 400
