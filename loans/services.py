"""Loan checkout/return transitions and overdue detection (spec §4.12, §5.6).

These functions own every status change driven by a loan: assets and
containers go ``on_loan`` at checkout and revert at return, and checking out a
container cascades to the assets currently inside it (spec §4.4/§5.6).
"""

from django.core.exceptions import ValidationError
from django.utils import timezone

from core.enums import LoanStatus, Status
from loans.models import Loan
from service.services import OPEN_FAULT_STATES


def bulk_quantity_on_loan(asset_type):
    """Total bulk quantity of a type currently out on open loans (MS11 §4).

    Slice-1 stub: returns 0 until LoanLine gains asset_type+quantity in slice 4,
    where this is replaced by the real aggregate over open loans.
    """
    return 0


def affected_items(loan):
    """All assets and containers a loan touches.

    Direct asset lines, container lines, and — for each container line — the
    assets currently packed in that container. De-duplicated by id so an asset
    that is both a direct line and inside a loaned container is handled once.
    """
    assets = {}
    containers = {}
    for line in loan.lines.select_related("asset", "container"):
        if line.asset_id:
            assets[line.asset_id] = line.asset
        elif line.container_id:
            containers[line.container_id] = line.container
            for asset in line.container.assets.all():
                assets[asset.id] = asset
    return list(assets.values()), list(containers.values())


def check_out_loan(loan, *, when=None):
    """Mark a reserved loan as out; its items become ``on_loan`` (spec §5.6)."""
    if loan.status != LoanStatus.RESERVED:
        raise ValidationError("Kun en reserveret udlejning kan udleveres.")
    when = when or timezone.now()
    assets, containers = affected_items(loan)

    for asset in assets:
        if asset.status != Status.RETIRED:
            asset.status = Status.ON_LOAN
            asset.save(update_fields=["status", "updated_at"])
    for container in containers:
        if container.status != Status.RETIRED:
            container.status = Status.ON_LOAN
            container.save(update_fields=["status"])

    loan.status = LoanStatus.OUT
    loan.checked_out_at = when
    loan.save(update_fields=["status", "checked_out_at"])
    return loan


def return_loan(loan, *, when=None):
    """Return an out/overdue loan; items revert to ``available`` (spec §5.6).

    An asset with open faults reported during the loan comes back ``faulty``
    rather than ``available``, keeping the milestone-4 invariant intact.
    """
    if loan.status not in (LoanStatus.OUT, LoanStatus.OVERDUE):
        raise ValidationError("Kun en udleveret udlejning kan returneres.")
    when = when or timezone.now()
    assets, containers = affected_items(loan)

    for asset in assets:
        if asset.status == Status.RETIRED:
            continue
        has_open_fault = asset.fault_reports.filter(
            status__in=OPEN_FAULT_STATES
        ).exists()
        asset.status = Status.FAULTY if has_open_fault else Status.AVAILABLE
        asset.save(update_fields=["status", "updated_at"])
    for container in containers:
        if container.status != Status.RETIRED:
            container.status = Status.AVAILABLE
            container.save(update_fields=["status"])

    loan.status = LoanStatus.RETURNED
    loan.returned_at = when
    loan.save(update_fields=["status", "returned_at"])
    return loan


def mark_overdue_loans(*, now=None):
    """Flip out loans past their due date to ``overdue``. Returns the count."""
    now = now or timezone.now()
    return Loan.objects.filter(
        status=LoanStatus.OUT, due_at__isnull=False, due_at__lt=now
    ).update(status=LoanStatus.OVERDUE)
