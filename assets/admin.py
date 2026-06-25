from django import forms
from django.contrib import admin, messages
from django.db.models import Q
from django.shortcuts import render

from django.core.exceptions import ValidationError

from assets.models import (
    Asset,
    AssetType,
    Category,
    CustomFieldDefinition,
    CustomFieldValue,
    StockAdjustment,
)
from assets.services import apply_stock_adjustment
from containers.models import Container
from containers.services import pack_asset
from core.enums import CustomFieldAppliesTo, FaultSeverity, StockAdjustmentReason, Status
from locations.models import Location, Spot
from service.services import report_fault, return_to_available, send_to_service


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "parent")
    list_filter = ("parent",)
    search_fields = ("name",)


class AddUnitsForm(forms.Form):
    """Intermediate form for the bulk-add action (spec §5/§6)."""

    quantity = forms.IntegerField(min_value=1, max_value=500, label="Antal enheder")
    status = forms.ChoiceField(
        choices=Status.choices, initial=Status.AVAILABLE, label="Status"
    )
    location = forms.ModelChoiceField(
        queryset=Location.objects.all(), required=False, label="Lokation"
    )
    spot = forms.ModelChoiceField(
        queryset=Spot.objects.all(), required=False, label="Plads"
    )

    def clean(self):
        cleaned = super().clean()
        spot = cleaned.get("spot")
        location = cleaned.get("location")
        if spot and not location:
            self.add_error("spot", "Vælg en lokation for pladsen.")
        elif spot and location and spot.location_id != location.id:
            self.add_error("spot", "Pladsen hører ikke til den valgte lokation.")
        return cleaned


class StockAdjustmentForm(forms.Form):
    """Intermediate form for adjusting a bulk type's quantity (MS11 §2)."""

    delta = forms.IntegerField(label="Ændring (+ indkøb / − kassering)")
    reason = forms.ChoiceField(choices=StockAdjustmentReason.choices, label="Årsag")
    note = forms.CharField(label="Note", required=False)


