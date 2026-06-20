from django.contrib import admin

from loans.models import Customer, Loan, LoanLine


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "contact")
    search_fields = ("name", "contact")


class LoanLineInline(admin.TabularInline):
    model = LoanLine
    extra = 1
    autocomplete_fields = ("asset", "container")


@admin.register(Loan)
class LoanAdmin(admin.ModelAdmin):
    list_display = ("code", "kind", "status", "customer", "job_reference", "due_at", "is_overdue")
    list_filter = ("status", "kind")
    search_fields = ("code", "customer__name", "job_reference")
    readonly_fields = ("code",)
    autocomplete_fields = ("customer",)
    inlines = [LoanLineInline]

    @admin.display(boolean=True, description="overskredet")
    def is_overdue(self, obj):
        return obj.is_overdue
