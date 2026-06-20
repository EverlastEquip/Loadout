from django.contrib import admin

from core.models import CodeSequence


@admin.register(CodeSequence)
class CodeSequenceAdmin(admin.ModelAdmin):
    list_display = ("key", "value")
    readonly_fields = ("key", "value")

    def has_add_permission(self, request):
        return False
