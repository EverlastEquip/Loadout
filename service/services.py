"""Status-transition logic for faults and service (spec §4.11, §5.4).

These functions are the canonical place where an Asset's lifecycle ``status``
changes in response to faults and service. Keeping them here (rather than
scattered through admin actions or signals) makes the transitions easy to test
(spec §12) and reuse.
"""

from django.utils import timezone

from core.enums import FaultStatus, FaultSeverity, Status
from service.models import FaultReport

# Fault states that mean the asset is not usable.
OPEN_FAULT_STATES = [FaultStatus.OPEN, FaultStatus.IN_PROGRESS]


def report_fault(asset, *, reported_by, description, severity=FaultSeverity.MEDIUM):
    """Create a fault report; the asset moves to ``faulty`` (spec §4.11).

    Retired assets are left as-is. The FaultReport.save() override performs the
    transition, so creating a report by any path keeps the asset consistent.
    """
    return FaultReport.objects.create(
        asset=asset,
        reported_by=reported_by,
        description=description,
        severity=severity,
    )


def resolve_fault(fault, *, resolution="", return_to=Status.AVAILABLE):
    """Resolve a fault and, if nothing else is open, return the asset.

    The asset goes back to ``available`` (default) or ``in_service`` if it went
    to repair. We only touch the asset when it is currently ``faulty`` and has
    no other open faults, so we never clobber an unrelated status (e.g. on_loan).
    """
    fault.status = FaultStatus.RESOLVED
    fault.resolved_at = timezone.now()
    if resolution:
        fault.resolution = resolution
    fault.save(update_fields=["status", "resolved_at", "resolution"])

    asset = fault.asset
    still_open = asset.fault_reports.filter(status__in=OPEN_FAULT_STATES).exists()
    if not still_open and asset.status == Status.FAULTY:
        asset.status = return_to
        asset.save(update_fields=["status", "updated_at"])
    return fault


def send_to_service(asset):
    """Move an asset into ``in_service`` (out for maintenance/repair)."""
    if asset.status in (Status.RETIRED, Status.ON_LOAN):
        return asset
    asset.status = Status.IN_SERVICE
    asset.save(update_fields=["status", "updated_at"])
    return asset


def return_to_available(asset):
    """Return a faulty/in-service asset to ``available`` if no open faults."""
    if asset.status not in (Status.IN_SERVICE, Status.FAULTY):
        return asset
    if asset.fault_reports.filter(status__in=OPEN_FAULT_STATES).exists():
        return asset
    asset.status = Status.AVAILABLE
    asset.save(update_fields=["status", "updated_at"])
    return asset
