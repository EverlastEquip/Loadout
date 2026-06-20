from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, render

from core.qr import make_qr_svg
from documents.models import PickList


@login_required
def picklist_detail(request, pk):
    """A persisted pick list with its lines and QR (spec §4.14)."""
    picklist = get_object_or_404(PickList, pk=pk)
    lines = picklist.lines.select_related("asset_type", "asset", "container")
    return render(
        request,
        "documents/picklist_detail.html",
        {
            "picklist": picklist,
            "lines": lines,
            "qr_svg": make_qr_svg(picklist.code),
        },
    )
