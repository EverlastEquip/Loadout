"""Milestone 6: loan checkout/return transitions and overdue (spec §5.6, §12)."""

from datetime import timedelta
from io import StringIO

import pytest
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.utils import timezone

from assets.models import Asset, AssetType
from containers.models import Container
from core.enums import LoanKind, LoanStatus, Status
from loans.models import Customer, Loan, LoanLine
from loans.services import (
    affected_items,
    check_out_loan,
    mark_overdue_loans,
    return_loan,
)
from service.services import report_fault

pytestmark = pytest.mark.django_db


@pytest.fixture
def fixtures():
    at = AssetType.objects.create(name="Tavle")
    asset = Asset.objects.create(asset_type=at, status=Status.AVAILABLE)
    case = Container.objects.create(name="Lys-case 1", status=Status.AVAILABLE)
    packed = Asset.objects.create(asset_type=at, container=case, status=Status.AVAILABLE)
    customer = Customer.objects.create(name="Kunde A/S")
    return dict(at=at, asset=asset, case=case, packed=packed, customer=customer)


def _reserved_loan(**kwargs):
    return Loan.objects.create(kind=LoanKind.INTERNAL, status=LoanStatus.RESERVED, **kwargs)


def test_checkout_sets_asset_on_loan(fixtures):
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])
    check_out_loan(loan)

    loan.refresh_from_db()
    fixtures["asset"].refresh_from_db()
    assert loan.status == LoanStatus.OUT
    assert loan.checked_out_at is not None
    assert fixtures["asset"].status == Status.ON_LOAN


def test_checkout_container_cascades_to_contents(fixtures):
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, container=fixtures["case"])
    check_out_loan(loan)

    fixtures["case"].refresh_from_db()
    fixtures["packed"].refresh_from_db()
    assert fixtures["case"].status == Status.ON_LOAN
    assert fixtures["packed"].status == Status.ON_LOAN  # content moved with case


def test_checkout_requires_reserved(fixtures):
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])
    check_out_loan(loan)
    with pytest.raises(ValidationError):
        check_out_loan(loan)  # already out


def test_return_reverts_to_available(fixtures):
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, container=fixtures["case"])
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])
    check_out_loan(loan)
    return_loan(loan)

    loan.refresh_from_db()
    for obj in (fixtures["asset"], fixtures["case"], fixtures["packed"]):
        obj.refresh_from_db()
    assert loan.status == LoanStatus.RETURNED
    assert loan.returned_at is not None
    assert fixtures["asset"].status == Status.AVAILABLE
    assert fixtures["case"].status == Status.AVAILABLE
    assert fixtures["packed"].status == Status.AVAILABLE


def test_return_keeps_faulty_asset_faulty(fixtures):
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])
    check_out_loan(loan)
    # A fault is reported while the asset is out.
    report_fault(fixtures["asset"], reported_by="MML", description="Gik i stykker")
    return_loan(loan)

    fixtures["asset"].refresh_from_db()
    assert fixtures["asset"].status == Status.FAULTY


def test_return_requires_out(fixtures):
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])
    with pytest.raises(ValidationError):
        return_loan(loan)  # still reserved


def test_affected_items_dedupes(fixtures):
    """An asset both as a direct line and inside a loaned container counts once."""
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, container=fixtures["case"])
    LoanLine.objects.create(loan=loan, asset=fixtures["packed"])  # also in the case
    assets, containers = affected_items(loan)
    assert len(containers) == 1
    assert [a.id for a in assets].count(fixtures["packed"].id) == 1


def test_overdue_property_and_marking(fixtures):
    due = timezone.now() - timedelta(days=1)
    loan = _reserved_loan(due_at=due)
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])
    check_out_loan(loan)

    loan.refresh_from_db()
    assert loan.is_overdue is True

    updated = mark_overdue_loans()
    loan.refresh_from_db()
    assert updated == 1
    assert loan.status == LoanStatus.OVERDUE


def test_not_overdue_when_not_yet_due(fixtures):
    loan = _reserved_loan(due_at=timezone.now() + timedelta(days=2))
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])
    check_out_loan(loan)
    loan.refresh_from_db()
    assert loan.is_overdue is False
    assert mark_overdue_loans() == 0


def test_mark_overdue_command(fixtures):
    loan = _reserved_loan(due_at=timezone.now() - timedelta(hours=2))
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])
    check_out_loan(loan)
    out = StringIO()
    call_command("mark_overdue", stdout=out)
    loan.refresh_from_db()
    assert loan.status == LoanStatus.OVERDUE
    assert "1" in out.getvalue()


# --- admin + views --------------------------------------------------------


@pytest.fixture
def admin_client(client, django_user_model):
    django_user_model.objects.create_superuser(username="admin", password="pw")
    client.login(username="admin", password="pw")
    return client


def test_admin_checkout_and_return_actions(admin_client, fixtures):
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, asset=fixtures["asset"])

    admin_client.post(
        "/admin/loans/loan/",
        {"action": "check_out_action", "_selected_action": [str(loan.pk)]},
        follow=True,
    )
    loan.refresh_from_db()
    assert loan.status == LoanStatus.OUT

    admin_client.post(
        "/admin/loans/loan/",
        {"action": "return_action", "_selected_action": [str(loan.pk)]},
        follow=True,
    )
    loan.refresh_from_db()
    assert loan.status == LoanStatus.RETURNED


def test_loan_detail_view_lists_cascaded_assets(admin_client, fixtures):
    loan = _reserved_loan()
    LoanLine.objects.create(loan=loan, container=fixtures["case"])
    resp = admin_client.get(f"/loans/{loan.pk}/")
    assert resp.status_code == 200
    assert fixtures["packed"].asset_tag in resp.content.decode()
