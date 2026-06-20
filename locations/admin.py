from django.contrib import admin

from locations.models import Location, Spot


class SpotInline(admin.TabularInline):
    model = Spot
    extra = 1


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "spot_count")
    search_fields = ("name",)
    inlines = [SpotInline]

    @admin.display(description="pladser")
    def spot_count(self, obj):
        return obj.spots.count()


@admin.register(Spot)
class SpotAdmin(admin.ModelAdmin):
    list_display = ("name", "location")
    list_filter = ("location",)
    search_fields = ("name", "location__name")