@admin.register(AssetType)
class AssetTypeAdmin(admin.ModelAdmin):
    list_display = (
        "name", "category", "tracking_mode", "manufacturer",
        "stock_summary",
    )
    list_filter = ("tracking_mode", "category", "manufacturer")
    search_fields = ("name", "manufacturer", "model_number")
    readonly_fields = ("number",)
    actions = ["add_units", "adjust_stock", "export_csv"]

    @admin.display(description="lager")
    def stock_summary(self, obj):
        if obj.is_bulk:
            return f"{obj.quantity_available}/{obj.quantity_total} stk."
        return f"{obj.available_count}/{obj.unit_count} enheder"

    @admin.action(description="Reguler lager (bulk)")
    def adjust_stock(self, request, queryset):
        if queryset.count() != 1 or not queryset.first().is_bulk:
            self.message_user(
                request, "Vælg præcis én bulk-type.", level=messages.ERROR
            )
            return None
        asset_type = queryset.first()
        if "apply" in request.POST:
            form = StockAdjustmentForm(request.POST)
            if form.is_valid():
                try:
                    apply_stock_adjustment(
                        asset_type,
                        delta=form.cleaned_data["delta"],
                        reason=form.cleaned_data["reason"],
                        note=form.cleaned_data["note"],
                        created_by=request.user.get_username(),
                    )
                except ValidationError as exc:
                    self.message_user(request, exc.messages[0], level=messages.ERROR)
                    return None
                self.message_user(
                    request,
                    f"Reguleret. Nyt antal: {asset_type.quantity_total}.",
                    level=messages.SUCCESS,
                )
                return None
        else:
            form = StockAdjustmentForm()
        return render(
            request,
            "admin/assets/adjust_stock.html",
            {
                **self.admin_site.each_context(request),
                "title": "Reguler lager",
                "asset_type": asset_type,
                "form": form,
                "action": "adjust_stock",
                "selected": queryset.values_list("pk", flat=True),
                "opts": self.model._meta,
            },
        )

    @admin.action(description="Eksportér til CSV")
    def export_csv(self, request, queryset):
        from documents.csv_export import export_asset_types

        return export_asset_types(queryset)

    @admin.display(description="enheder")
    def unit_count(self, obj):
        return obj.unit_count

    @admin.display(description="tilgængelige")
    def available_count(self, obj):
        return obj.available_count

    @admin.action(description="Tilføj N enheder til valgt type")
    def add_units(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(
                request, "Vælg præcis én type ad gangen.", level=messages.ERROR
            )
            return None

        asset_type = queryset.first()
        if "apply" in request.POST:
            form = AddUnitsForm(request.POST)
            if form.is_valid():
                n = form.cleaned_data["quantity"]
                status = form.cleaned_data["status"]
                location = form.cleaned_data["location"]
                spot = form.cleaned_data["spot"]
                for _ in range(n):
                    Asset.objects.create(
                        asset_type=asset_type,
                        status=status,
                        location=location,
                        spot=spot,
                    )
                self.message_user(
                    request,
                    f"Oprettede {n} enhed(er) af typen '{asset_type.name}'.",
                    level=messages.SUCCESS,
                )
                return None
        else:
            form = AddUnitsForm()

        return render(
            request,
            "admin/assets/add_units.html",
            {
                **self.admin_site.each_context(request),
                "title": "Tilføj enheder",
                "asset_type": asset_type,
                "form": form,
                "action": "add_units",
                "selected": queryset.values_list("pk", flat=True),
                "opts": self.model._meta,
            },
        )


class AssetCustomFieldValueInline(admin.TabularInline):
    """Custom field values rendered on the Asset form (spec §6)."""

    model = CustomFieldValue
    fk_name = "asset"
    extra = 1
    verbose_name = "custom feltværdi"
    verbose_name_plural = "custom feltværdier"

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "definition":
            # Show only definitions that can apply to an asset.
            kwargs["queryset"] = db_field.related_model.objects.filter(
                Q(applies_to=CustomFieldAppliesTo.ASSET)
                | Q(applies_to=CustomFieldAppliesTo.ASSET_TYPE)
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class PackForm(forms.Form):
    """Intermediate form for the pack-into-container action (spec §5.5)."""

    container = forms.ModelChoiceField(queryset=Container.objects.all(), label="Kasse")


class ReportFaultForm(forms.Form):
    """Intermediate form for the report-fault action (spec §5.4)."""

    description = forms.CharField(
        label="Beskrivelse", widget=forms.Textarea(attrs={"rows": 3})
    )
    severity = forms.ChoiceField(
        label="Alvorlighed", choices=FaultSeverity.choices, initial=FaultSeverity.MEDIUM
    )
    reported_by = forms.CharField(label="Meldt af", max_length=150)


@admin.register(Asset)
class AssetAdmin(admin.ModelAdmin):
    list_display = ("asset_tag", "asset_type", "status", "effective_location", "container")
    list_filter = ("status", "asset_type__category", "asset_type", "location")
    search_fields = ("asset_tag", "serial_number", "asset_type__name")
    readonly_fields = ("asset_tag", "created_at", "updated_at")
    autocomplete_fields = ("asset_type", "location", "spot", "container")
    inlines = [AssetCustomFieldValueInline]
    actions = [
        "pack_action",
        "report_fault_action",
        "send_to_service_action",
        "return_to_available_action",
        "export_csv",
    ]

    @admin.display(description="placering")
    def effective_location(self, obj):
        return obj.effective_location

    @admin.action(description="Eksportér til CSV")
    def export_csv(self, request, queryset):
        from documents.csv_export import export_assets

        return export_assets(queryset)

    @admin.action(description="Pak valgte enheder i kasse")
    def pack_action(self, request, queryset):
        if "apply" in request.POST:
            form = PackForm(request.POST)
            if form.is_valid():
                container = form.cleaned_data["container"]
                count = 0
                for asset in queryset:
                    pack_asset(asset, container)
                    count += 1
                self.message_user(
                    request,
                    f"Pakkede {count} enhed(er) i kasse {container.code}.",
                    level=messages.SUCCESS,
                )
                return None
        else:
            form = PackForm()

        return render(
            request,
            "admin/assets/pack_assets.html",
            {
                **self.admin_site.each_context(request),
                "title": "Pak enheder i kasse",
                "assets": queryset,
                "form": form,
                "action": "pack_action",
                "selected": queryset.values_list("pk", flat=True),
                "opts": self.model._meta,
            },
        )

    @admin.action(description="Fejlmeld valgte enheder")
    def report_fault_action(self, request, queryset):
        if "apply" in request.POST:
            form = ReportFaultForm(request.POST)
            if form.is_valid():
                count = 0
                for asset in queryset:
                    report_fault(
                        asset,
                        reported_by=form.cleaned_data["reported_by"],
                        description=form.cleaned_data["description"],
                        severity=form.cleaned_data["severity"],
                    )
                    count += 1
                self.message_user(
                    request, f"Fejlmeldte {count} enhed(er).", level=messages.SUCCESS
                )
                return None
        else:
            form = ReportFaultForm(initial={"reported_by": request.user.get_username()})

        return render(
            request,
            "admin/assets/report_fault.html",
            {
                **self.admin_site.each_context(request),
                "title": "Fejlmeld enheder",
                "assets": queryset,
                "form": form,
                "action": "report_fault_action",
                "selected": queryset.values_list("pk", flat=True),
                "opts": self.model._meta,
            },
        )

    @admin.action(description="Send til service")
    def send_to_service_action(self, request, queryset):
        count = sum(1 for asset in queryset if send_to_service(asset))
        self.message_user(request, f"Sendte {count} enhed(er) til service.")

    @admin.action(description="Sæt til tilgængelig")
    def return_to_available_action(self, request, queryset):
        count = 0
        for asset in queryset:
            before = asset.status
            return_to_available(asset)
            if asset.status != before:
                count += 1
        self.message_user(request, f"{count} enhed(er) sat til tilgængelig.")


@admin.register(CustomFieldDefinition)
class CustomFieldDefinitionAdmin(admin.ModelAdmin):
    list_display = ("name", "field_type", "applies_to", "target_asset_type", "required")
    list_filter = ("field_type", "applies_to", "required")
    search_fields = ("name",)


@admin.register(StockAdjustment)
class StockAdjustmentAdmin(admin.ModelAdmin):
    list_display = ("asset_type", "delta", "reason", "quantity_after", "created_at", "created_by")
    list_filter = ("reason", "asset_type")
    search_fields = ("asset_type__name", "note")
    readonly_fields = ("asset_type", "delta", "reason", "quantity_after", "created_at", "created_by")

    def has_add_permission(self, request):
        # Adjustments are created via the service (keeps quantity_total in sync).
        return False
