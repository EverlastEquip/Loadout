"""DRF serializers for the Loadout API (MS9.5 §3).

Serializers are nested where it helps the SPA (AssetType counts, Container
contents+missing, Loan lines). Write paths reuse model validation via
``full_clean`` and the existing service layer; they never duplicate logic.
"""

from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from assets.models import (
    Asset,
    AssetAttachment,
    AssetImage,
    AssetType,
    Category,
    CustomFieldDefinition,
    CustomFieldValue,
    StockAdjustment,
)
from containers.models import Container, PackListItem
from containers.services import compare_packlist
from documents.models import PickList, PickListLine
from loans.models import Customer, Loan, LoanLine
from locations.models import Location, Spot
from service.models import FaultReport, ServiceRecord


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "parent"]


class AssetTypeSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(
        source="category.name", read_only=True, default=None
    )
    # Counts come from annotations on the viewset queryset (distinct names so
    # they don't clash with the model's unit_count/available_count properties).
    unit_count = serializers.IntegerField(source="num_units", read_only=True)
    available_count = serializers.IntegerField(source="num_available", read_only=True)
    on_loan_count = serializers.IntegerField(source="num_on_loan", read_only=True)
    faulty_count = serializers.IntegerField(source="num_faulty", read_only=True)

    class Meta:
        model = AssetType
        fields = [
            "id", "name", "number", "category", "category_name", "manufacturer",
            "model_number", "description", "tracking_mode", "quantity_total",
            "quantity_available", "quantity_on_loan", "location", "spot",
            "unit_count", "available_count", "on_loan_count", "faulty_count",
        ]
        read_only_fields = ["number"]


class CustomFieldDefinitionSerializer(serializers.ModelSerializer):
    options_list = serializers.SerializerMethodField()

    class Meta:
        model = CustomFieldDefinition
        fields = [
            "id", "name", "field_type", "options", "options_list", "required",
            "applies_to", "target_asset_type",
        ]

    def get_options_list(self, obj):
        return obj.option_list()


class StockAdjustmentSerializer(serializers.ModelSerializer):
    reason_display = serializers.CharField(source="get_reason_display", read_only=True)

    class Meta:
        model = StockAdjustment
        fields = [
            "id", "delta", "reason", "reason_display", "note",
            "quantity_after", "created_at", "created_by",
        ]


class AssetTypeDetailSerializer(AssetTypeSerializer):
    """Bulk drill-in extras: type-level custom values + stock-adjustment log."""

    custom_values = serializers.SerializerMethodField()
    stock_adjustments = serializers.SerializerMethodField()

    class Meta(AssetTypeSerializer.Meta):
        fields = AssetTypeSerializer.Meta.fields + ["custom_values", "stock_adjustments"]

    def get_custom_values(self, obj):
        return [
            {
                "definition": v.definition_id,
                "definition_name": v.definition.name,
                "field_type": v.definition.field_type,
                "value": v.value,
            }
            for v in obj.custom_field_values.select_related("definition").all()
        ]

    def get_stock_adjustments(self, obj):
        return StockAdjustmentSerializer(
            obj.stock_adjustments.all()[:50], many=True
        ).data


class AssetImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetImage
        fields = ["id", "image", "caption", "uploaded_at"]


class AssetAttachmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssetAttachment
        fields = ["id", "file", "name", "uploaded_at"]


