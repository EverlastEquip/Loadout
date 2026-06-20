from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, render

from assets.models import Asset, AssetType
from core.enums import Status
from core.qr import make_qr_svg


def annotate_inventory_counts(queryset):
    """Annotate AssetTypes with the type-level inventory counts (spec §4.2/§5).

    total excludes retired units; available/on_loan/faulty mirror the status
    axis. Done as a single annotated query rather than per-row properties.
    """
    return queryset.annotate(
        total=Count("assets", filter=~Q(assets__status=Status.RETIRED)),
        available=Count("assets", filter=Q(assets__status=Status.AVAILABLE)),
        on_loan=Count("assets", filter=Q(assets__status=Status.ON_LOAN)),
        faulty=Count("assets", filter=Q(assets__status=Status.FAULTY)),
    )


@login_required
def inventory(request):
    """Type-level availability overview: "hvor mange er hjemme?" (spec §5)."""
    types = annotate_inventory_counts(
        AssetType.objects.select_related("category")
    ).order_by("name")
    return render(request, "assets/inventory.html", {"types": types})


@login_required
def assettype_detail(request, pk):
    """A single type with its counts and the units beneath it."""
    asset_type = get_object_or_404(
        annotate_inventory_counts(AssetType.objects.all()), pk=pk
    )
    units = asset_type.assets.select_related(
        "location", "spot", "container"
    ).order_by("asset_tag")
    return render(
        request,
        "assets/assettype_detail.html",
        {"asset_type": asset_type, "units": units},
    )


@login_required
def asset_detail(request, pk):
    """A single unit: status, placement, custom fields, and history (spec §5)."""
    asset = get_object_or_404(
        Asset.objects.select_related("asset_type", "location", "spot", "container"),
        pk=pk,
    )
    return render(
        request,
        "assets/asset_detail.html",
        {
            "asset": asset,
            "custom_values": asset.custom_field_values.select_related("definition"),
            "service_records": asset.service_records.all(),
            "fault_reports": asset.fault_reports.all(),
            "qr_svg": make_qr_svg(asset.asset_tag),
        },
    )
