"""Milestone 8: pick lists, content lists, labels, PDF (spec §7.1, §7.2).

Service and HTML-template tests run everywhere. The actual PDF-byte rendering
needs WeasyPrint's native libs, so those tests are guarded: they run in Docker/
CI (libs present) and skip on a bare Windows dev box.
"""

import pytest
from django.template.loader import render_to_string

from assets.models import Asset, AssetType
from containers.models import Container, PackListItem
from core.enums import LoanKind, PickListKind
from core.qr import make_qr_png_data_uri
from documents.models import PickList
from documents.pdf import weasyprint_available
from documents.services import (
    create_adhoc_picklist,
    create_container_packlist,
    create_loan_picklist,
)
from loans.models import Loan, LoanLine

pytestmark = pytest.mark.django_db

requires_weasyprint = pytest.mark.skipif(
    not weasyprint_available(), reason="WeasyPrint native libs not installed"
)
requires_no_weasyprint = pytest.mark.skipif(
    weasyprint_available(), reason="WeasyPrint is available here"
)


# --- pick list construction ----------------------------------------------


def test_create_container_packlist_copies_items():
    at = AssetType.objects.create(name="DMX-kabel")
    case = Container.objects.create(name="Lys-case 1")
    PackListItem.objects.create(container=case, asset_type=at, quantity=4)

    picklist = create_container_packlist(case, created_by="MML")
    assert picklist.kind == PickListKind.CONTAINER_PACKLIST
    assert picklist.linked_container == case
    assert picklist.code.startswith("PICK-")
    assert picklist.lines.count() == 1
    line = picklist.lines.first()
    assert line.asset_type == at
    assert line.quantity == 4


def test_create_loan_picklist_from_lines():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    case = Container.objects.create(name="Case 1")
    loan = Loan.objects.create(kind=LoanKind.INTERNAL)
    LoanLine.objects.create(loan=loan, asset=asset)
    LoanLine.objects.create(loan=loan, container=case)

    picklist = create_loan_picklist(loan)
    assert picklist.linked_loan == loan
    assert picklist.lines.count() == 2


def test_create_adhoc_picklist():
    picklist = create_adhoc_picklist("Til festival")
    assert picklist.kind == PickListKind.ADHOC
    assert picklist.code.startswith("PICK-")


# --- HTML template rendering (no WeasyPrint needed) -----------------------


def test_picklist_html_renders_with_qr_and_lines():
    at = AssetType.objects.create(name="DMX-kabel")
    case = Container.objects.create(name="Lys-case 1")
    PackListItem.objects.create(container=case, asset_type=at, quantity=2)
    picklist = create_container_packlist(case)

    html = render_to_string(
        "documents/pdf/picklist.html",
        {
            "picklist": picklist,
            "lines": picklist.lines.all(),
            "qr_data_uri": make_qr_png_data_uri(picklist.code),
        },
    )
    assert picklist.code in html
    assert "DMX-kabel" in html
    assert "Plukket" in html  # Danish header
    assert "data:image/png;base64," in html


def test_qr_png_data_uri_format():
    assert make_qr_png_data_uri("AST-000001").startswith("data:image/png;base64,")


# --- generate pick list views --------------------------------------------


@pytest.fixture
def auth_client(client, django_user_model):
    django_user_model.objects.create_user(username="op", password="pw")
    client.login(username="op", password="pw")
    return client


def test_container_packlist_create_view(auth_client):
    at = AssetType.objects.create(name="Tavle")
    case = Container.objects.create(name="Case 1")
    PackListItem.objects.create(container=case, asset_type=at, quantity=1)

    resp = auth_client.post(f"/containers/{case.pk}/packlist/")
    assert resp.status_code == 302
    picklist = PickList.objects.get(linked_container=case)
    assert resp["Location"] == picklist.get_absolute_url()


def test_loan_picklist_create_view(auth_client):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    loan = Loan.objects.create(kind=LoanKind.INTERNAL)
    LoanLine.objects.create(loan=loan, asset=asset)

    resp = auth_client.post(f"/loans/{loan.pk}/picklist/")
    assert resp.status_code == 302
    assert PickList.objects.filter(linked_loan=loan).exists()


# --- actual PDF rendering (guarded) --------------------------------------


@requires_weasyprint
def test_picklist_pdf_renders_bytes(auth_client):
    picklist = create_adhoc_picklist("Test")
    resp = auth_client.get(f"/picklists/{picklist.pk}/pdf/")
    assert resp.status_code == 200
    assert resp["Content-Type"] == "application/pdf"
    assert resp.content[:5] == b"%PDF-"


@requires_weasyprint
def test_asset_label_pdf_renders_bytes(auth_client):
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at)
    resp = auth_client.get(f"/labels/asset/{asset.pk}/")
    assert resp.status_code == 200
    assert resp.content[:5] == b"%PDF-"


@requires_no_weasyprint
def test_pdf_view_returns_503_without_weasyprint(auth_client):
    picklist = create_adhoc_picklist("Test")
    resp = auth_client.get(f"/picklists/{picklist.pk}/pdf/")
    assert resp.status_code == 503
