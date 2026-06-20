from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST

from containers.models import Container
from core.qr import make_qr_png_data_uri, make_qr_svg
from documents.models import PickList
from documents.pdf import render_pdf, weasyprint_available
from documents.services import create_container_packlist, create_loan_picklist
from loans.models import Loan


def _pdf_response(html, filename):
    """Render HTML to a PDF download, or 503 if WeasyPrint is unavailable."""
    if not weasyprint_available():
        return HttpResponse(
            "PDF-generering er ikke tilgængelig på denne server (WeasyPrint mangler).",
            status=503,
        )
    pdf = render_pdf(html)
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    return response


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


@login_required
def picklist_pdf(request, pk):
    """Render a pick list as a Danish PDF with its code + QR (spec §7.1)."""
    picklist = get_object_or_404(PickList, pk=pk)
    html = render_to_string(
        "documents/pdf/picklist.html",
        {
            "picklist": picklist,
            "lines": picklist.lines.select_related("asset_type", "asset", "container"),
            "qr_data_uri": make_qr_png_data_uri(picklist.code),
        },
    )
    return _pdf_response(html, f"{picklist.code}.pdf")


@login_required
def container_content_pdf(request, pk):
    """Render a container's content list as a PDF (spec §7.1)."""
    container = get_object_or_404(Container, pk=pk)
    html = render_to_string(
        "documents/pdf/container_content.html",
        {
            "container": container,
            "contents": container.assets.select_related("asset_type").order_by("asset_tag"),
            "qr_data_uri": make_qr_png_data_uri(container.code),
        },
    )
    return _pdf_response(html, f"{container.code}-indhold.pdf")


@login_required
def asset_label_pdf(request, pk):
    """A QR label PDF for an asset (spec §7.2)."""
    from assets.models import Asset

    asset = get_object_or_404(Asset, pk=pk)
    html = render_to_string(
        "documents/pdf/label.html",
        {
            "code": asset.asset_tag,
            "subtitle": asset.asset_type.name,
            "qr_data_uri": make_qr_png_data_uri(asset.asset_tag),
        },
    )
    return _pdf_response(html, f"{asset.asset_tag}-label.pdf")


@login_required
def container_label_pdf(request, pk):
    """A QR label PDF for a container (spec §7.2)."""
    container = get_object_or_404(Container, pk=pk)
    html = render_to_string(
        "documents/pdf/label.html",
        {
            "code": container.code,
            "subtitle": container.name,
            "qr_data_uri": make_qr_png_data_uri(container.code),
        },
    )
    return _pdf_response(html, f"{container.code}-label.pdf")


@login_required
@require_POST
def container_packlist_create(request, pk):
    """Generate a packing pick list from a container and open it (spec §5.5/§5.7)."""
    container = get_object_or_404(Container, pk=pk)
    picklist = create_container_packlist(container, created_by=request.user.get_username())
    return redirect(picklist.get_absolute_url())


@login_required
@require_POST
def loan_picklist_create(request, pk):
    """Generate a pick list from a loan and open it (spec §5.7)."""
    loan = get_object_or_404(Loan, pk=pk)
    picklist = create_loan_picklist(loan, created_by=request.user.get_username())
    return redirect(picklist.get_absolute_url())


# --- CSV exports (full tables; admin actions export selections) -----------


@login_required
def export_assets_csv(request):
    from assets.models import Asset
    from documents.csv_export import export_assets

    return export_assets(Asset.objects.all())


@login_required
def export_asset_types_csv(request):
    from assets.models import AssetType
    from documents.csv_export import export_asset_types

    return export_asset_types(AssetType.objects.all())


@login_required
def export_containers_csv(request):
    from documents.csv_export import export_containers

    return export_containers(Container.objects.all())


@login_required
def export_loans_csv(request):
    from documents.csv_export import export_loans

    return export_loans(Loan.objects.all())
