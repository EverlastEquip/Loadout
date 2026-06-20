from django.contrib import admin

from service.models import FaultReport, ServiceRecord


@admin.register(ServiceRecord)
class ServiceRecordAdmin(admin.ModelAdmin):
    list_display = ("asset", "record_type", "date", "performed_by", "cost")
    list_filter = ("record_type", "date")
    search_fields = ("asset__asset_tag", "description", "performed_by")
    autocomplete_fields = ("asset",)
    date_hierarchy = "date"


@admin.register(FaultReport)
class FaultReportAdmin(admin.ModelAdmin):
    list_display = ("asset", "severity", "status", "reported_at", "reported_by")
    list_filter = ("status", "severity")
    search_fields = ("asset__asset_tag", "description", "reported_by")
    autocomplete_fields = ("asset",)
    readonly_fields = ("reported_at",)
