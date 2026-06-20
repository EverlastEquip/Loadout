from django.contrib import admin

from assets.models import CustomFieldValue
from core.enums import CustomFieldAppliesTo
from containers.models import Container, PackListItem


class ContainerCustomFieldValueInline(admin.TabularInline):
    """Custom field values rendered on the Container form (spec §6)."""

    model = CustomFieldValue
    fk_name = "container"
    extra = 1
    verbose_name = "custom feltværdi"
    verbose_name_plural = "custom feltværdier"

    def formfield_for_foreignkey(self, db_field, request, **kwargs):
        if db_field.name == "definition":
            kwargs["queryset"] = db_field.related_model.objects.filter(
                applies_to=CustomFieldAppliesTo.CONTAINER
            )
        return super().formfield_for_foreignkey(db_field, request, **kwargs)


class PackListItemInline(admin.TabularInline):
    """Expected contents of the container (spec §4.7)."""

    model = PackListItem
    extra = 1
    autocomplete_fields = ("asset_type", "asset")


@admin.register(Container)
class ContainerAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "kind", "status", "location", "current_item_count")
    list_filter = ("status", "kind", "location")
    search_fields = ("code", "name")
    readonly_fields = ("code",)
    inlines = [PackListItemInline, ContainerCustomFieldValueInline]
    actions = ["export_csv"]

    @admin.display(description="indhold nu")
    def current_item_count(self, obj):
        return obj.assets.count()

    @admin.action(description="Eksportér til CSV")
    def export_csv(self, request, queryset):
        from documents.csv_export import export_containers

        return export_containers(queryset)


@admin.register(PackListItem)
class PackListItemAdmin(admin.ModelAdmin):
    list_display = ("container", "asset_type", "asset", "quantity")
    list_filter = ("container",)
    autocomplete_fields = ("container", "asset_type", "asset")
