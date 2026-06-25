"""MS11 slice 4: loan type+qty lines, mode-branching allocation (§4, §12)."""

import pytest
from django.core.exceptions import ValidationError

from assets.models import Asset, AssetType
from containers.models import Container
from core.enums import LoanKind, LoanStatus, Status, TrackingMode
from loans.models import Loan, LoanAllocation, LoanLine
from loans.services import bulk_quantity_on_loan, check_out_loan, return_loan

pytestmark = pytest.mark.django_db


def _loan():
    return Loan.objects.create(kind=LoanKind.INTERNAL, status=LoanStatus.RESERVED)


def _serialized(name="Tavle", n=0):
    at = AssetType.objects.create(name=name)
    units = [Asset.objects.create(asset_type=at, status=Status.AVAILABLE) for _ in range(n)]
    return at, units


def _bulk(name="Kabel", qty=0):
    return AssetType.objects.create(name=name, tracking_mode=TrackingMode.BULK, quantity_total=qty)


def test_serialized_type_qty_allocates_units():
    at, units = _serialized(n=5)
    loan = _loan()
    LoanLine.objects.create(loan=loan, asset_type=at, quantity=3)
    check_out_loan(loan)

    on_loan = [u for u in units if (u.refresh_from_db() or u.status == Status.ON_LOAN)]
    assert len(on_loan) == 3
    assert LoanAllocation.objects.filter(loan_line__loan=loan).count() == 3


def test_serialized_shortfall_blocks_and_does_not_mutate():
    at, units = _serialized(n=2)
    loan = _loan()
    LoanLine.objects.create(loan=loan, asset_type=at, quantity=5)
    with pytest.raises(ValidationError):
        check_out_loan(loan)
    loan.refresh_from_db()
    assert loan.status == LoanStatus.RESERVED
    for u in units:
        u.refresh_from_db()
        assert u.status == Status.AVAILABLE  # untouched


def test_bulk_type_qty_decrements_and_reverses():
    bulk = _bulk(qty=100)
    loan = _loan()
    LoanLine.objects.create(loan=loan, asset_type=bulk, quantity=30)
    check_out_loan(loan)

    bulk.refresh_from_db()
    assert bulk_quantity_on_loan(bulk) == 30
    assert bulk.quantity_available == 70

    return_loan(loan)
    bulk.refresh_from_db()
    assert bulk.quantity_available == 100


def test_bulk_shortfall_blocks():
    bulk = _bulk(qty=10)
    loan = _loan()
    LoanLine.objects.create(loan=loan, asset_type=bulk, quantity=50)
    with pytest.raises(ValidationError):
        check_out_loan(loan)
    loan.refresh_from_db()
    assert loan.status == LoanStatus.RESERVED


def test_return_restores_allocated_units():
    at, units = _serialized(n=4)
    loan = _loan()
    LoanLine.objects.create(loan=loan, asset_type=at, quantity=2)
    check_out_loan(loan)
    return_loan(loan)
    available = [u for u in units if (u.refresh_from_db() or u.status == Status.AVAILABLE)]
    assert len(available) == 4


def test_mixed_loan_checks_out_and_returns():
    at_s, units = _serialized(name="Tavle", n=3)
    bulk = _bulk(name="Kabel", qty=50)
    specific_type, _ = _serialized(name="Lampe", n=1)
    specific = Asset.objects.create(asset_type=specific_type, status=Status.AVAILABLE)
    case = Container.objects.create(name="Case 1", status=Status.AVAILABLE)
    packed = Asset.objects.create(
        asset_type=AssetType.objects.create(name="Stik"), container=case, status=Status.AVAILABLE
    )

    loan = _loan()
    LoanLine.objects.create(loan=loan, asset_type=at_s, quantity=2)   # serialized type+qty
    LoanLine.objects.create(loan=loan, asset_type=bulk, quantity=20)  # bulk type+qty
    LoanLine.objects.create(loan=loan, asset=specific)               # specific asset
    LoanLine.objects.create(loan=loan, container=case)               # container

    check_out_loan(loan)
    loan.refresh_from_db()
    specific.refresh_from_db(); packed.refresh_from_db(); bulk.refresh_from_db()
    assert loan.status == LoanStatus.OUT
    assert specific.status == Status.ON_LOAN
    assert packed.status == Status.ON_LOAN  # container contents cascade
    assert bulk.quantity_available == 30
    assert LoanAllocation.objects.filter(loan_line__loan=loan).count() == 2

    return_loan(loan)
    specific.refresh_from_db(); packed.refresh_from_db(); bulk.refresh_from_db()
    assert specific.status == Status.AVAILABLE
    assert packed.status == Status.AVAILABLE
    assert bulk.quantity_available == 50


def test_two_serialized_lines_same_type_do_not_double_allocate():
    at, units = _serialized(n=4)
    loan = _loan()
    LoanLine.objects.create(loan=loan, asset_type=at, quantity=2)
    LoanLine.objects.create(loan=loan, asset_type=at, quantity=2)
    check_out_loan(loan)
    # All 4 distinct units allocated, none reused.
    allocated = list(LoanAllocation.objects.filter(loan_line__loan=loan).values_list("asset_id", flat=True))
    assert len(allocated) == 4
    assert len(set(allocated)) == 4