class AssetSerializer(serializers.ModelSerializer):
    asset_type_name = serializers.CharField(source="asset_type.name", read_only=True)
    images = AssetImageSerializer(many=True, read_only=True)
    attachments = AssetAttachmentSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    effective_location_name = serializers.SerializerMethodField()
    custom_values = serializers.SerializerMethodField()
    # Write-only: a list of {definition, value} to upsert (spec §3 PATCH).
    custom_values_input = serializers.ListField(
        child=serializers.DictField(), write_only=True, required=False
    )

    class Meta:
        model = Asset
        fields = [
            "id", "asset_tag", "number", "asset_type", "asset_type_name",
            "serial_number", "status", "status_display", "location", "spot",
            "container", "purchase_date", "purchase_price", "supplier",
            "warranty_until", "notes", "effective_location_name",
            "custom_values", "custom_values_input", "images", "attachments",
        ]
        read_only_fields = ["asset_tag", "number"]

    def get_effective_location_name(self, obj):
        loc = obj.effective_location
        return loc.name if loc else None

    def get_custom_values(self, obj):
        return [
            {
                "definition": v.definition_id,
                "definition_name": v.definition.name,
                "field_type": v.definition.field_type,
                "value": v.value,
            }
            for v in obj.custom_field_values.select_related("definition").all()
        ]

    def _apply_custom_values(self, asset, entries):
        for entry in entries:
            definition_id = entry.get("definition")
            value = entry.get("value", "")
            try:
                definition = CustomFieldDefinition.objects.get(pk=definition_id)
            except CustomFieldDefinition.DoesNotExist:
                raise serializers.ValidationError(
                    {"custom_values_input": f"Ukendt felt: {definition_id}"}
                )
            try:
                definition.cast(value)
            except DjangoValidationError as exc:
                raise serializers.ValidationError({"custom_values_input": str(exc)})
            CustomFieldValue.objects.update_or_create(
                definition=definition, asset=asset, defaults={"value": value}
            )

    def update(self, instance, validated_data):
        custom = validated_data.pop("custom_values_input", None)
        for field, value in validated_data.items():
            setattr(instance, field, value)
        try:
            instance.full_clean(exclude=["asset_tag"])
        except DjangoValidationError as exc:
            detail = getattr(exc, "message_dict", None) or exc.messages
            raise serializers.ValidationError(detail)
        instance.save()
        if custom is not None:
            self._apply_custom_values(instance, custom)
        return instance


