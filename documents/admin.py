from django.contrib import admin

from documents.models import PickList, PickListLine


class PickListLineInline(admin.TabularInline):
    model = PickListLine
    extra = 1
    autocomplete_fields = ("asset_type", "asset", "container")


@admin.register(PickList)
class PickListAdmin(admin.ModelAdmin):
    list_display = ("code", "title", "kind", "status", "created_at")
    list_filter = ("kind", "status")
    search_fields = ("code", "title")
    readonly_fields = ("code", "created_at")
    inlines = [PickListLineInline]
