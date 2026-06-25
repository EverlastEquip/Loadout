"""Loan checkout/return transitions and overdue detection (spec §4.12, §5.6).

These functions own every status change driven by a loan: assets and
containers go ``on_loan`` at checkout and revert at return, and checking out a
container cascades to the assets currently inside it (spec §4.4/§5.6).
"""

from django.core.exceptions import ValidationError
from django.utils import timezone

from core.enums import LoanStatus, Status
from loans.models import Loan, LoanLine
from service.services import OPEN_FAULT_STATES


OPEN_LOAN_STATES = [LoanStatus.OUT, LoanStatus.OVERDUE]


def bulk_quantity_on_loan(asset_type):
    """Total bulk quantity of a type currently out on open loans (MS11 §4)."""
    from django.db.models import Sum

    total = LoanLine.objects.filter(
        asset_type=asset_type, loan__status__in=OPEN_LOAN_STATES
    ).aggregate(n=Sum("quantity"))["n"]
    return total or 0


def _revert_asset(asset):
    """Return a unit to available, or faulty if it has open faults; skip retired."""
    if asset.status == Status.RETIRED:
        return
    has_open_fault = asset.fault_reports.filter(status__in=OPEN_FAULT_STATES).exists()
    asset.status = Status.FAULTY if has_open_fault else Status.AVAILABLE
    asset.save(update_fields=["status", "updated_at"])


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
    """Mark a reserved loan as out, allocating/decrementing per line (MS11 §4).

    Branches by tracking mode for type+qty lines: a serialized type allocates N
    specific available units (recorded as LoanAllocations, status -> on_loan); a
    bulk type just needs N available in stock. All shortfalls are validated
    *before* any mutation, so a blocked check-out changes nothing.
    """
    from assets.models import AssetType
    from loans.models import LoanAllocation

    if loan.status != LoanStatus.RESERVED:
        raise ValidationError("Kun en reserveret udlejning kan udleveres.")
    when = when or timezone.now()

    direct_assets, container_objs, allocations = [], [], []
    used_ids = set()
    bulk_demand = {}

    for line in loan.lines.select_related("asset", "container", "asset_type"):
        if line.asset_id:
            direct_assets.append(line.asset)
        elif line.container_id:
            container_objs.append(line.container)
        elif line.asset_type_id:
            at = line.asset_type
            if at.is_bulk:
                bulk_demand[at.id] = bulk_demand.get(at.id, 0) + line.quantity
            else:
                units = list(
                    at.assets.filter(status=Status.AVAILABLE)
                    .exclude(id__in=used_ids)
                    .order_by("id")[: line.quantity]
                )
                if len(units) < line.quantity:
                    raise ValidationError(
                        f"Ikke nok ledige '{at.name}' "
                        f"(mangler {line.quantity - len(units)})."
                    )
                used_ids.update(u.id for u in units)
                allocations.append((line, units))

    for type_id, qty in bulk_demand.items():
        at = AssetType.objects.get(id=type_id)
        if at.quantity_available < qty:
            raise ValidationError(
                f"Ikke nok '{at.name}' på lager (mangler {qty - at.quantity_available})."
            )

    # All validated — now mutate.
    for asset in direct_assets:
        if asset.status != Status.RETIRED:
            asset.status = Status.ON_LOAN
            asset.save(update_fields=["status", "updated_at"])
    for container in container_objs:
        if container.status != Status.RETIRED:
            container.status = Status.ON_LOAN
            container.save(update_fields=["status"])
        for asset in container.assets.all():
            if asset.status != Status.RETIRED:
                asset.status = Status.ON_LOAN
                asset.save(update_fields=["status", "updated_at"])
    for line, units in allocations:
        for unit in units:
            unit.status = Status.ON_LOAN
            unit.save(update_fields=["status", "updated_at"])
            LoanAllocation.objects.create(loan_line=line, asset=unit)

    loan.status = LoanStatus.OUT
    loan.checked_out_at = when
    loan.save(update_fields=["status", "checked_out_at"])
    return loan


def return_loan(loan, *, when=None):
    """Return an out/overdue loan, reversing allocations/decrements (MS11 §4).

    Serialized units (direct, container contents, and allocated type-line units)
    revert to available (faulty if a fault was opened during the loan). Bulk
    lines need no reversal — closing the loan restores their derived quantity.
    """
    if loan.status not in (LoanStatus.OUT, LoanStatus.OVERDUE):
        raise ValidationError("Kun en udleveret udlejning kan returneres.")
    when = when or timezone.now()

    for line in loan.lines.select_related("asset", "container", "asset_type"):
        if line.asset_id:
            _revert_asset(line.asset)
        elif line.container_id:
            if line.container.status != Status.RETIRED:
                line.container.status = Status.AVAILABLE
                line.container.save(update_fields=["status"])
            for asset in line.container.assets.all():
                _revert_asset(asset)
        elif line.asset_type_id and not line.asset_type.is_bulk:
            # Revert the specific allocated units (keep allocation rows as history).
            for alloc in line.allocations.select_related("asset"):
                _revert_asset(alloc.asset)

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
