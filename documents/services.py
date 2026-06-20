"""Pick list construction (spec §5.7, §7.1).

A PickList is a persisted, code-addressable document. These helpers build one
from a container's expected PackList, from a loan's lines, or leave an ad-hoc
list to be filled in by hand. The PDF rendering is separate (documents.pdf).
"""

from core.enums import PickListKind, PickListStatus
from documents.models import PickList, PickListLine


def create_container_packlist(container, *, created_by=""):
    """A packing pick list from the container's expected contents (spec §4.7)."""
    picklist = PickList.objects.create(
        kind=PickListKind.CONTAINER_PACKLIST,
        title=f"Pakkeliste – {container.code} {container.name}",
        linked_container=container,
        created_by=created_by,
    )
    for item in container.packlist_items.select_related("asset_type", "asset"):
        PickListLine.objects.create(
            picklist=picklist,
            asset_type=item.asset_type,
            asset=item.asset,
            quantity=item.quantity,
        )
    return picklist


def create_loan_picklist(loan, *, created_by=""):
    """A pick list from a loan's lines (assets and/or containers)."""
    picklist = PickList.objects.create(
        kind=PickListKind.LOAN,
        title=f"Plukliste – {loan.code}",
        linked_loan=loan,
        created_by=created_by,
    )
    for line in loan.lines.select_related("asset", "container"):
        PickListLine.objects.create(
            picklist=picklist,
            asset=line.asset,
            container=line.container,
            quantity=1,
        )
    return picklist


def create_adhoc_picklist(title, *, created_by=""):
    """An empty ad-hoc pick list; lines are added by hand afterwards."""
    return PickList.objects.create(
        kind=PickListKind.ADHOC,
        title=title or "Ad hoc plukliste",
        status=PickListStatus.DRAFT,
        created_by=created_by,
    )