class AssetSummarySerializer(serializers.ModelSerializer):
    asset_type_name = serializers.CharField(source="asset_type.name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Asset
        fields = ["id", "asset_tag", "number", "asset_type_name", "status", "status_display"]


class LocationSerializer(serializers.ModelSerializer):
    class Meta:
        model = Location
        fields = ["id", "name", "description"]


class SpotSerializer(serializers.ModelSerializer):
    location_name = serializers.CharField(source="location.name", read_only=True)

    class Meta:
        model = Spot
        fields = ["id", "location", "location_name", "name", "description"]


class ContainerSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Container
        fields = [
            "id", "code", "number", "name", "kind", "kind_display", "status",
            "status_display", "location", "spot", "notes", "item_count",
        ]
        read_only_fields = ["code", "number"]

    def get_item_count(self, obj):
        return obj.assets.count()


class ContainerDetailSerializer(ContainerSerializer):
    contents = serializers.SerializerMethodField()
    packlist = serializers.SerializerMethodField()

    class Meta(ContainerSerializer.Meta):
        fields = ContainerSerializer.Meta.fields + ["contents", "packlist"]

    def get_contents(self, obj):
        qs = obj.assets.select_related("asset_type").order_by("asset_tag")
        return AssetSummarySerializer(qs, many=True).data

    def get_packlist(self, obj):
        comparison = compare_packlist(obj)
        return {
            "is_complete": comparison.is_complete,
            "missing_count": comparison.missing_count,
            "lines": [
                {
                    "label": line.label,
                    "expected": line.expected,
                    "present": line.present,
                    "missing": line.missing,
                }
                for line in comparison.lines
            ],
            "extras": AssetSummarySerializer(comparison.extras, many=True).data,
        }


class PackListItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PackListItem
        fields = ["id", "container", "asset_type", "asset", "quantity"]


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name", "contact", "notes"]


class LoanLineSerializer(serializers.ModelSerializer):
    asset_number = serializers.IntegerField(source="asset.number", read_only=True, default=None)
    container_code = serializers.IntegerField(source="container.number", read_only=True, default=None)
    asset_type_name = serializers.CharField(source="asset_type.name", read_only=True, default=None)
    tracking_mode = serializers.CharField(source="asset_type.tracking_mode", read_only=True, default=None)
    allocated_numbers = serializers.SerializerMethodField()

    class Meta:
        model = LoanLine
        fields = [
            "id", "asset_type", "asset_type_name", "tracking_mode", "quantity",
            "asset", "asset_number", "container", "container_code",
            "allocated_numbers",
        ]

    def get_allocated_numbers(self, obj):
        return [a.asset.number for a in obj.allocations.select_related("asset")]


class LoanSerializer(serializers.ModelSerializer):
    lines = LoanLineSerializer(many=True, required=False)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    customer_name = serializers.CharField(source="customer.name", read_only=True, default=None)
    is_overdue = serializers.BooleanField(read_only=True)

    class Meta:
        model = Loan
        fields = [
            "id", "code", "number", "kind", "kind_display", "customer",
            "customer_name", "job_reference", "notes", "checked_out_at", "due_at",
            "returned_at", "status", "status_display", "is_overdue", "lines",
        ]
        # State transitions happen via @actions, not direct writes.
        read_only_fields = ["code", "number", "checked_out_at", "returned_at", "status"]

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        loan = Loan.objects.create(**validated_data)
        for line in lines:
            LoanLine.objects.create(loan=loan, **line)
        return loan

    def update(self, instance, validated_data):
        """Edit guards (MS11 §6): reserved -> lines/due/customer/notes;
        out/overdue -> no line changes; returned -> notes only."""
        from core.enums import LoanStatus

        lines = validated_data.pop("lines", None)
        if instance.status == LoanStatus.RETURNED:
            if set(validated_data) - {"notes"} or lines is not None:
                raise serializers.ValidationError(
                    "En returneret udlejning kan kun få ændret noter."
                )
        elif instance.status in (LoanStatus.OUT, LoanStatus.OVERDUE):
            if lines is not None:
                raise serializers.ValidationError(
                    "Linjer kan ikke ændres mens udlejningen er udleveret — returnér først."
                )
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            for line in lines:
                LoanLine.objects.create(loan=instance, **line)
        return instance


class FaultReportSerializer(serializers.ModelSerializer):
    asset_tag = serializers.CharField(source="asset.asset_tag", read_only=True)
    severity_display = serializers.CharField(source="get_severity_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = FaultReport
        fields = [
            "id", "asset", "asset_tag", "reported_at", "reported_by",
            "description", "severity", "severity_display", "status",
            "status_display", "resolved_at", "resolution",
        ]
        read_only_fields = ["reported_at", "resolved_at", "status"]


class ServiceRecordSerializer(serializers.ModelSerializer):
    asset_tag = serializers.CharField(source="asset.asset_tag", read_only=True)
    record_type_display = serializers.CharField(
        source="get_record_type_display", read_only=True
    )

    class Meta:
        model = ServiceRecord
        fields = [
            "id", "asset", "asset_tag", "date", "record_type",
            "record_type_display", "description", "performed_by", "cost",
        ]


class PickListLineSerializer(serializers.ModelSerializer):
    class Meta:
        model = PickListLine
        fields = ["id", "asset_type", "asset", "container", "quantity", "picked"]


class PickListSerializer(serializers.ModelSerializer):
    lines = PickListLineSerializer(many=True, required=False)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = PickList
        fields = [
            "id", "code", "number", "kind", "kind_display", "title", "status",
            "status_display", "linked_container", "linked_loan",
            "created_at", "created_by", "lines",
        ]
        read_only_fields = ["code", "number", "created_at"]

    def create(self, validated_data):
        lines = validated_data.pop("lines", [])
        picklist = PickList.objects.create(**validated_data)
        for line in lines:
            PickListLine.objects.create(picklist=picklist, **line)
        return picklist

    def update(self, instance, validated_data):
        """Edit guard (MS11 §6): title/lines while draft/printed; completed is
        read-only."""
        from core.enums import PickListStatus

        lines = validated_data.pop("lines", None)
        if instance.status == PickListStatus.COMPLETED:
            raise serializers.ValidationError("En afsluttet plukliste kan ikke ændres.")
        for field, value in validated_data.items():
            setattr(instance, field, value)
        instance.save()
        if lines is not None:
            instance.lines.all().delete()
            for line in lines:
                PickListLine.objects.create(picklist=instance, **line)
        return instance
