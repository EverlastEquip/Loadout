from django import forms
from django.contrib import admin, messages
from django.shortcuts import render

from core.enums import Status
from service.models import FaultReport, ServiceRecord
from service.services import resolve_fault


@admin.register(ServiceRecord)
class ServiceRecordAdmin(admin.ModelAdmin):
    list_display = ("asset", "record_type", "date", "performed_by", "cost")
    list_filter = ("record_type", "date")
    search_fields = ("asset__asset_tag", "description", "performed_by")
    autocomplete_fields = ("asset",)
    date_hierarchy = "date"


class ResolveFaultForm(forms.Form):
    """Intermediate form for the resolve action (spec §5.4)."""

    RETURN_CHOICES = [
        (Status.AVAILABLE, "Tilbage til tilgængelig"),
        (Status.IN_SERVICE, "Sendt til service"),
    ]
    resolution = forms.CharField(
        label="Løsning", required=False, widget=forms.Textarea(attrs={"rows": 3})
    )
    return_to = forms.ChoiceField(label="Returstatus", choices=RETURN_CHOICES)


@admin.register(FaultReport)
class FaultReportAdmin(admin.ModelAdmin):
    list_display = ("asset", "severity", "status", "reported_at", "reported_by")
    list_filter = ("status", "severity")
    search_fields = ("asset__asset_tag", "description", "reported_by")
    autocomplete_fields = ("asset",)
    readonly_fields = ("reported_at",)
    actions = ["resolve_selected"]

    @admin.action(description="Marker som løst")
    def resolve_selected(self, request, queryset):
        open_faults = queryset.exclude(status="resolved")
        if "apply" in request.POST:
            form = ResolveFaultForm(request.POST)
            if form.is_valid():
                resolution = form.cleaned_data["resolution"]
                return_to = form.cleaned_data["return_to"]
                count = 0
                for fault in open_faults:
                    resolve_fault(fault, resolution=resolution, return_to=return_to)
                    count += 1
                self.message_user(
                    request, f"Løste {count} fejlmelding(er).", level=messages.SUCCESS
                )
                return None
        else:
            form = ResolveFaultForm()

        return render(
            request,
            "admin/service/resolve_faults.html",
            {
                **self.admin_site.each_context(request),
                "title": "Løs fejlmeldinger",
                "faults": open_faults,
                "form": form,
                "action": "resolve_selected",
                "selected": queryset.values_list("pk", flat=True),
                "opts": self.model._meta,
            },
        )
