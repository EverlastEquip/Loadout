"""DRF viewsets and actions for the Loadout API (MS9.5 §3).

Non-CRUD operations are DRF @actions that delegate to the existing service
layer (fault/service, packing, loan transitions). PDF/label generation reuses
the milestone-8 WeasyPrint templates server-side.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.template.loader import render_to_string
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import extend_schema
from rest_framework import mixins, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response

from api.serializers import AssetAttachmentSerializer, AssetImageSerializer

from api.serializers import (
    AssetSerializer,
    AssetTypeDetailSerializer,
    AssetTypeSerializer,
    CategorySerializer,
    ContainerDetailSerializer,
    ContainerSerializer,
    CustomerSerializer,
    CustomFieldDefinitionSerializer,
    FaultReportSerializer,
    LoanSerializer,
    LocationSerializer,
    PackListItemSerializer,
    PickListSerializer,
    ServiceRecordSerializer,
    SpotSerializer,
)
from assets.models import Asset, AssetType, Category, CustomFieldDefinition
from containers.models import Container, PackListItem
from containers.services import pack_asset, unpack_asset
from core.barcode import code128_png_data_uri
from core.enums import Status
from core.qr import make_qr_png_data_uri
from core.resolver import resolve_code
from documents.models import PickList
from documents.pdf import render_pdf, weasyprint_available
from documents.services import create_container_packlist, create_loan_picklist
from loans.models import Customer, Loan
from locations.models import Location, Spot
from service.models import FaultReport, ServiceRecord
from service.services import report_fault, resolve_fault, send_to_service


def pdf_response(template, context, filename):
    """Render a WeasyPrint PDF, or 503 if the native libs are unavailable."""
    if not weasyprint_available():
        return HttpResponse(
            "PDF-generering er ikke tilgængelig (WeasyPrint mangler).", status=503
        )
    pdf = render_pdf(render_to_string(template, context))
    response = HttpResponse(pdf, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    return response


class CategoryViewSet(viewsets.ReadOnlyModelViewSet):
    """Categories for inventory filters (managed in admin)."""

    queryset = Category.objects.order_by("name")
    serializer_class = CategorySerializer


class AssetTypeViewSet(viewsets.ReadOnlyModelViewSet):
    """Type-level inventory (creation stays in admin)."""

    filterset_fields = ["category", "tracking_mode"]
    search_fields = ["name", "manufacturer", "model_number"]
    ordering_fields = ["name"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return AssetTypeDetailSerializer
        return AssetTypeSerializer

    def get_queryset(self):
        # Distinct annotation names so they don't clash with model properties.
        qs = AssetType.objects.select_related("category").annotate(
            num_units=Count("assets", filter=~Q(assets__status=Status.RETIRED)),
            num_available=Count("assets", filter=Q(assets__status=Status.AVAILABLE)),
            num_on_loan=Count("assets", filter=Q(assets__status=Status.ON_LOAN)),
            num_faulty=Count("assets", filter=Q(assets__status=Status.FAULTY)),
        ).order_by("name")

        params = self.request.query_params

        # Availability filter (grouped view, §2): branches by tracking mode.
        availability = params.get("availability")
        if availability == "available":
            qs = qs.filter(
                Q(tracking_mode="bulk", quantity_total__gt=0)
                | Q(tracking_mode="serialized", num_available__gt=0)
            )
        elif availability == "none":
            qs = qs.filter(
                Q(tracking_mode="bulk", quantity_total=0)
                | Q(tracking_mode="serialized", num_available=0)
            )

        # Location filter: bulk by bin location, serialized by units' location.
        location = params.get("location")
        if location:
            qs = qs.filter(
                Q(location_id=location) | Q(assets__location_id=location)
            ).distinct()

        return qs

    @action(detail=True, methods=["post"], url_path="adjust-stock")
    def adjust_stock(self, request, pk=None):
        from assets.services import apply_stock_adjustment

        asset_type = self.get_object()
        try:
            apply_stock_adjustment(
                asset_type,
                delta=int(request.data["delta"]),
                reason=request.data["reason"],
                note=request.data.get("note", ""),
                created_by=request.user.get_username(),
            )
        except (KeyError, ValueError):
            return Response({"detail": "delta og reason er påkrævet."}, status=400)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=400)
        return Response(AssetTypeDetailSerializer(self.get_object()).data)

    @action(detail=True, methods=["get"], url_path="bin-label")
    def bin_label(self, request, pk=None):
        asset_type = self.get_object()
        if asset_type.number is None:
            return Response({"detail": "Kun bulk-typer har bin-stregkode."}, status=400)
        return pdf_response(
            "documents/pdf/label.html",
            {
                "number": asset_type.number,
                "subtitle": asset_type.name,
                "barcode_data_uri": code128_png_data_uri(asset_type.number),
            },
            f"{asset_type.number}-bin.pdf",
        )


class AssetViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Assets: browse, filter, and edit basic fields + custom values."""

    serializer_class = AssetSerializer
    queryset = (
        Asset.objects.select_related("asset_type", "location", "spot", "container")
        .prefetch_related("custom_field_values__definition")
        .order_by("asset_tag")
    )
    filterset_fields = ["asset_type", "status", "location", "container"]
    search_fields = ["asset_tag", "serial_number", "asset_type__name"]
    ordering_fields = ["asset_tag", "status"]

    @action(detail=True, methods=["post"], url_path="report-fault")
    def report_fault(self, request, pk=None):
        asset = self.get_object()
        description = request.data.get("description")
        if not description:
            return Response({"description": "Påkrævet."}, status=400)
        fault = report_fault(
            asset,
            reported_by=request.data.get("reported_by") or request.user.get_username(),
            description=description,
            severity=request.data.get("severity", "medium"),
        )
        return Response(FaultReportSerializer(fault).data, status=201)

    @action(detail=True, methods=["post"], url_path="log-service")
    def log_service(self, request, pk=None):
        asset = self.get_object()
        serializer = ServiceRecordSerializer(data={**request.data, "asset": asset.id})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data, status=201)

    @action(detail=True, methods=["post"], url_path="send-to-service")
    def send_to_service_action(self, request, pk=None):
        asset = self.get_object()
        send_to_service(asset)
        return Response(AssetSerializer(asset).data)

    @action(detail=True, methods=["get"])
    def label(self, request, pk=None):
        asset = self.get_object()
        return pdf_response(
            "documents/pdf/label.html",
            {
                "number": asset.number,
                "subtitle": asset.asset_type.name,
                "barcode_data_uri": code128_png_data_uri(asset.number),
            },
            f"{asset.number}-label.pdf",
        )

    @action(detail=True, methods=["post"])
    def clone(self, request, pk=None):
        from assets.services import clone_asset

        new_asset = clone_asset(self.get_object(), created_by=request.user.get_username())
        return Response(AssetSerializer(new_asset).data, status=201)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        from assets.services import asset_history

        return Response(asset_history(self.get_object()))

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def images(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetImageSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(asset=asset)
        return Response(serializer.data, status=201)

    @action(detail=True, methods=["post"], parser_classes=[MultiPartParser, FormParser])
    def attachments(self, request, pk=None):
        asset = self.get_object()
        serializer = AssetAttachmentSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(asset=asset)
        return Response(serializer.data, status=201)


class ContainerViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    """Containers: detail includes contents + expected PackList + missing.

    Editable any time (name/kind/location/spot/notes); history is preserved.
    """

    queryset = Container.objects.select_related("location", "spot").order_by("code")
    filterset_fields = ["status", "kind", "location"]
    search_fields = ["code", "name"]

    def get_serializer_class(self):
        if self.action == "retrieve":
            return ContainerDetailSerializer
        return ContainerSerializer

    @action(detail=True, methods=["post"])
    def pack(self, request, pk=None):
        container = self.get_object()
        for asset in Asset.objects.filter(id__in=request.data.get("asset_ids", [])):
            pack_asset(asset, container)
        return Response(ContainerDetailSerializer(container).data)

    @action(detail=True, methods=["post"])
    def unpack(self, request, pk=None):
        container = self.get_object()
        location = Location.objects.filter(id=request.data.get("location")).first()
        spot = Spot.objects.filter(id=request.data.get("spot")).first()
        for asset in Asset.objects.filter(
            id__in=request.data.get("asset_ids", []), container=container
        ):
            unpack_asset(asset, location=location, spot=spot)
        return Response(ContainerDetailSerializer(container).data)

    @action(detail=True, methods=["get"], url_path="content-list")
    def content_list(self, request, pk=None):
        container = self.get_object()
        return pdf_response(
            "documents/pdf/container_content.html",
            {
                "container": container,
                "contents": container.assets.select_related("asset_type").order_by("asset_tag"),
                "qr_data_uri": make_qr_png_data_uri(container.code),
            },
            f"{container.code}-indhold.pdf",
        )

    @action(detail=True, methods=["get"])
    def label(self, request, pk=None):
        container = self.get_object()
        return pdf_response(
            "documents/pdf/label.html",
            {
                "number": container.number,
                "subtitle": container.name,
                "barcode_data_uri": code128_png_data_uri(container.number),
            },
            f"{container.number}-label.pdf",
        )


class PackListItemViewSet(viewsets.ModelViewSet):
    """Edit a container's expected PackList (MS11 §6)."""

    queryset = PackListItem.objects.select_related("container", "asset_type", "asset")
    serializer_class = PackListItemSerializer
    filterset_fields = ["container"]


class LocationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Location.objects.order_by("name")
    serializer_class = LocationSerializer
    search_fields = ["name"]


class SpotViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Spot.objects.select_related("location").order_by("location__name", "name")
    serializer_class = SpotSerializer
    filterset_fields = ["location"]


class LoanViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Loan.objects.select_related("customer").prefetch_related(
        "lines__asset", "lines__container", "lines__asset_type", "lines__allocations__asset"
    )
    serializer_class = LoanSerializer
    filterset_fields = ["status", "kind"]
    search_fields = ["code", "customer__name", "job_reference"]

    @action(detail=True, methods=["post"], url_path="check-out")
    def check_out(self, request, pk=None):
        from loans.services import check_out_loan

        loan = self.get_object()
        try:
            check_out_loan(loan)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=400)
        return Response(LoanSerializer(loan).data)

    @action(detail=True, methods=["post"], url_path="return")
    def return_loan(self, request, pk=None):
        from loans.services import return_loan

        loan = self.get_object()
        try:
            return_loan(loan)
        except DjangoValidationError as exc:
            return Response({"detail": exc.messages[0]}, status=400)
        return Response(LoanSerializer(loan).data)


class FaultReportViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = FaultReport.objects.select_related("asset").order_by("-reported_at")
    serializer_class = FaultReportSerializer
    filterset_fields = ["status", "severity", "asset"]

    @action(detail=True, methods=["post"])
    def resolve(self, request, pk=None):
        fault = self.get_object()
        resolve_fault(
            fault,
            resolution=request.data.get("resolution", ""),
            return_to=request.data.get("return_to", Status.AVAILABLE),
        )
        return Response(FaultReportSerializer(fault).data)


class ServiceRecordViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    viewsets.GenericViewSet,
):
    queryset = ServiceRecord.objects.select_related("asset").order_by("-date")
    serializer_class = ServiceRecordSerializer
    filterset_fields = ["asset", "record_type"]


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.order_by("name")
    serializer_class = CustomerSerializer
    search_fields = ["name", "contact"]


class CustomFieldDefinitionViewSet(viewsets.ReadOnlyModelViewSet):
    """Definitions are read here to render dynamic forms; managed in admin."""

    queryset = CustomFieldDefinition.objects.order_by("name")
    serializer_class = CustomFieldDefinitionSerializer
    filterset_fields = ["applies_to", "target_asset_type"]


class PickListViewSet(
    mixins.CreateModelMixin,
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.UpdateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = PickList.objects.prefetch_related("lines").order_by("-id")
    serializer_class = PickListSerializer
    filterset_fields = ["kind", "status"]

    def create(self, request, *args, **kwargs):
        # Build from a container's PackList or a loan's lines, if requested.
        from_container = request.data.get("from_container")
        from_loan = request.data.get("from_loan")
        if from_container:
            container = get_object_or_404(Container, pk=from_container)
            picklist = create_container_packlist(
                container, created_by=request.user.get_username()
            )
            return Response(PickListSerializer(picklist).data, status=201)
        if from_loan:
            loan = get_object_or_404(Loan, pk=from_loan)
            picklist = create_loan_picklist(loan, created_by=request.user.get_username())
            return Response(PickListSerializer(picklist).data, status=201)
        return super().create(request, *args, **kwargs)

    @action(detail=True, methods=["post"], url_path="mark-picked")
    def mark_picked(self, request, pk=None):
        picklist = self.get_object()
        lines = picklist.lines.all()
        line_ids = request.data.get("line_ids")
        if line_ids:
            lines = lines.filter(id__in=line_ids)
        lines.update(picked=True)
        return Response(PickListSerializer(picklist).data)

    @action(detail=True, methods=["get"])
    def pdf(self, request, pk=None):
        picklist = self.get_object()
        return pdf_response(
            "documents/pdf/picklist.html",
            {
                "picklist": picklist,
                "lines": picklist.lines.select_related("asset_type", "asset", "container"),
                "qr_data_uri": make_qr_png_data_uri(picklist.code),
            },
            f"{picklist.code}.pdf",
        )


@extend_schema(responses=OpenApiTypes.OBJECT)
@api_view(["GET"])
def resolve_view(request, code):
    """Resolve a code to {type, id, url} for scan/lookup (spec §3)."""
    obj = resolve_code(code)
    if obj is None:
        return Response({"detail": f"Ukendt kode: {code}"}, status=404)
    return Response(
        {
            "type": obj.__class__.__name__.lower(),
            "id": obj.pk,
            "url": obj.get_absolute_url(),
        }
    )
